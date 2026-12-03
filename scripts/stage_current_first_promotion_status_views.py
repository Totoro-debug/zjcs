"""Stage existing status prefabs with current original EC view hierarchies."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import UnityPy
import yaml

from bind_current_map14_environment_prefabs import hierarchy
from current_battle_entity_views import CurrentBattleEntityViews
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper, encode, sha
from stage_current_partner_detail_prefab_components import normalize

HISTORY = 'assets/reference/battle-animation/first-promotion-status-assets-source-manifest.json'
DRIVER = 'unity/Assets/Game/Runtime/Official/EntityViews/ECViewDriver.cs'


def empty(value):
    if isinstance(value, dict):
        return not value['m_PathID'] if set(value) == {'m_FileID', 'm_PathID'} else all(empty(v) for v in value.values())
    return all(empty(v) for v in value) if isinstance(value, list) else value in (None, '', False, 0)


def stage(work, selected=None, replacements=None):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    plan_path = work / 'current-first-promotion-status-view-plan.json'
    assert not plan_path.exists()
    source, schemas, old_schemas = OfficialSource(), CurrentSchemas(), CurrentSchemas(apk_assemblies=True)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, pending, old_bundles = {}, [], [], {}

    own_tools = {'scripts/stage_current_first_promotion_status_views.py', 'scripts/current_battle_entity_views.py',
        'unity/Assets/Game/Runtime/Official/BattleGridItemEntities/MyFightStatusShieldPersistent.cs'}

    def read(path):
        assert path not in dirty or path in own_tools, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    installed = {r['path']: r for r in history['outputs']}
    driver_meta = read(DRIVER + '.meta')
    read(DRIVER)
    driver_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', driver_meta)[1].decode()
    driver_pointer = dict(fileID=11500000, guid=driver_guid, type=3)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for record in history['originals']:
            entity, origin = record['id'], record['source']
            if selected is not None and entity not in selected:
                continue
            path, = [p for p in installed if p.endswith('/' + str(entity) + '.prefab')]
            native_input = '.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle'
            if origin['bundle'] not in old_bundles:
                old_raw = read(native_input)
                assert sha(old_raw) == origin.get('bundle_sha256', origin.get('raw_sha256'))
                assert len(old_raw) == origin.get('bundle_size', origin.get('raw_size'))
                assert hashlib.md5(old_raw).hexdigest() == origin['bundle_hash']
                old_bundles[origin['bundle']] = {str(o.path_id): o for o in UnityPy.load(Apk.decode(old_raw)).objects}
            before = old_bundles[origin['bundle']][origin['path_id']]
            current, = [o for o in apk.objects(origin['bundle']) if str(o.path_id) == origin['path_id']]
            a, b = hierarchy(before), hierarchy(current)
            assert not set(a) - set(b)
            added = {pid: b[pid] for pid in set(b) - set(a)}
            assert sorted(o.type.name for o in added.values()) == ['GameObject', 'MonoBehaviour', 'Transform']
            go, = [o for o in added.values() if o.type.name == 'GameObject']
            transform, = [o for o in added.values() if o.type.name == 'Transform']
            driver, = [o for o in added.values() if o.type.name == 'MonoBehaviour']
            script = driver.read(check_read=False).m_Script.read()
            assert script.m_ClassName == 'ECViewDriver'
            driver_fields = schemas.read(driver)
            try:
                CurrentBattleEntityViews.validate_registry(driver_fields)
            except ValueError as error:
                pending.append(dict(path=path, reason=str(error)))
                continue
            if selected is not None:
                for entry in driver_fields['references']['RefIds']:
                    name = entry['type']['class']
                    namespace = CurrentBattleEntityViews.namespace_for(name).split('.')[-1]
                    runtime = 'unity/Assets/Game/Runtime/Official/' + namespace + '/' + name + '.cs'
                    read(runtime)
                    read(runtime + '.meta')
                    read((source.prepared_path / 'official-code/client-source' / (name + '.cs')).relative_to(ROOT).as_posix())
                for name in ('ShieldRemainDataUpdateArgs', 'PlayPlayableByIndexData'):
                    read((source.prepared_path / 'official-code/client-source' / (name + '.cs')).relative_to(ROOT).as_posix())
                if entity in (24175, 24435):
                    legacy = 'unity/Assets/Game/Runtime/Official/BattleGridItemEntities/MyFightStatusShieldPersistent.cs'
                    read(legacy); read(legacy + '.meta')
                    for name in ('MyFightStatusShieldPersistent', 'MyFightStatusShieldBase'):
                        read((source.prepared_path / 'official-code/client-source' / (name + '.cs')).relative_to(ROOT).as_posix())
            old_fields, current_fields, obsolete_fields, mismatches = {}, {}, {}, []
            reference_changes = {}
            parent_pid = str(transform.read().m_Father.m_PathID)
            for pid, obj in a.items():
                new_obj = b[pid]
                assert obj.type.name == new_obj.type.name
                if obj.type.name == 'MonoBehaviour':
                    component_script = new_obj.read(check_read=False).m_Script.read()
                    name = '.'.join(filter(None, (component_script.m_Namespace, component_script.m_ClassName)))
                    new = schemas.read(new_obj)
                    try:
                        old = obj.read_typetree(nodes=schemas.tree(component_script.m_AssemblyName, name), check_read=True)
                    except ValueError:
                        old = obj.read_typetree(nodes=old_schemas.tree(component_script.m_AssemblyName, name), check_read=True)
                        removed = old.keys() - new.keys()
                        assert name == 'MyFightStatusDamageReduceAbsolute'
                        assert removed == {'MutilPlayablePrefabs', 'MutilFadeOutPlayablePrefab', 'RunOutPlayable', 'RunOutStopOnDestory'}
                        assert all(empty(old[k]) for k in removed)
                        obsolete_fields[pid] = sorted(removed)
                else:
                    old, new = obj.read_typetree(check_read=True), new_obj.read_typetree(check_read=True)
                old_fields[pid], current_fields[pid] = old, new
                comparable = {k: v for k, v in old.items() if k not in obsolete_fields.get(pid, [])}
                if pid == parent_pid:
                    comparable = deepcopy(comparable)
                    comparable['m_Children'].append(dict(m_FileID=0, m_PathID=transform.path_id))
                left, right = normalize(comparable, obj), normalize(new, new_obj)
                replacement = (replacements or {}).get(entity)
                if replacement and obj.type.name == 'MonoBehaviour' and name == replacement['class']:
                    field = replacement['field']
                    assert left[field] == replacement['before'] and right[field] == replacement['after']
                    left[field] = right[field]
                    reference_changes[pid] = replacement
                if left != right:
                    mismatches.append(pid)
            if mismatches:
                pending.append(dict(path=path, reason='Other native component fields or references changed', objects=mismatches))
                continue
            raw, meta = read(path), read(path + '.meta')
            assert installed[path]['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
            assert installed[path + '.meta']['sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
            docs = documents(raw.decode().replace('\r\n', '\n'))
            root_id, = [pid for pid, body in docs.items() if 'GameObject' in body and str(body['GameObject']['m_Name']) == str(entity)]
            local = {}

            def bind_ids(native, target):
                body = docs[target]['GameObject']
                assert str(body['m_Name']) == native.read().m_Name
                local[str(native.path_id)] = target
                objects = [r.component.deref() for r in native.read().m_Component]
                targets = [r['component']['fileID'] for r in body['m_Component']]
                assert len(objects) == len(targets)
                for obj, file_id in zip(objects, targets):
                    assert list(docs[file_id]) == [obj.type.name]
                    local[str(obj.path_id)] = file_id
                    if obj.type.name in ('Transform', 'RectTransform'):
                        children, mapped = obj.read().m_Children, docs[file_id][obj.type.name]['m_Children']
                        assert len(children) == len(mapped)
                        for child, destination in zip(children, mapped):
                            child_id = next(iter(docs[destination['fileID']].values()))['m_GameObject']['fileID']
                            bind_ids(child.read().m_GameObject.deref(), child_id)

            bind_ids(before, root_id)
            assert set(local) == set(a)
            aliases = {}

            def learn(value, projected, owner):
                if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return
                    assert isinstance(projected, dict) and 'fileID' in projected
                    key = tuple(normalize(value, owner)['pointer'])
                    if key in aliases:
                        assert (aliases[key]['fileID'], aliases[key].get('guid')) == (projected['fileID'], projected.get('guid'))
                    else:
                        aliases[key] = deepcopy(projected)
                elif isinstance(value, dict) and isinstance(projected, dict):
                    for key in value.keys() & projected.keys():
                        learn(value[key], projected[key], owner)
                elif isinstance(value, list) and isinstance(projected, list) and len(value) == len(projected):
                    for left, right in zip(value, projected):
                        learn(left, right, owner)

            for pid, obj in a.items():
                learn(old_fields[pid], docs[local[pid]][obj.type.name], obj)
            for change in reference_changes.values():
                key = tuple(change['after']['pointer'])
                assert key not in aliases
                aliases[key] = deepcopy(change['local_pointer'])
            for pid in added:
                assert int(pid) not in docs
                local[pid] = int(pid)

            def convert(value, owner):
                if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                    if not value['m_PathID']:
                        return dict(fileID=0)
                    if not value['m_FileID'] and str(value['m_PathID']) in local:
                        return dict(fileID=local[str(value['m_PathID'])])
                    return deepcopy(aliases[tuple(normalize(value, owner)['pointer'])])
                if isinstance(value, dict):
                    return {k: convert(v, owner) for k, v in value.items()}
                return [convert(v, owner) for v in value] if isinstance(value, list) else value

            registry = convert(driver_fields['references'], driver)
            for row in registry['RefIds']:
                namespace = CurrentBattleEntityViews.namespace_for(row['type']['class'])
                row['type']['ns'] = row['type']['asm'] = namespace
            updated = deepcopy(docs)
            for pid, change in reference_changes.items():
                updated[local[pid]]['MonoBehaviour'][change['field']] = deepcopy(change['local_pointer'])
            updated[local[parent_pid]]['Transform']['m_Children'].append(dict(fileID=local[str(transform.path_id)]))
            for pid, names in obsolete_fields.items():
                for name in names:
                    assert empty(old_fields[pid][name])
                    updated[local[pid]]['MonoBehaviour'].pop(name)
            native_go = go.read_typetree(check_read=True)
            assert set(native_go) == {'m_Component', 'm_Layer', 'm_Name', 'm_Tag', 'm_IsActive'} and native_go['m_Tag'] == 0
            go_body = deepcopy(docs[root_id]['GameObject'])
            go_body.update(m_Name=native_go['m_Name'], m_Layer=native_go['m_Layer'], m_IsActive=int(native_go['m_IsActive']),
                m_Component=convert(native_go['m_Component'], go), m_TagString='Untagged')
            updated[local[str(go.path_id)]] = dict(GameObject=go_body)
            native_transform = transform.read_typetree(check_read=True)
            assert set(native_transform) == {'m_GameObject', 'm_LocalRotation', 'm_LocalPosition', 'm_LocalScale', 'm_Children', 'm_Father'}
            transform_body = deepcopy(docs[local[parent_pid]]['Transform'])
            assert all(v == 0 for v in transform_body['m_LocalEulerAnglesHint'].values())
            transform_body.update(convert(native_transform, transform))
            updated[local[str(transform.path_id)]] = dict(Transform=transform_body)
            basic = next(body['MonoBehaviour'] for body in docs.values() if 'MonoBehaviour' in body)
            base_fields = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
                'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Script', 'm_Name', 'm_EditorClassIdentifier'}
            mono = {k: deepcopy(v) for k, v in basic.items() if k in base_fields}
            mono.update(m_GameObject=dict(fileID=local[str(go.path_id)]), m_Script=driver_pointer,
                m_Enabled=driver_fields['m_Enabled'], m_Name=driver_fields['m_Name'],
                mECViews=deepcopy(driver_fields['mECViews']), references=registry)
            assert set(driver_fields) == {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name', 'mECViews', 'references'}
            updated[local[str(driver.path_id)]] = dict(MonoBehaviour=mono)
            changed = {local[parent_pid]} | {local[p] for p in obsolete_fields} | {local[p] for p in reference_changes}
            newline = b'\r\n' if b'\r\n' in raw else b'\n'

            def block(file_id):
                body = updated[file_id]
                class_id = {'GameObject': 1, 'Transform': 4, 'MonoBehaviour': 114}[next(iter(body))]
                return (f'--- !u!{class_id} &{file_id}\n' + yaml.dump(body, Dumper=Dumper,
                    allow_unicode=True, sort_keys=False, width=1000000)).encode().replace(b'\n', newline)

            result = b''
            for original_block in re.split(rb'(?m)(?=^--- !u!\d+ &-?\d+\r?$)', raw):
                match = re.match(rb'--- !u!\d+ &(-?\d+)', original_block)
                file_id = int(match[1]) if match else None
                result += block(file_id) if file_id in changed else original_block
            for obj in (go, transform, driver):
                result += block(local[str(obj.path_id)])
            assert documents(result.decode().replace('\r\n', '\n')) == updated
            assert set(updated) == set(docs) | {local[p] for p in added}
            staged = work / 'first-promotion-status-view-staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(result)
            outputs.append(dict(path=path, id=entity, previous_sha256=sha(raw), sha256=sha(result), meta_sha256=sha(meta),
                staged=staged.relative_to(ROOT).as_posix(), source=apk.provenance(current),
                historical=dict(receipt=HISTORY, input=native_input, input_sha256=inputs[native_input]),
                added={pid: dict(type=o.type.name, file_id=local[pid], sha256=sha(o.get_raw_data())) for pid, o in added.items()},
                native_driver=dict(source=apk.provenance(driver), sha256=sha(driver.get_raw_data()), fields=driver_fields),
                obsolete_empty_fields=obsolete_fields,
                replaced_references=reference_changes,
                format='Current original child hierarchy and complete managed view registry; existing IDs/GUIDs and native dependency aliases retained. Actual formal battle lifecycle/rendering validation required.'))
            inputs.pop(path)
            if len(outputs) % 20 == 0:
                print('Staged authenticated status view hierarchies:', len(outputs), flush=True)
        read(apk.native_union_identity['path'])
    for name in ('scripts/stage_current_first_promotion_status_views.py', 'scripts/current_battle_entity_views.py',
            'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/prepare_current_partner_native.py',
            'scripts/stage_current_partner_detail_prefab_components.py', 'scripts/refresh_current_battle_bgm_assets.py'):
        read(name)
    for name in ('code-manifest.json', 'apk-code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    apk_code = json.loads((source.prepared_path / 'apk-code-manifest.json').read_bytes())
    for directory in (source.prepared_path / 'native-conversion/changed-inputs/Managed', ROOT / apk_code['decoded_directory']):
        for path in directory.glob('*.dll'):
            read(path.relative_to(ROOT).as_posix())
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert outputs
    if selected is not None:
        assert {r['id'] for r in outputs} | {int(Path(r['path']).stem) for r in pending} == selected
    plan_path.write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, schemas=schemas.records, historical_compatible_schemas=old_schemas.records,
        validation_required=True, installed=False,
        operation='Stage only existing first-promotion status prefabs. Authenticate original raw bundles and installed output bytes; compare every complete retained current native field and real pointer, including identical raw bytes. Add only the three authored current child objects, map complete managed registries to existing formal view classes and already-installed dependency aliases, preserve all old document bytes except actual changed fields, and drop only officially removed empty legacy fields. Unsupported new event types and changed dependency objects remain pending; no unused prefab or asset converted.')))
    print('Staged current status view hierarchies:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--ids', type=int, nargs='+', help='Stage only these existing historical status entries.')
    args = parser.parse_args()
    stage(args.work.resolve(), set(args.ids) if args.ids else None)
