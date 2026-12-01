"""Replace current map Material float properties and their existing shared shader."""
import argparse
from collections import defaultdict
import copy
import gc
import json
from pathlib import Path
import re
import struct
import subprocess

from bind_current_map_entity_materials import field_values, references, original_references, matching_hash
from bind_current_materials import sha
from official_apk import Apk, ROOT, canonical_bundle_name
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_bundle_inputs import serialized_files
from prepare_unity_profession_reward_sprites import Dumper
from replace_current_native_shaders import program_domains
from synchronize_shader_program_config import synchronize, FILTER
import yaml


SHADER = 'unity/Assets/Game/Runtime/Official/World/NativeWater/Shaders/EnvironmentNoise.shader'


def replace(work, previous_receipt=None):
    destination = ROOT / ('assets/reference/official-map/current-map-material-properties-additional-source-manifest.json'
                          if previous_receipt else 'assets/reference/official-map/current-map-material-properties-source-manifest.json')
    if destination.exists():
        raise FileExistsError(destination)
    if not work.resolve().is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    previous_raw = previous_receipt.read_bytes() if previous_receipt else None
    previous = json.loads(previous_raw) if previous_raw else None
    selected = OfficialSource()
    base = selected.prepared_path / 'native-conversion'
    inventory_path = base / 'all-assets/inventory.json'
    inventory_raw = inventory_path.read_bytes()
    inventory = json.loads(inventory_raw)
    source_path = base / 'source-manifest.json'
    source_raw = source_path.read_bytes()
    prepared = json.loads(source_raw)
    if (inventory['manifest'] != selected.version or not inventory['completed']
            or inventory['input_manifest_sha256'] != sha(source_raw)
            or prepared['apk_sha256'] != selected.apk_sha256):
        raise ValueError('Current map Material source inventory changed')
    types = {(r['cab'].lower(), str(r['path_id'])):r['type'] for r in inventory['textures'] + inventory['shaders']}
    cache = base / 'all-assets/windows-shaders'
    cache_path = cache / 'source-manifest.json'
    cache_raw = cache_path.read_bytes()
    cache_receipt = json.loads(cache_raw)
    if cache_receipt['manifest'] != selected.version or not cache_receipt['completed'] or cache_receipt['unresolved']:
        raise ValueError('Current Windows shader conversion is incomplete')
    current_shader, = [r for r in cache_receipt['shaders'] if r['source']['input'] == 'inputs/DefaultPackage/defaultpackage_unityshaders.bundle'
                       and r['source']['path_id'] == '-1464726073327024352' and r['source']['name'] == 'Effect/Noise_Mask_Pro']
    shader_receipt_path = ROOT / 'assets/reference/official-map/map14-entity-shaders-source-manifest.json'
    shader_receipt_raw = shader_receipt_path.read_bytes()
    historical_shader, = [r for r in json.loads(shader_receipt_raw)['outputs'] if r['path'] == SHADER and r['original_shader'] == 'Effect/Noise_Mask_Pro']
    shader_before = (ROOT / SHADER).read_bytes()
    shader_meta = (ROOT / (SHADER + '.meta')).read_bytes()
    if not matching_hash(shader_before, historical_shader['sha256']) and not (previous
            and sha(shader_before) == previous['shader']['sha256'] and sha(shader_meta) == previous['shader']['meta_sha256']):
        raise ValueError('Shared map shader needs source-history recovery')
    shader_payload = (cache / current_shader['path']).read_bytes()
    if sha(shader_payload) != current_shader['sha256']:
        raise ValueError('Current converted map shader changed')
    for program in current_shader['programs']:
        if sha((cache / program['path']).read_bytes()) != program['sha256']:
            raise ValueError('Current original GPU program changed')
    old_domains, new_domains = program_domains(shader_before), program_domains(shader_payload)
    if len(old_domains) != len(new_domains) or any(a[:2] != b[:2] or not set(a[2]) <= set(b[2]) for a, b in zip(old_domains, new_domains)):
        raise ValueError('Shared shader format or keyword interpretation changed; validation required')
    shader_name, = re.findall(rb'\bShader\s+("[^"\r\n]+")\s*\{', shader_before)
    shader_payload, replaced = re.subn(rb'\bShader\s+"[^"\r\n]+"\s*\{', b'Shader ' + shader_name + b' {', shader_payload, count=1)
    if replaced != 1:
        raise ValueError('Current shader has no unique load identity')
    if b'\r\n' in shader_before:
        shader_payload = shader_payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    shader_guid, = re.findall(rb'^guid: ([0-9a-f]{32})', shader_meta, re.M)
    filter_before = (ROOT / FILTER).read_bytes()
    filter_head = subprocess.check_output(['git', 'show', 'HEAD:' + FILTER], cwd=ROOT)
    (work / 'filter-before.cs').write_bytes(filter_before)
    (work / 'filter-head.cs').write_bytes(filter_head)
    dirty = set(subprocess.check_output(['git', 'diff', '--name-only', '-z', 'HEAD'], cwd=ROOT).decode('utf8').split('\0'))
    if SHADER in dirty or SHADER + '.meta' in dirty:
        raise ValueError('Shared map shader has concurrent edits')
    inputs = {inventory_path.relative_to(ROOT).as_posix():sha(inventory_raw), source_path.relative_to(ROOT).as_posix():sha(source_raw),
              cache_path.relative_to(ROOT).as_posix():sha(cache_raw), shader_receipt_path.relative_to(ROOT).as_posix():sha(shader_receipt_raw)}
    if previous_receipt:
        inputs[previous_receipt.relative_to(ROOT).as_posix()] = sha(previous_raw)
    selected_paths = {r['path'] for r in previous['pending']} if previous else None
    for name in ('bind_current_map_entity_materials.py', 'synchronize_shader_program_config.py', 'replace_current_native_shaders.py',
                 'prepare_unity_profession_reward_sprites.py'):
        inputs['scripts/' + name] = sha((ROOT / 'scripts' / name).read_bytes())
    tasks = defaultdict(list)
    for number in (13, 14):
        receipt = ROOT / f'assets/reference/official-map/current-map{number}-entity-materials-source-manifest.json'
        table = ROOT / f'unity/Assets/Official/World/Map/{number}/Source/native-entity-materials.json'
        receipt_raw, table_raw = receipt.read_bytes(), table.read_bytes()
        native_receipt = ROOT / f'assets/reference/official-map/map{number}-native-entity-materials-native-source-manifest.json'
        native_raw = native_receipt.read_bytes()
        outputs = {r['path']:r for r in json.loads(native_raw)['outputs']}
        originals = {(r['cab'].lower(), r['path_id']):r for r in json.loads(table_raw)['materials']}
        for row in json.loads(receipt_raw)['pending']:
            if row['reason'].startswith('Replace changed current Material fields:') and (selected_paths is None or row['path'] in selected_paths):
                tasks[row['cab']].append(dict(map=number, old=originals[row['cab'], row['path_id']], output=outputs[row['path']]))
        inputs.update({p.relative_to(ROOT).as_posix():sha(raw) for p, raw in ((receipt, receipt_raw), (table, table_raw), (native_receipt, native_raw))})
    plans, pending = [], []
    cabinets = sorted(tasks)
    print('Retained map float-property scope:', sum(len(r) for r in tasks.values()), 'materials', flush=True)
    for start in range(0, len(cabinets), 60):
        with Apk.current() as apk:
            if apk.version != selected.version or apk.source.apk_sha256 != selected.apk_sha256:
                raise ValueError('Selected official source changed')
            shader_obj = next(o for o in apk.objects('defaultpackage_unityshaders.bundle') if str(o.path_id) == current_shader['source']['path_id'])
            if sha(shader_obj.get_raw_data()) != current_shader['source']['object_sha256']:
                raise ValueError('Converted map shader source identity changed')
            shader_source = apk.provenance(shader_obj)
            for cab in cabinets[start:start + 60]:
                loaded = apk.load(canonical_bundle_name(apk.cabs[cab], apk.index))
                file, = [f for f in serialized_files(loaded) if f.name.lower() == cab]
                for task in tasks[cab]:
                    original, output = task['old'], task['output']
                    name = output['path']
                    try:
                        if name in dirty or name + '.meta' in dirty:
                            raise ValueError('Concurrent Material edits')
                        before, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
                        if not matching_hash(before, output['sha256']) or not matching_hash(meta, output['meta_sha256']):
                            raise ValueError('Material differs from its historical snapshot')
                        obj = file.objects[int(original['path_id'])]
                        if obj.type.name != 'Material' or original['shader']['path_id'] != current_shader['source']['path_id']:
                            raise ValueError('Material requires a different current shader')
                        current = obj.read_typetree()
                        old_floats = dict(original['fields']['m_SavedProperties']['m_Floats'])
                        new_floats = dict(current['m_SavedProperties']['m_Floats'])
                        if (len(new_floats) != len(current['m_SavedProperties']['m_Floats'])
                                or set(new_floats) - set(old_floats) - {'_UseSoftDissolve', '_DissolveSoftness'}
                                or set(old_floats) - set(new_floats)):
                            raise ValueError('Material has additional property changes')
                        adapted = copy.deepcopy(original['fields'])
                        adapted['m_SavedProperties']['m_Floats'] = current['m_SavedProperties']['m_Floats']
                        if field_values(adapted) != field_values(current):
                            raise ValueError('Material has changes outside its float properties')
                        if sorted(references(current, obj, types), key=lambda r:r['field']) != sorted(original_references(original['pointers']), key=lambda r:r['field']):
                            raise ValueError('Material dependency identity changed')
                        docs = documents(before.decode('utf8').replace('\r\n', '\n'))
                        if set(docs) != {2100000} or set(docs[2100000]) != {'Material'}:
                            raise ValueError('Native Material format changed; validation required')
                        native = docs[2100000]['Material']
                        if native['serializedVersion'] != 8 or native['m_SavedProperties']['serializedVersion'] != 3 or native['m_Shader'].get('guid') != shader_guid.decode():
                            raise ValueError('Material format or installed shader binding changed')
                        floats = native['m_SavedProperties']['m_Floats']
                        if isinstance(floats, dict):
                            float_values, sequence_style = floats, False
                        elif isinstance(floats, list) and all(isinstance(item, dict) and len(item) == 1 for item in floats):
                            float_values = {key:value for item in floats for key, value in item.items()}
                            if len(float_values) != len(floats):
                                raise ValueError('Duplicate native Material float property')
                            sequence_style = True
                        else:
                            raise ValueError('Native float property format changed; validation required')
                        if set(float_values) != set(old_floats) or any(struct.pack('<f', float_values[k]) != struct.pack('<f', v) for k, v in old_floats.items()):
                            raise ValueError('Native float projection differs from official source')
                        native['m_SavedProperties']['m_Floats'] = [{key:value} for key, value in new_floats.items()] if sequence_style else new_floats
                        body = yaml.dump({'Material':native}, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)
                        payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n' + body).encode('utf8')
                        if b'\r\n' in before:
                            payload = payload.replace(b'\n', b'\r\n')
                        emitted = documents(payload.decode('utf8').replace('\r\n', '\n'))[2100000]['Material']
                        if emitted != native:
                            raise ValueError('Material values changed during serialization')
                        staged = work / 'staged' / name
                        staged.parent.mkdir(parents=True, exist_ok=True)
                        staged.write_bytes(payload)
                        plans.append(dict(path=name, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta),
                                          mapClassId=task['map'], source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                                          floats=new_floats, added_floats={k:new_floats[k] for k in set(new_floats)-set(old_floats)}))
                    except (ValueError, KeyError, FileNotFoundError) as error:
                        pending.append(dict(path=name, reason=str(error)))
        gc.collect()
        print('Compared CABs:', min(start + 60, len(cabinets)), '/', len(cabinets), 'staged:', len(plans), 'pending:', len(pending), flush=True)
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Map Material input changed: ' + name)
    if (ROOT / SHADER).read_bytes() != shader_before or (ROOT / (SHADER + '.meta')).read_bytes() != shader_meta or (ROOT / FILTER).read_bytes() != filter_before:
        raise ValueError('Shared shader or filter changed during staging')
    for row in plans:
        if sha((ROOT / row['path']).read_bytes()) != row['previous_sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Map Material changed during staging')
    (ROOT / SHADER).write_bytes(shader_payload)
    working_filter, _ = synchronize(filter_before)
    staged_filter, configuration = synchronize(filter_head)
    (ROOT / FILTER).write_bytes(working_filter)
    (work / 'filter-index.cs').write_bytes(staged_filter)
    for row in plans:
        payload = (work / 'staged' / row['path']).read_bytes()
        if sha(payload) != row['sha256']:
            raise ValueError('Staged Material changed')
        path = ROOT / row['path']
        temporary = path.with_name(path.name + '.current.tmp')
        temporary.write_bytes(payload)
        temporary.replace(path)
    proof = dict(manifest=selected.version, apk_sha256=selected.apk_sha256,
                 generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=plans, pending=pending,
                 shader=dict(path=SHADER, previous_sha256=sha(shader_before), sha256=sha(shader_payload), meta_sha256=sha(shader_meta),
                             source=shader_source, original_sha256=current_shader['source']['object_sha256'],
                             load_name=shader_name.decode(), programs_per_pass=len(new_domains[0][2])),
                 program_filter=dict(path=FILTER, committed_sha256=sha(staged_filter), configuration=configuration),
                 replacement_policy='Existing native map Material format 8/saved-property version 3 only. Replace current official float-property data including soft-dissolve parameters, preserving each existing dictionary or native singleton-map sequence representation. Retain all other native fields, GUIDs and object references. Replace or retain the already used shared Windows shader from its complete current DefaultPackage conversion, retaining its local alias and matching CGPROGRAM/pass/keyword container format. Synchronize exact program filter counts and totals while preserving other sessions\' edits. Same-format direct replacement without runtime validation; additional changes remain pending.')
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed current map Material properties:', len(plans), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--previous', type=Path, help='Finish only the pending scope of a prior property replacement receipt')
    args = parser.parse_args()
    replace(args.work, args.previous.resolve() if args.previous else None)
