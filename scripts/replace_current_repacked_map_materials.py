"""Replace retained map materials after current shared-bundle repacking."""
import argparse
import copy
import json
from pathlib import Path
import re
import struct
import subprocess

from bind_current_map_entity_materials import field_values, references, original_references, matching_hash
from bind_current_materials import sha
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_bundle_inputs import serialized_files
from prepare_unity_profession_reward_sprites import Dumper
from UnityPy.classes.PPtr import PPtr
import yaml


def pairs(value):
    if isinstance(value, dict):
        return value, False
    if isinstance(value, list) and all(isinstance(r, dict) and len(r) == 1 for r in value):
        result = {key:child for row in value for key, child in row.items()}
        if len(result) == len(value):
            return result, True
    raise ValueError('Native property container changed; format validation required')


def replace(lookup_path, work):
    destination = ROOT / 'assets/reference/official-map/current-repacked-map-materials-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    if not work.resolve().is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    lookup_raw = lookup_path.read_bytes()
    lookup = json.loads(lookup_raw)
    selected = OfficialSource()
    inventory_path = selected.prepared_path / 'native-conversion/all-assets/inventory.json'
    inventory_raw = inventory_path.read_bytes()
    inventory = json.loads(inventory_raw)
    if lookup['manifest'] != selected.version or lookup['apk_sha256'] != selected.apk_sha256 or inventory['manifest'] != selected.version or not inventory['completed']:
        raise ValueError('Material lookup or reference inventory is not current')
    types = {(r['cab'].lower(), str(r['path_id'])):r['type'] for r in inventory['textures'] + inventory['shaders']}
    inputs = {inventory_path.relative_to(ROOT).as_posix():sha(inventory_raw)}
    for name in ('bind_current_map_entity_materials.py', 'prepare_unity_profession_reward_sprites.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    # The metadata index is only a locator. Every chosen object is independently
    # loaded again through the pinned current source reader before installation.
    locator = dict(sha256=sha(lookup_raw), generator_sha256=lookup['generator_sha256'])
    dirty = set(subprocess.check_output(['git', 'diff', '--name-only', '-z', 'HEAD'], cwd=ROOT).decode('utf8').split('\0'))
    texture_files, plans, pending, checked_textures = {}, [], [], {}
    with Apk.current() as apk:
        for number in (13, 14):
            files = [ROOT / p for p in (f'assets/reference/official-map/current-map{number}-entity-materials-source-manifest.json',
                     f'unity/Assets/Official/World/Map/{number}/Source/native-entity-materials.json',
                     f'assets/reference/official-map/map{number}-native-entity-materials-native-source-manifest.json',
                     f'assets/reference/official-map/map{number}-native-entity-textures-source-manifest.json')]
            raw = [p.read_bytes() for p in files]
            previous, table, native_receipt, texture_receipt = [json.loads(r) for r in raw]
            if texture_receipt['manifest'] != apk.version or texture_receipt['apk_sha256'] != apk.source.apk_sha256:
                raise ValueError('Map texture binding is not current')
            inputs.update({p.relative_to(ROOT).as_posix():sha(r) for p, r in zip(files, raw)})
            originals = {(r['cab'].lower(), r['path_id']):r for r in table['materials']}
            outputs = {r['path']:r for r in native_receipt['outputs']}
            texture_outputs = {r['path']:r for r in texture_receipt['outputs']}
            texture_rows = {r['cab'].lower()+':'+r['path_id']:r for r in texture_receipt['textures']}
            aliases = {r['previous']['cab'].lower()+':'+r['previous']['path_id']:r for r in texture_receipt['source_aliases']}
            for task in previous['pending']:
                if not task['reason'].startswith('Recover'):
                    continue
                name = task['path']
                try:
                    if name in dirty or name + '.meta' in dirty:
                        raise ValueError('Concurrent repacked Material edits')
                    original = originals[task['cab'], task['path_id']]
                    candidates = [r for r in lookup['found'].get(task['path_id'], [])
                                  if r['bundle'] in apk.index and r['name'] == original['fields']['m_Name']]
                    if len(candidates) != 1:
                        raise ValueError('Current selected-resource Material identity requires further recovery')
                    candidate = candidates[0]
                    loaded = apk.load(candidate['bundle'])
                    file, = [f for f in serialized_files(loaded) if f.name.lower() == candidate['cab'].lower()]
                    obj = file.objects[int(task['path_id'])]
                    if obj.type.name != 'Material' or sha(obj.get_raw_data()) != candidate['original_sha256']:
                        raise ValueError('Located current Material object changed')
                    current = obj.read_typetree()
                    before, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
                    if not matching_hash(before, outputs[name]['sha256']) or not matching_hash(meta, outputs[name]['meta_sha256']):
                        raise ValueError('Installed repacked Material changed outside its receipt')
                    docs = documents(before.decode('utf8').replace('\r\n', '\n'))
                    if set(docs) != {2100000} or set(docs[2100000]) != {'Material'}:
                        raise ValueError('Native Material root format changed')
                    native = docs[2100000]['Material']
                    adapted = copy.deepcopy(original['fields'])
                    adapted['m_SavedProperties']['m_Floats'] = current['m_SavedProperties']['m_Floats']
                    if field_values(adapted) != field_values(current):
                        raise ValueError('Current repacked Material has changes outside float properties')
                    expected = sorted(original_references(original['pointers']), key=lambda r:r['field'])
                    actual = sorted(references(current, obj, types), key=lambda r:r['field'])
                    native_tex, _ = pairs(native['m_SavedProperties']['m_TexEnvs'])
                    relocated = []
                    if len(expected) != len(actual):
                        raise ValueError('Repacked Material reference topology changed')
                    for old_ref, new_ref in zip(expected, actual):
                        if old_ref == new_ref:
                            continue
                        if (old_ref['field'], old_ref['type']) != (new_ref['field'], new_ref['type']) or new_ref['type'] not in ('Texture2D', 'Cubemap'):
                            raise ValueError('Repacked shader or reference type changed')
                        alias = aliases.get(old_ref['cab'] + ':' + old_ref['path_id'])
                        current_key = new_ref['cab'] + ':' + new_ref['path_id']
                        if alias is None or alias['current'].lower() != current_key:
                            raise ValueError('Material dependency relocation has no current texture binding')
                        texture = texture_rows[current_key]
                        tex_name = alias['path']
                        record = texture_outputs[tex_name]
                        if tex_name not in checked_textures:
                            payload, tex_meta = (ROOT / tex_name).read_bytes(), (ROOT / (tex_name + '.meta')).read_bytes()
                            if sha(payload) != record['sha256'] or sha(tex_meta) != record['meta_sha256']:
                                raise ValueError('Current relocated texture payload or metadata changed')
                            guid, = re.findall(rb'^guid: ([0-9a-f]{32})', tex_meta, re.M)
                            checked_textures[tex_name] = guid.decode()
                            texture_files[tex_name] = record['sha256']
                            texture_files[tex_name + '.meta'] = record['meta_sha256']
                        index = int(re.search(r'\.m_TexEnvs\[(\d+)\]', old_ref['field'])[1])
                        property_name = original['fields']['m_SavedProperties']['m_TexEnvs'][index][0]
                        if native_tex[property_name]['m_Texture'].get('guid') != checked_textures[tex_name]:
                            raise ValueError('Installed Material requires canonical texture GUID reconciliation')
                        current_pointer = dict(current['m_SavedProperties']['m_TexEnvs'])[property_name]['m_Texture']
                        target = PPtr(**current_pointer, assetsfile=obj.assets_file).deref()
                        if sha(target.get_raw_data()) != texture['object_sha256'] or sha(target.read().get_image_data()) != texture['source_pixels_sha256']:
                            raise ValueError('Material texture binding differs from current official pixels')
                        relocated.append(dict(field=old_ref['field'], previous=old_ref, current=new_ref, texture=tex_name))
                    payload = before
                    old_floats = dict(original['fields']['m_SavedProperties']['m_Floats'])
                    new_floats = dict(current['m_SavedProperties']['m_Floats'])
                    if old_floats != new_floats:
                        if native['serializedVersion'] != 8 or native['m_SavedProperties']['serializedVersion'] != 3:
                            raise ValueError('Material property version changed; validation required')
                        floats, sequence = pairs(native['m_SavedProperties']['m_Floats'])
                        if set(floats) != set(old_floats) or any(struct.pack('<f', floats[k]) != struct.pack('<f', v) for k, v in old_floats.items()):
                            raise ValueError('Native Material float projection differs')
                        # The already updated shared shader is the only shader
                        # whose additional properties this scoped migration uses.
                        shader_meta = (ROOT / 'unity/Assets/Game/Runtime/Official/World/NativeWater/Shaders/EnvironmentNoise.shader.meta').read_bytes()
                        if native['m_Shader'].get('guid') != re.search(rb'^guid: ([0-9a-f]{32})', shader_meta, re.M)[1].decode():
                            raise ValueError('Repacked float changes require another shader migration')
                        native['m_SavedProperties']['m_Floats'] = [{k:v} for k, v in new_floats.items()] if sequence else new_floats
                        body = yaml.dump({'Material':native}, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)
                        payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n' + body).encode()
                        if b'\r\n' in before:
                            payload = payload.replace(b'\n', b'\r\n')
                        if documents(payload.decode().replace('\r\n', '\n'))[2100000]['Material'] != native:
                            raise ValueError('Repacked Material values changed during serialization')
                    staged = work / 'staged' / name
                    staged.parent.mkdir(parents=True, exist_ok=True)
                    staged.write_bytes(payload)
                    plans.append(dict(path=name, mapClassId=number, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta),
                                      source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()), historical_identity=dict(cab=task['cab'], path_id=task['path_id']),
                                      relocated_dependencies=relocated, floats=new_floats))
                except (ValueError, KeyError, FileNotFoundError) as error:
                    pending.append(dict(path=name, reason=str(error)))
            print('Repacked map', number, 'staged:', sum(r['mapClassId']==number for r in plans), 'pending:', len(pending), flush=True)
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, locator=locator,
                     dependency_files=texture_files, outputs=plans, pending=pending,
                     replacement_policy='Existing map Material IDs and names are resolved in current selected online resources, preferred over latest-APK-only historical counterparts. Compare complete official values and reference identities; relocated texture pointers must match current texture aliases, installed full payloads/GUIDs and actual current original encoded pixels. Preserve Material format, metadata and local references; update current float-property values in each existing container representation. No unused resource conversion or same-format runtime validation.')
    for name, expected in dict(inputs, **texture_files).items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Repacked Material input changed: ' + name)
    for row in plans:
        if sha((ROOT / row['path']).read_bytes()) != row['previous_sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Repacked Material changed during staging')
    for row in plans:
        if row['sha256'] != row['previous_sha256']:
            payload = (work / 'staged' / row['path']).read_bytes()
            if sha(payload) != row['sha256']:
                raise ValueError('Staged repacked Material changed')
            path = ROOT / row['path']
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes(payload)
            temporary.replace(path)
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed repacked map Materials:', len(plans), 'changed:', sum(r['sha256']!=r['previous_sha256'] for r in plans), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lookup', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    replace(args.lookup, args.work)
