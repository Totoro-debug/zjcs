"""Replace existing ECViewDriver data after resolving reordered native references."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import yaml

from bind_current_map14_environment_prefabs import hierarchy
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, Apk, UnityPy
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper, encode, sha
from refresh_current_weapon_meshes import same_native_fields
from replace_current_native_images import serialization_format
from official_source import OfficialSource


RECEIPT = 'assets/reference/official-map/current-map14-reindexed-view-fields-source-manifest.json'
PRIOR = 'assets/reference/official-map/current-map14-unchanged-entity-prefabs-source-manifest.json'
BINDING = 'assets/reference/official-map/map14-entity-prefab-catalog-binding-source-manifest.json'
EDITOR = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
    'm_EditorHideFlags', 'm_EditorClassIdentifier'}


def identity(value, owner):
    cab = owner.assets_file.externals[value['m_FileID'] - 1].path.rsplit('/', 1)[-1] if value['m_FileID'] else owner.assets_file.name
    return cab.lower(), int(value['m_PathID'])


def normalized(value, owner):
    if isinstance(value, dict):
        if value.keys() == {'m_FileID', 'm_PathID'}:
            return {'pointer': list(identity(value, owner)) if value['m_PathID'] else None}
        return {k: normalized(v, owner) for k, v in value.items()}
    if isinstance(value, list):
        return [normalized(v, owner) for v in value]
    return value


def refresh(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, staged, loaded, pending = {}, [], {}, {}, []

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    prior, binding = json.loads(read(PRIOR)), json.loads(read(BINDING))
    snapshot = prior['historical_input_snapshot']
    historical_raw = subprocess.check_output(['git', 'show', snapshot['revision'] + ':' + snapshot['path']])
    assert sha(historical_raw) == snapshot['sha256']
    historical = json.loads(historical_raw)
    field_snapshot = json.loads((work / 'map14-entity-components-snapshot.json').read_bytes())
    field_raw = subprocess.check_output(['git', 'show', field_snapshot['revision'] + ':' + field_snapshot['path']])
    assert sha(field_raw) == field_snapshot['sha256'] == historical['outputs'][0]['sha256']
    old_fields = {(r['cab'].lower(), str(r['path_id'])): r for r in json.loads(field_raw)['components']}
    wanted = {r['original_path'] for r in json.loads((work / 'map14-next-reindexed-view-fields-selection.json').read_bytes())}
    selected = {r['path']: r for r in historical['selection']['prefabs']}
    installed = {r['originalPath']: (i, r) for i, r in enumerate(binding['bindings'])}
    old_inputs = {r['name']: r for r in historical['inputs']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for original_path in sorted(wanted):
            selection = selected[original_path]
            index, record = installed[original_path]
            path = record['prefab']['path']
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw.replace(b'\r\n', b'\n')) == record['prefab']['sha256']
            assert sha(meta.replace(b'\r\n', b'\n')) == record['meta']['sha256']
            name = selection['source']['bundle']
            old_input = old_inputs[name]
            old_path = '.tools/source-packages/cloud/DefaultPackage/' + old_input['raw_md5'] + '.bundle'
            if name not in loaded:
                old_raw = read(old_path)
                assert sha(old_raw) == old_input['raw_sha256']
                env = UnityPy.load(Apk.decode(old_raw))
                loaded[name] = {str(o.path_id): o for o in env.objects}
            before = loaded[name][selection['source']['path_id']]
            current = apk.asset(name, selection.get('container_path', original_path))
            a, b = hierarchy(before), hierarchy(current)
            assert a.keys() == b.keys() and all(a[p].type.name == b[p].type.name for p in a)
            docs = documents(raw.decode().replace('\r\n', '\n'))
            local_ids = {}

            def bind(go, local_id):
                assert go.read().m_Name == docs[local_id]['GameObject']['m_Name']
                local_ids[go.path_id] = local_id
                components = [p.component.deref() for p in go.read().m_Component]
                local = [p['component']['fileID'] for p in docs[local_id]['GameObject']['m_Component']]
                assert len(components) == len(local)
                for obj, target in zip(components, local):
                    assert list(docs[target]) == [obj.type.name]
                    local_ids[obj.path_id] = target
                    if obj.type.name in ('Transform', 'RectTransform'):
                        children = obj.read().m_Children
                        targets = docs[target][obj.type.name]['m_Children']
                        assert len(children) == len(targets)
                        for child, child_target in zip(children, targets):
                            node = next(iter(docs[child_target['fileID']].values()))['m_GameObject']['fileID']
                            bind(child.read().m_GameObject.deref(), node)

            bind(before, int(record['fileID']))
            assert {str(k) for k in local_ids} == a.keys()
            shared = {}

            def learn(value, target, owner):
                if isinstance(value, dict):
                    if value.keys() == {'m_FileID', 'm_PathID'}:
                        if value['m_PathID']:
                            key = identity(value, owner)
                            assert isinstance(target, dict) and 'fileID' in target
                            assert key not in shared or shared[key] == target
                            shared[key] = target
                    elif isinstance(target, dict):
                        for key in value.keys() & target.keys() - {'m_Script'}:
                            learn(value[key], target[key], owner)
                elif isinstance(value, list) and isinstance(target, list):
                    assert len(value) == len(target)
                    for left, right in zip(value, target):
                        learn(left, right, owner)

            fields = {}
            for pid, obj in a.items():
                if obj.type.name == 'MonoBehaviour':
                    saved = old_fields[(obj.assets_file.name.lower(), pid)]
                    assert saved['payload_sha256'] == sha(obj.get_raw_data())
                    fields[pid] = saved['fields']
                    learn(saved['fields'], docs[local_ids[int(pid)]]['MonoBehaviour'], obj)
                else:
                    fields[pid] = obj.read_typetree(check_read=True)
            changes, object_proofs, row_pending = [], {}, None
            text = raw.decode().replace('\r\n', '\n')
            for pid, obj in b.items():
                native = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                left, right = normalized(fields[pid], a[pid]), normalized(native, obj)
                if left != right:
                    assert obj.type.name == 'MonoBehaviour'
                    saved = old_fields[(a[pid].assets_file.name.lower(), pid)]
                    script = obj.read(check_read=False).m_Script.read()
                    assert saved['type'] == script.m_ClassName == 'ECViewDriver' and not script.m_Namespace
                    assert saved['assembly'].removesuffix('.dll') == script.m_AssemblyName.removesuffix('.dll')
                    local_id = local_ids[int(pid)]
                    body = docs[local_id]['MonoBehaviour']
                    assert set(body) - EDITOR == set(native), 'Changed root layout requires validation'

                    def project(value):
                        if isinstance(value, dict):
                            if value.keys() == {'m_FileID', 'm_PathID'}:
                                if not value['m_PathID']:
                                    return dict(fileID=0)
                                if not value['m_FileID'] and int(value['m_PathID']) in local_ids:
                                    return dict(fileID=local_ids[int(value['m_PathID'])])
                                return deepcopy(shared[identity(value, obj)])
                            return {k: project(v) for k, v in value.items()}
                        if isinstance(value, list):
                            return [project(v) for v in value]
                        return value

                    replacement = {k: deepcopy(v) for k, v in body.items() if k in EDITOR}
                    try:
                        for key, value in native.items():
                            replacement[key] = deepcopy(body[key]) if key == 'm_Script' else project(value)
                    except KeyError as error:
                        row_pending = dict(path=path, original_path=original_path,
                            reason='Bind the current external asset before replacing its driver reference', reference=str(error))
                        break
                    block = '--- !u!114 &' + str(local_id) + '\n' + yaml.dump({'MonoBehaviour': replacement}, Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)
                    pattern = r'(?ms)^--- !u!114 &' + str(local_id) + r'\n.*?(?=^--- !u!|\Z)'
                    text, count = re.subn(pattern, lambda _: block, text)
                    assert count == 1
                    changes.append(dict(native_path_id=pid, local_id=local_id, type=saved['type'], fields=native))
                else:
                    same_native_fields(left, right)
                    same_native_fields(right, left)
                object_proofs[pid] = dict(type=obj.type.name, previous_sha256=sha(a[pid].get_raw_data()), sha256=sha(obj.get_raw_data()))
            if row_pending:
                pending.append(row_pending)
                continue
            assert changes
            payload = text.encode()
            assert serialization_format(raw) == serialization_format(payload)
            staged[path] = payload
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                original_path=original_path, source=apk.provenance(current), objects=object_proofs, components=changes,
                historical=dict(receipt=BINDING, pointer='/bindings/' + str(index), record=record),
                format='Same native hierarchy and complete non-driver fields after resolving actual CAB/PID identities; replace complete ECViewDriver data within the existing serialized layout, retaining GUIDs, scripts and local IDs'))
    finish(inputs, outputs, staged, pending, source, schemas, snapshot, field_snapshot, read)


def finish(inputs, outputs, staged, pending, source, schemas, snapshot, field_snapshot, read):
    for path in ('scripts/refresh_current_map14_reindexed_views.py', 'scripts/bind_current_map14_environment_prefabs.py',
            'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/prepare_current_partner_native.py', 'scripts/refresh_current_battle_bgm_assets.py',
            'scripts/refresh_current_weapon_meshes.py', 'scripts/replace_current_native_images.py'):
        read(path)
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
        read(path.relative_to(ROOT).as_posix())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert outputs
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in outputs:
        (ROOT / row['path']).write_bytes(staged[row['path']])
        inputs.pop(row['path'])
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_input_snapshot=snapshot, historical_component_snapshot=field_snapshot, outputs=outputs, pending=pending, schemas=schemas.records,
        validation_required=False, operation='Replace existing ECViewDriver fields only. Decode complete current managed fields against authenticated historical records and compare every other complete managed/builtin object after resolving native reference indices to actual CAB/PID identities. Preserve existing hierarchy, GUIDs, component/script identities, local IDs and serialization layout. Same format: direct replacement, no runtime validation. Other asset contents and runtime integration remain separate scopes.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Installed current reindexed Map14 view-driver fields:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work.resolve())
