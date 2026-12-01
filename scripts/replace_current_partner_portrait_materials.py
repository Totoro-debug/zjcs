"""Replace the two retained portraits' changed Material values and shader binding."""
import copy
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import guid_owners, sha
from bind_current_material_fields import compare
from official_apk import Apk, ROOT
from prepare_current_partner_native import documents
from prepare_unity_profession_reward_sprites import Dumper
from UnityPy.classes.PPtr import PPtr
import yaml


def replace(work):
    destination = ROOT / 'assets/reference/current-partner-portrait-materials-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    receipt = ROOT / 'assets/reference/partner-detail-actor-native-source-manifest.json'
    shader_receipt = ROOT / 'assets/reference/current-installed-native-shaders-source-manifest.json'
    original, shader_raw = receipt.read_bytes(), shader_receipt.read_bytes()
    previous, shaders = json.loads(original), json.loads(shader_raw)
    installed = previous['installed_output_sha256']
    sharing = ROOT / 'assets/reference/shared-textures-source-manifest.json'
    sharing_raw = sharing.read_bytes()
    aliases = [(r['source']['guid'], r['canonical']['guid']) for r in json.loads(sharing_raw)['textures']]
    guids = guid_owners(previous, aliases)
    inputs = {p.relative_to(ROOT).as_posix(): sha(raw) for p, raw in
              ((receipt, original), (shader_receipt, shader_raw), (sharing, sharing_raw))}
    for name in ('bind_current_material_fields.py', 'bind_current_materials.py', 'prepare_unity_profession_reward_sprites.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', '--name-only', '-z', 'HEAD'], cwd=ROOT).decode('utf8').split('\0'))
    plans, dependency_files = [], {}
    with Apk.current() as apk:
        if shaders['manifest'] != apk.version or shaders['apk_sha256'] != apk.source.apk_sha256:
            raise ValueError('Installed shader binding is not current')
        for number in (10112, 10113):
            relative = f'AppearanceAssets/NpcPortrait/NPC_illustration_{number}/NPC_illustration_{number}_Material.mat'
            row, = [r for r in previous['objects'].values() if r.get('type') == 'Material' and r.get('output') == relative]
            name, = [p for p in installed if p.endswith('/' + relative)]
            path = ROOT / name
            if name in dirty or name + '.meta' in dirty:
                raise ValueError('Portrait material has concurrent edits: ' + name)
            old, meta = path.read_bytes(), Path(str(path) + '.meta').read_bytes()
            if sha(old) != installed[name] or sha(meta) != installed[name + '.meta']:
                raise ValueError('Installed portrait material differs from its receipt')
            docs = documents(old.decode('utf8').replace('\r\n', '\n'))
            if set(docs) != {2100000} or set(docs[2100000]) != {'Material'}:
                raise ValueError('Portrait Material format changed')
            native = copy.deepcopy(docs[2100000]['Material'])
            obj, = [o for o in apk.objects(row['source']['bundle']) if str(o.path_id) == row['source']['path_id'] and o.type.name == 'Material']
            references = []

            def project(value, old_value, field):
                if isinstance(value, dict):
                    if set(value) == {'m_FileID', 'm_PathID'}:
                        if not value['m_PathID']:
                            return dict(fileID=0)
                        target = PPtr(**value, assetsfile=obj.assets_file).deref()
                        source = apk.provenance(target)
                        identity = source['bundle'], source['path_id']
                        old_owner = guids.get(old_value.get('guid'), {}) if isinstance(old_value, dict) else {}
                        old_source = old_owner.get('source', {})
                        if (old_source.get('bundle'), str(old_source.get('path_id'))) == identity:
                            result = old_value
                        else:
                            owner, = [r for r in previous['objects'].values() if r.get('type') == target.type.name
                                      and (r['source']['bundle'], r['source']['path_id']) == identity]
                            target_name, = [p for p in installed if owner.get('output') and p.endswith('/' + owner['output']) and (ROOT / p).is_file()]
                            target_meta = (ROOT / (target_name + '.meta')).read_bytes()
                            if sha(target_meta) != installed[target_name + '.meta']:
                                raise ValueError('Dependency metadata changed: ' + target_name)
                            guid, = re.findall(rb'^guid: ([0-9a-f]{32})', target_meta, re.M)
                            if target.type.name != 'Shader':
                                raise ValueError('Additional portrait texture conversion required')
                            bound, = [r for r in shaders['outputs'] if r['path'] == target_name]
                            if bound['original_sha256'] != sha(target.get_raw_data()) or sha((ROOT / target_name).read_bytes()) != bound['sha256']:
                                raise ValueError('Current portrait shader is not installed')
                            dependency_files[target_name] = bound['sha256']
                            dependency_files[target_name + '.meta'] = sha(target_meta)
                            result = dict(fileID=4800000, guid=guid.decode(), type=3)
                        references.append(dict(field=field, source=source, pointer=result))
                        return copy.deepcopy(result)
                    result = {key: project(child, old_value.get(key, {}) if isinstance(old_value, dict) else {}, field + '/' + key)
                              for key, child in value.items()}
                    if field == 'Material/m_SavedProperties':
                        result = dict(serializedVersion=3, **result)
                    return result
                if isinstance(value, (list, tuple)):
                    if field in ('Material/stringTagMap', 'Material/m_SavedProperties/m_TexEnvs',
                                 'Material/m_SavedProperties/m_Ints', 'Material/m_SavedProperties/m_Floats',
                                 'Material/m_SavedProperties/m_Colors'):
                        mapped = dict(value)
                        if len(mapped) != len(value):
                            raise ValueError('Duplicate official material property')
                        return {key: project(child, old_value.get(key, {}) if isinstance(old_value, dict) else {}, field + '/' + key)
                                for key, child in mapped.items()}
                    return [project(child, {}, field + '/' + str(index)) for index, child in enumerate(value)]
                return int(value) if isinstance(value, bool) else value

            source_fields = obj.read_typetree()
            native.update({key: project(value, native.get(key, {}), 'Material/' + key) for key, value in source_fields.items()})
            if set(native) != set(docs[2100000]['Material']) or native['serializedVersion'] != 8 or native['m_Name'] != docs[2100000]['Material']['m_Name']:
                raise ValueError('Portrait native Material serialization format changed')
            # Compare every current player field against the emitted Material;
            # property-map entries and keyword arrays are values in format 8.
            compare(source_fields, native, obj, apk, guids, [], 'Material')
            body = yaml.dump({'Material': native}, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)
            payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n' + body).encode('utf8')
            if b'\r\n' in old:
                payload = payload.replace(b'\n', b'\r\n')
            target = work / ('portrait-' + str(number) + '.mat')
            target.write_bytes(payload)
            compare(source_fields, documents(payload.decode('utf8').replace('\r\n', '\n'))[2100000]['Material'], obj, apk, guids, [], 'Material')
            plans.append(dict(path=name, previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta),
                              staged=target.relative_to(ROOT).as_posix(), source=apk.provenance(obj),
                              original_sha256=sha(obj.get_raw_data()), references=references))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
                     dependency_files=dependency_files, outputs=plans,
                     replacement_policy='Existing portrait Material format 8 only. Replace all current official fields, shader, keyword arrays and property-map entries. Preserve GUIDs, root fileID, empty editor fields and saved-property version 3. New shader dependency is an already existing asset installed from the current Windows conversion. Same-format direct replacement without runtime validation.')
    for name, expected in dict(inputs, **dependency_files).items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Portrait material input changed: ' + name)
    for row in plans:
        if sha((ROOT / row['path']).read_bytes()) != row['previous_sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Portrait material changed during staging')
    for row in plans:
        payload = (ROOT / row.pop('staged')).read_bytes()
        if sha(payload) != row['sha256']:
            raise ValueError('Staged portrait material changed')
        path = ROOT / row['path']
        temporary = path.with_name(path.name + '.current.tmp')
        temporary.write_bytes(payload)
        temporary.replace(path)
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced current portrait materials:', len(plans))


if __name__ == '__main__':
    replace(ROOT / 'output/validation/native-shaders-3ed0f2d905f9449b8866f56772ad436b')
