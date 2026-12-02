"""Replace existing Map14 component contents while retaining the native YAML format."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess

import yaml

from bind_current_map14_environment_prefabs import hierarchy
from bind_current_unchanged_map14_prefabs import SOURCE, BINDING
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper, encode, sha
from refresh_current_weapon_meshes import same_native_fields
from replace_current_native_images import serialization_format


RECEIPT = 'assets/reference/official-map/current-map14-entity-component-fields-source-manifest.json'
PRIOR = 'assets/reference/official-map/current-map14-unchanged-entity-prefabs-source-manifest.json'
CORE = {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name'}
EDITOR = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
          'm_EditorHideFlags', 'm_EditorClassIdentifier'}


def stage(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, pending = {}, [], []

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    prior = json.loads(read(PRIOR))
    snapshot = prior['historical_input_snapshot']
    original_raw = subprocess.check_output(['git', 'show', snapshot['revision'] + ':' + SOURCE])
    assert sha(original_raw) == snapshot['sha256']
    original = json.loads(original_raw)
    current_original = json.loads(read(SOURCE))
    for key in ('selection', 'inputs'):
        assert current_original[key] == original[key]
    component_snapshot = json.loads((work / 'map14-entity-components-snapshot.json').read_bytes())
    component_raw = subprocess.check_output(['git', 'show', component_snapshot['revision'] + ':' + component_snapshot['path']])
    assert sha(component_raw) == component_snapshot['sha256'] == original['outputs'][0]['sha256']
    old_fields = {(r['cab'].lower(), str(r['path_id'])): r for r in json.loads(component_raw)['components']}
    binding = json.loads(read(BINDING))
    installed = {r['originalPath']: (i, r) for i, r in enumerate(binding['bindings'])}
    old_inputs = {r['name']: r for r in original['inputs']}
    selection = json.loads((work / 'map14-prefab-graph-comparison.json').read_bytes())['pending']
    wanted = {r['original_path'] for r in selection if r.get('externals_changed') is False}
    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        loaded = {}
        for row in original['selection']['prefabs']:
            if row['path'] not in wanted:
                continue
            index, installed_row = installed[row['path']]
            path = installed_row['prefab']['path']
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Concurrent prefab edit'))
                continue
            name = row['source']['bundle']
            previous_input = old_inputs[name]
            old_path = '.tools/source-packages/cloud/DefaultPackage/' + previous_input['raw_md5'] + '.bundle'
            if name not in loaded:
                raw = read(old_path)
                assert sha(raw) == previous_input['raw_sha256']
                env = UnityPy.load(Apk.decode(raw))
                loaded[name] = {str(o.path_id): o for o in env.objects}
            before = loaded[name][row['source']['path_id']]
            current = apk.asset(name, row.get('container_path', row['path']))
            a, b = hierarchy(before), hierarchy(current)
            if a.keys() != b.keys() or [e.path for e in before.assets_file.externals] != [e.path for e in current.assets_file.externals]:
                pending.append(dict(path=path, reason='Hierarchy or external table requires separate migration'))
                continue
            changed = [pid for pid in a if a[pid].get_raw_data() != b[pid].get_raw_data()]
            if any(a[pid].type.name != 'MonoBehaviour' or b[pid].type.name != 'MonoBehaviour' for pid in changed):
                pending.append(dict(path=path, reason='Native builtin object changes need their own conversion'))
                continue
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw.replace(b'\r\n', b'\n')) == installed_row['prefab']['sha256']
            assert sha(meta.replace(b'\r\n', b'\n')) == installed_row['meta']['sha256']
            old_docs = documents(raw.decode().replace('\r\n', '\n'))
            updated = deepcopy(old_docs)
            root_id = int(installed_row['fileID'])
            local_ids = {}

            def bind(go, local_go):
                assert go.read().m_Name == old_docs[local_go]['GameObject']['m_Name']
                local_ids[go.path_id] = local_go
                components = [pair.component.deref() for pair in go.read().m_Component]
                local_components = [pair['component']['fileID'] for pair in old_docs[local_go]['GameObject']['m_Component']]
                assert len(components) == len(local_components)
                for obj, local_id in zip(components, local_components):
                    assert list(old_docs[local_id]) == [obj.type.name]
                    local_ids[obj.path_id] = local_id
                    if obj.type.name in ('Transform', 'RectTransform'):
                        old_children = obj.read().m_Children
                        new_children = old_docs[local_id][obj.type.name]['m_Children']
                        assert len(old_children) == len(new_children)
                        for child, local in zip(old_children, new_children):
                            target_go = next(iter(old_docs[local['fileID']].values()))['m_GameObject']['fileID']
                            bind(child.read().m_GameObject.deref(), target_go)

            bind(before, root_id)
            assert {str(pid) for pid in local_ids} == a.keys()
            changes = []
            try:
                for pid, obj in b.items():
                    if obj.type.name != 'MonoBehaviour' or pid in changed:
                        continue
                    saved = old_fields[(a[pid].assets_file.name.lower(), pid)]
                    assert saved['payload_sha256'] == sha(obj.get_raw_data())
                    fields = schemas.read(obj)
                    same_native_fields(fields, saved['fields'])
                    same_native_fields(saved['fields'], fields)
                for pid in changed:
                    old_obj, obj = a[pid], b[pid]
                    saved = old_fields[(old_obj.assets_file.name.lower(), pid)]
                    assert saved['payload_sha256'] == sha(old_obj.get_raw_data())
                    native = schemas.read(obj)
                    script = obj.read(check_read=False).m_Script.read()
                    assert saved['type'] == '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                    assert saved['assembly'].removesuffix('.dll') == script.m_AssemblyName.removesuffix('.dll')
                    local_id = local_ids[int(pid)]
                    body = old_docs[local_id]['MonoBehaviour']
                    assert set(body) - EDITOR == set(native), 'Component root field layout changed'
                    pointers = {}

                    def key(value):
                        if value['m_FileID']:
                            cab = old_obj.assets_file.externals[value['m_FileID'] - 1].path.rsplit('/', 1)[-1].lower()
                        else:
                            cab = old_obj.assets_file.name.lower()
                        return cab, int(value['m_PathID'])

                    def learn(value, target):
                        if isinstance(value, dict):
                            if value.keys() == {'m_FileID', 'm_PathID'}:
                                if value['m_PathID']:
                                    assert isinstance(target, dict) and 'fileID' in target
                                    identity = key(value)
                                    assert identity not in pointers or pointers[identity] == target
                                    pointers[identity] = target
                            elif isinstance(target, dict):
                                for k in value.keys() & target.keys():
                                    if k != 'm_Script':
                                        learn(value[k], target[k])
                        elif isinstance(value, list) and isinstance(target, list):
                            assert len(value) == len(target)
                            for left, right in zip(value, target):
                                learn(left, right)

                    learn(saved['fields'], body)

                    def project(value):
                        if isinstance(value, dict):
                            if value.keys() == {'m_FileID', 'm_PathID'}:
                                if not value['m_PathID']:
                                    return dict(fileID=0)
                                if not value['m_FileID'] and int(value['m_PathID']) in local_ids:
                                    return dict(fileID=local_ids[int(value['m_PathID'])])
                                return deepcopy(pointers[key(value)])
                            return {k: project(v) for k, v in value.items()}
                        if isinstance(value, list):
                            return [project(v) for v in value]
                        return int(value) if isinstance(value, bool) else value

                    replacement = deepcopy(body)
                    for field, value in native.items():
                        if field != 'm_Script':
                            replacement[field] = project(value)
                    updated[local_id]['MonoBehaviour'] = replacement
                    changes.append(dict(path_id=pid, file_id=local_id, type=saved['type'], fields=native,
                        previous_object_sha256=sha(old_obj.get_raw_data()), object_sha256=sha(obj.get_raw_data()),
                        retained_pointer_bindings=[dict(cab=k[0], path_id=str(k[1]), pointer=v) for k, v in pointers.items()]))
                parts = re.split(rb'(?m)(?=^--- !u!\d+ &-?\d+\r?$)', raw)
                replacements = {}
                for change in changes:
                    local_id = change['file_id']
                    header = f'--- !u!114 &{local_id}\n'
                    payload = (header + yaml.dump(updated[local_id], Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)).encode()
                    old_block, = [p for p in parts if re.match(rb'--- !u!114 &' + str(local_id).encode() + rb'\r?\n', p)]
                    assert serialization_format(old_block) == serialization_format(payload), 'Component serialization format changes'
                    if b'\r\n' in raw:
                        payload = payload.replace(b'\n', b'\r\n')
                    replacements[local_id] = payload
                result = b''
                for part in parts:
                    match = re.match(rb'--- !u!\d+ &(-?\d+)', part)
                    result += replacements.get(int(match[1]), part) if match else part
                # Historical native prefab receipts and Git blobs use LF;
                # accept a CRLF checkout without changing unrelated lines in Git.
                result = result.replace(b'\r\n', b'\n')
                restored = documents(result.decode().replace('\r\n', '\n'))
                same_native_fields(updated, restored)
                same_native_fields(restored, updated)
            except (AssertionError, KeyError, ValueError) as error:
                pending.append(dict(path=path, reason=str(error)))
                inputs.pop(path)
                continue
            target = work / 'map14-fields-staged' / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(result)
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(result), meta_sha256=sha(meta),
                source=apk.provenance(current), object_sha256=sha(current.get_raw_data()), changes=changes,
                objects={pid: dict(type=o.type.name, sha256=sha(o.get_raw_data())) for pid, o in b.items()},
                historical=dict(receipt=BINDING, pointer='/bindings/' + str(index), record=installed_row),
                historical_native_input=dict(path=old_path, sha256=inputs[old_path]),
                format='Existing prefab hierarchy, object classes/IDs, component root field layouts and managed-reference container version retained; array entries and values follow current complete native fields'))
            inputs.pop(path)
        read(apk.native_union_identity['path'])
    for name in ('scripts/refresh_current_map14_entity_fields.py', 'scripts/refresh_current_battle_bgm_assets.py',
                 'scripts/bind_current_map14_environment_prefabs.py', 'scripts/bind_current_unchanged_map14_prefabs.py',
                 'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py',
                 'scripts/official_apk.py', 'scripts/prepare_current_partner_native.py', 'scripts/prepare_partner_card_native.py',
                 'scripts/refresh_current_weapon_meshes.py',
                 'scripts/prepare_unity_map13_native_sprite_yaml.py', 'scripts/replace_current_native_images.py'):
        read(name)
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():
        managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for path in managed.glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_input_snapshot=snapshot, historical_component_snapshot=component_snapshot,
        outputs=outputs, pending=pending, schemas=schemas.records,
        operation='Replace only existing Map14 component contents with complete current native fields. Keep the complete native hierarchy and external table fixed; other objects retain exact raw bytes. Recover local IDs and external GUID bindings from authenticated original inputs, cached complete fields and installed historical prefab snapshots. Preserve script pointers and original managed type names. Arrays retain their serialized containers while entries and parameter values are updated; changed root schemas and unknown pointers require separate migration. Same prefab serialization format: no runtime validation. Existing runtime-script integration and unrelated dependencies remain separate scopes.')
    (work / 'current-map14-entity-fields-plan.json').write_bytes(encode(proof))
    print('Staged current entity prefabs:', len(outputs), 'pending:', len(pending), flush=True)


def install(work):
    proof = json.loads((work / 'current-map14-entity-fields-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    for path, digest in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'map14-fields-staged' / row['path']).read_bytes()) == row['sha256']
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((work / 'map14-fields-staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current entity prefabs:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
