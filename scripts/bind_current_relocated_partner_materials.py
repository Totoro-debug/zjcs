"""Bind existing partner materials moved to shared bundles by current packaging."""
import copy
import json
from pathlib import Path

from bind_current_materials import guid_owners, pointers, sha
from bind_current_material_fields import compare
from official_apk import Apk, ROOT, canonical_bundle_name
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_bundle_inputs import serialized_files
from UnityPy.classes.PPtr import PPtr


def bind():
    destination = ROOT / 'assets/reference/current-relocated-partner-materials-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    receipt = ROOT / 'assets/reference/partner-detail-actor-native-source-manifest.json'
    receipt_raw = receipt.read_bytes()
    previous = json.loads(receipt_raw)
    sharing = ROOT / 'assets/reference/shared-textures-source-manifest.json'
    sharing_raw = sharing.read_bytes()
    guids = guid_owners(previous, [(r['source']['guid'], r['canonical']['guid']) for r in json.loads(sharing_raw)['textures']])
    selected = OfficialSource()
    texture_cache = selected.prepared_path / 'native-conversion/all-assets/windows-textures'
    texture_receipt = texture_cache / 'source-manifest.json'
    texture_raw = texture_receipt.read_bytes()
    textures = json.loads(texture_raw)
    if textures['manifest'] != selected.version or not textures['completed'] or textures['unresolved']:
        raise ValueError('Current texture conversion is incomplete')
    inventory = texture_cache.parent / 'inventory.json'
    if sha(inventory.read_bytes()) != textures['inventory_sha256']:
        raise ValueError('Current texture inventory changed')
    texture_rows = {(r['source']['input'].removeprefix('inputs/DefaultPackage/'), r['source']['path_id']):r
                    for r in textures['textures'] if r['source']['input'].startswith('inputs/DefaultPackage/')}
    inputs = {receipt.relative_to(ROOT).as_posix():sha(receipt_raw),
              sharing.relative_to(ROOT).as_posix():sha(sharing_raw),
              texture_receipt.relative_to(ROOT).as_posix():sha(texture_raw),
              inventory.relative_to(ROOT).as_posix():textures['inventory_sha256']}
    for name in ('bind_current_material_fields.py', 'bind_current_materials.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    original_root = 'defaultpackage_assets_prefabs_appearance_npclive_npcdetailliveitem_10505.bundle'
    retained = [r for r in previous['objects'].values() if r.get('type') == 'Material' and
                (r['source']['bundle'] == original_root or r.get('output') == 'Effect/Materials/Fx_glow02_X.mat')]
    if len(retained) != 6:
        raise ValueError('Resolve retained partner material scope')
    outputs, sources, roots, relocated = {}, [], [], []
    with Apk.current() as apk:
        candidates = {}
        loaded = set()
        for number in (10505, 10602, 10604):
            consumer = f'unity/Assets/Official/Partners/Resources/PartnerDetailActors/NpcDetailLiveItem_{number}.prefab'
            if not (ROOT / consumer).is_file():
                raise ValueError('Do not recover an unused partner resource: ' + consumer)
            inputs[consumer] = sha((ROOT / consumer).read_bytes())
            bundle = f'defaultpackage_assets_prefabs_appearance_npclive_npcdetailliveitem_{number}.bundle'
            for file in serialized_files(apk.load(bundle)):
                first = next(iter(file.objects.values()))
                edges = []
                for external in file.externals:
                    cab = external.path.rsplit('/', 1)[-1].lower()
                    if cab not in apk.cabs:
                        continue
                    dependency = canonical_bundle_name(apk.cabs[cab], apk.index)
                    edges.append(dict(cab=cab, bundle=dependency))
                    if dependency in loaded:
                        continue
                    loaded.add(dependency)
                    for obj in apk.objects(dependency):
                        if obj.type.name == 'Material' and any(str(obj.path_id) == r['source']['path_id'] for r in retained):
                            candidates.setdefault(str(obj.path_id), {})[dependency] = obj
                roots.append(dict(consumer=consumer, source=apk.provenance(first),
                                  original_sha256=sha(first.get_raw_data()), externals=edges))
        for record in retained:
            name, = [p for p in previous['installed_output_sha256'] if p.endswith('/' + record['output']) and (ROOT / p).is_file()]
            payload, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
            if sha(payload) != previous['installed_output_sha256'][name] or sha(meta) != previous['installed_output_sha256'][name + '.meta']:
                raise ValueError('Retained relocated material changed: ' + name)
            obj, = candidates[record['source']['path_id']].values()
            native = documents(payload.decode('utf8').replace('\r\n', '\n'))[2100000]['Material']
            if obj.read().m_Name != native['m_Name']:
                raise ValueError('Relocated official material name changed')
            current_guids = copy.deepcopy(guids)
            for pointer in pointers(obj.read_typetree()):
                target = PPtr(**pointer, assetsfile=obj.assets_file).deref()
                source = apk.provenance(target)
                # Only one retained Texture2D dependency moved with these
                # materials. Prove its complete current Windows payload before
                # updating the logical ownership used for PPtr comparison.
                if target.type.name != 'Texture2D':
                    continue
                matches = [(guid, r) for guid, r in current_guids.items() if r.get('type') == 'Texture2D'
                           and str(r['source']['path_id']) == str(target.path_id)]
                for guid, owner in matches:
                    if owner['source']['bundle'] == source['bundle']:
                        continue
                    texture = texture_rows[source['bundle'], str(target.path_id)]
                    if sha(target.get_raw_data()) != texture['source']['object_sha256']:
                        raise ValueError('Relocated texture object differs from conversion')
                    encoded = target.read().get_image_data()
                    end = 0
                    for mip in texture['mips']:
                        if mip.get('face', 0) != 0:
                            raise ValueError('Relocated material requires a 2D texture')
                        offset = mip.get('source_offset', mip.get('astc_offset'))
                        size = mip.get('source_size', mip.get('astc_size'))
                        expected = mip.get('source_sha256', mip.get('astc_sha256'))
                        if offset != end or size is None or sha(encoded[offset:offset + size]) != expected:
                            raise ValueError('Relocated texture mip source changed')
                        end += size
                    if end != len(encoded):
                        raise ValueError('Relocated texture source not fully covered')
                    texture_name, = [p for p in previous['installed_output_sha256'] if owner.get('output') and p.endswith('/' + owner['output']) and (ROOT / p).is_file()]
                    asset, = [r for r in texture['outputs'] if r['path'].endswith('.asset')]
                    converted = (texture_cache / asset['path']).read_bytes()
                    existing = (ROOT / texture_name).read_bytes()
                    texture_meta = (ROOT / (texture_name + '.meta')).read_bytes()
                    if sha(converted) != asset['sha256'] or existing != converted:
                        raise ValueError('Relocated texture requires replacement or format validation')
                    if sha(texture_meta) != previous['installed_output_sha256'][texture_name + '.meta']:
                        raise ValueError('Relocated texture metadata changed')
                    outputs[texture_name] = dict(path=texture_name, sha256=sha(existing), meta_sha256=sha(texture_meta),
                                                source=source, original_sha256=sha(target.get_raw_data()),
                                                encoded_sha256=sha(encoded), converted_sha256=asset['sha256'])
                    if not any(r['guid'] == guid for r in relocated):
                        relocated.append(dict(guid=guid, historical_source=owner['source'], source=source,
                                              installed_texture=texture_name))
                    owner['source'] = source
            references = []
            compare(obj.read_typetree(), native, obj, apk, current_guids, references, 'Material')
            outputs[name] = dict(path=name, sha256=sha(payload), meta_sha256=sha(meta))
            sources.append(dict(path=name, source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                                historical_source=record['source'], historical_original_sha256=record['original_sha256'],
                                references=references))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, roots=roots,
                     sources=sources, relocated_dependencies=relocated, outputs=list(outputs.values()),
                     replacement_policy='Existing used partner materials and their retained texture only. Recover objects through actual serialized CAB references of the current official consumer prefabs, using exact object IDs and names. Compare every Material field and resolved PPtr; prove the moved texture by current raw object, all encoded mips and complete identical converted Windows asset. Retain installed bytes, GUIDs and format without runtime validation. Consumer prefab and unrelated resource migration are separate.')
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Relocated material input changed: ' + name)
    for row in outputs.values():
        if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Relocated material output changed: ' + row['path'])
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound relocated partner materials:', len(sources), 'and textures:', len(relocated))


if __name__ == '__main__':
    bind()
