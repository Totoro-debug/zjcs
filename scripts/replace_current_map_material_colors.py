"""Replace retained map Material colors whose current official values changed."""
import copy
import json
from pathlib import Path
import struct

from bind_current_map_entity_materials import field_values, references, original_references, matching_hash
from bind_current_materials import sha
from official_apk import Apk, ROOT, canonical_bundle_name
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_bundle_inputs import serialized_files
from prepare_unity_profession_reward_sprites import Dumper
import yaml


def replace(work):
    destination = ROOT / 'assets/reference/official-map/current-map-material-colors-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    previous_path = ROOT / 'assets/reference/official-map/current-map-material-properties-additional-source-manifest.json'
    previous_raw = previous_path.read_bytes()
    previous = json.loads(previous_raw)
    shader = previous['shader']
    if sha((ROOT / shader['path']).read_bytes()) != shader['sha256']:
        raise ValueError('Current shared shader changed')
    inventory_path = OfficialSource().prepared_path / 'native-conversion/all-assets/inventory.json'
    inventory_raw = inventory_path.read_bytes()
    inventory = json.loads(inventory_raw)
    types = {(r['cab'].lower(), str(r['path_id'])):r['type'] for r in inventory['textures'] + inventory['shaders']}
    inputs = {previous_path.relative_to(ROOT).as_posix():sha(previous_raw),
              inventory_path.relative_to(ROOT).as_posix():sha(inventory_raw), shader['path']:shader['sha256']}
    for name in ('bind_current_map_entity_materials.py', 'prepare_unity_profession_reward_sprites.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    plans = []
    with Apk.current() as apk:
        if inventory['manifest'] != apk.version or not inventory['completed'] or previous['apk_sha256'] != apk.source.apk_sha256:
            raise ValueError('Current Material source changed')
        for pending in previous['pending']:
            name = pending['path']
            number = 13 if '/Map/13/' in name else 14
            table_path = ROOT / f'unity/Assets/Official/World/Map/{number}/Source/native-entity-materials.json'
            native_path = ROOT / f'assets/reference/official-map/map{number}-native-entity-materials-native-source-manifest.json'
            table_raw, native_raw = table_path.read_bytes(), native_path.read_bytes()
            old = next(r for r in json.loads(table_raw)['materials'] if r['path_id'] == Path(name).stem
                       and __import__('hashlib').md5(r['cab'].lower().encode()).hexdigest() == Path(name).parent.name)
            output, = [r for r in json.loads(native_raw)['outputs'] if r['path'] == name]
            cab = old['cab'].lower()
            bundle = apk.load(canonical_bundle_name(apk.cabs[cab], apk.index))
            file, = [f for f in serialized_files(bundle) if f.name.lower() == cab]
            obj = file.objects[int(old['path_id'])]
            current = obj.read_typetree()
            adapted = copy.deepcopy(old['fields'])
            adapted['m_SavedProperties']['m_Colors'] = current['m_SavedProperties']['m_Colors']
            if field_values(adapted) != field_values(current):
                raise ValueError('Material has changes outside color values')
            if sorted(references(current, obj, types), key=lambda r:r['field']) != sorted(original_references(old['pointers']), key=lambda r:r['field']):
                raise ValueError('Current Material dependency changed')
            before, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
            if not matching_hash(before, output['sha256']) or not matching_hash(meta, output['meta_sha256']):
                raise ValueError('Retained color Material changed')
            docs = documents(before.decode('utf8').replace('\r\n', '\n'))
            if set(docs) != {2100000} or set(docs[2100000]) != {'Material'}:
                raise ValueError('Material root format changed')
            native = docs[2100000]['Material']
            if native['serializedVersion'] != 8 or native['m_SavedProperties']['serializedVersion'] != 3:
                raise ValueError('Material version changed; validation required')
            colors = native['m_SavedProperties']['m_Colors']
            if isinstance(colors, dict):
                projected, sequence = colors, False
            elif isinstance(colors, list) and all(isinstance(r, dict) and len(r) == 1 for r in colors):
                projected, sequence = {k:v for r in colors for k, v in r.items()}, True
                if len(projected) != len(colors):
                    raise ValueError('Duplicate native color property')
            else:
                raise ValueError('Material color format changed; validation required')
            original_colors, new_colors = dict(old['fields']['m_SavedProperties']['m_Colors']), dict(current['m_SavedProperties']['m_Colors'])
            if set(projected) != set(original_colors):
                raise ValueError('Native color projection changed')
            for key, color in original_colors.items():
                if set(projected[key]) != set(color) or any(struct.pack('<f', projected[key][c]) != struct.pack('<f', v) for c, v in color.items()):
                    raise ValueError('Native color value differs from original source')
            native['m_SavedProperties']['m_Colors'] = [{k:v} for k, v in new_colors.items()] if sequence else new_colors
            body = yaml.dump({'Material':native}, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)
            payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n' + body).encode('utf8')
            if b'\r\n' in before:
                payload = payload.replace(b'\n', b'\r\n')
            if documents(payload.decode('utf8').replace('\r\n', '\n'))[2100000]['Material'] != native:
                raise ValueError('Color values changed during serialization')
            staged = work / str(number) / Path(name).name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            inputs.update({table_path.relative_to(ROOT).as_posix():sha(table_raw), native_path.relative_to(ROOT).as_posix():sha(native_raw)})
            plans.append(dict(path=name, sha256=sha(payload), previous_sha256=sha(before), meta_sha256=sha(meta),
                              staged=staged.relative_to(ROOT).as_posix(), source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                              colors=new_colors))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=plans,
                     replacement_policy='Existing Material format 8 and saved-property version 3. Replace all current official color values, retaining the prior dictionary or singleton-map sequence container, all other fields, GUIDs and references. Same-format replacement without runtime validation.')
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Material color input changed: ' + name)
    for row in plans:
        if sha((ROOT / row['path']).read_bytes()) != row['previous_sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Material changed while preparing colors')
    for row in plans:
        payload = (ROOT / row.pop('staged')).read_bytes()
        if sha(payload) != row['sha256']:
            raise ValueError('Staged Material changed')
        (ROOT / row['path']).write_bytes(payload)
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced current map color Materials:', len(plans))


if __name__ == '__main__':
    replace(ROOT / 'output/validation/map-material-colors-095493fc85f24591a814e576f1478838')
