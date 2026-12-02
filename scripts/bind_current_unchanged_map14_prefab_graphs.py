"""Retain installed prefabs only after comparing every native hierarchy object."""
from __future__ import annotations

import json
import argparse
from pathlib import Path
import re
import subprocess

from bind_current_unchanged_map14_prefabs import SOURCE, BINDING, sha
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource


BUNDLES = 'assets/reference/official-map/current-map14-unchanged-entity-prefabs-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map14-unchanged-prefab-graphs-source-manifest.json'


def graph(root):
    objects, pending = {}, [root]
    while pending:
        obj = pending.pop()
        key = str(obj.path_id)
        assert key not in objects, ('Repeated hierarchy object', key)
        assert obj.assets_file is root.assets_file, 'Hierarchy crosses serialized source files'
        objects[key] = dict(type=obj.type.name, sha256=sha(obj.get_raw_data()))
        for pair in obj.read().m_Component:
            component = pair.component.deref()
            key = str(component.path_id)
            assert key not in objects and component.assets_file is root.assets_file
            objects[key] = dict(type=component.type.name, sha256=sha(component.get_raw_data()))
            if component.type.name in ('Transform', 'RectTransform'):
                pending.extend(child.read().m_GameObject.deref() for child in component.read().m_Children)
    return objects


def bind(*, work=None, used_references=False, recovered_references=False, reindexed_fields=False):
    assert not recovered_references or used_references
    assert not reindexed_fields or (used_references and not recovered_references)
    receipt = 'assets/reference/official-map/current-map14-used-reference-prefab-graphs-source-manifest.json' if used_references else RECEIPT
    if recovered_references:
        receipt = 'assets/reference/official-map/current-map14-recovered-reference-prefab-graphs-source-manifest.json'
    if reindexed_fields:
        receipt = 'assets/reference/official-map/current-map14-reindexed-entity-prefab-graphs-source-manifest.json'
    source = OfficialSource()
    assert not (ROOT / receipt).exists()
    inputs = {}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    binding, prior = json.loads(read(BINDING)), json.loads(read(BUNDLES))
    assert prior['manifest'] == source.version and prior['apk_sha256'] == source.apk_sha256
    snapshot = prior['historical_input_snapshot']
    historical = subprocess.check_output(['git', 'show', snapshot['revision'] + ':' + SOURCE], cwd=ROOT)
    assert sha(historical) == snapshot['sha256']
    previous = json.loads(historical)
    assert any(r['path'] == SOURCE and r['sha256'] == sha(historical) for r in binding['inputs'])
    old_bundles = {r['name']: (index, r) for index, r in enumerate(previous['inputs'])}
    installed = {r['originalPath']: (index, r) for index, r in enumerate(binding['bindings'])}
    covered = {r['original_path'] for r in prior['outputs']}
    wanted, fields, component_snapshot, schemas = None, {}, None, None
    if used_references:
        assert work is not None and work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
        selection = 'map14-recovered-used-reference-comparison.json' if recovered_references else 'map14-unused-reference-table-comparison.json'
        selected = json.loads((work / ('map14-reindexed-fields-selection.json' if reindexed_fields else selection)).read_bytes())
        wanted = {r['original_path'] for r in (selected if reindexed_fields else selected['selected'])}
        component_snapshot = json.loads((work / 'map14-entity-components-snapshot.json').read_bytes())
        raw = subprocess.check_output(['git', 'show', component_snapshot['revision'] + ':' + component_snapshot['path']], cwd=ROOT)
        assert sha(raw) == component_snapshot['sha256'] == previous['outputs'][0]['sha256']
        fields = {(r['cab'].lower(), str(r['path_id'])): r for r in json.loads(raw)['components']}
        from current_component_schemas import CurrentSchemas
        schemas = CurrentSchemas()
    loaded, bundles, outputs, pending = {}, {}, [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
        for index, row in enumerate(previous['selection']['prefabs']):
            if row['path'] in covered:
                continue
            if wanted is not None and row['path'] not in wanted:
                continue
            name = row['source']['bundle']
            old_index, old_bundle = old_bundles[name]
            path = '.tools/source-packages/cloud/DefaultPackage/' + old_bundle['raw_md5'] + '.bundle'
            if not (ROOT / path).exists():
                pending.append(dict(original_path=row['path'], reason='Historical raw bundle requires recovery'))
                continue
            if name not in loaded:
                raw = read(path)
                assert sha(raw) == old_bundle['raw_sha256']
                env = UnityPy.load(Apk.decode(raw))
                loaded[name] = {str(o.path_id): o for o in env.objects}
                bundles[name] = dict(bundle=name, historical_input=path, historical_sha256=sha(raw),
                    historical_receipt=dict(snapshot=snapshot, pointer='/inputs/' + str(old_index)))
            original = loaded[name][row['source']['path_id']]
            assert sha(original.get_raw_data()) == row['object_sha256']
            current = apk.asset(name, row.get('container_path', row['path']))
            before, after = graph(original), graph(current)
            old_external = [r.path for r in original.assets_file.externals]
            new_external = [r.path for r in current.assets_file.externals]
            same_structure = before.keys() == after.keys() and all(before[pid]['type'] == after[pid]['type'] for pid in before)
            if (not same_structure if reindexed_fields else before != after) or (old_external != new_external and not used_references):
                changed = [pid for pid in set(before) | set(after) if before.get(pid) != after.get(pid)]
                pending.append(dict(original_path=row['path'], different_objects=len(changed),
                    external_table_changed=old_external != new_external,
                    reason='Native prefab content differs; migrate current fields separately'))
                continue
            references = []
            if used_references:
                from bind_current_map14_environment_prefabs import hierarchy, pointers
                from refresh_current_weapon_meshes import same_native_fields
                a, b = hierarchy(original), hierarchy(current)
                for pid, obj in b.items():
                    def normalize(value, owner):
                        if isinstance(value, dict):
                            if value.keys() == {'m_FileID', 'm_PathID'}:
                                if not value['m_PathID']:
                                    return {'pointer': None}
                                cab = owner.assets_file.externals[value['m_FileID'] - 1].path.rsplit('/', 1)[-1] if value['m_FileID'] else owner.assets_file.name
                                return {'pointer': [cab.lower(), str(value['m_PathID'])]}
                            return {k: normalize(v, owner) for k, v in value.items()}
                        if isinstance(value, list):
                            return [normalize(v, owner) for v in value]
                        return value

                    if obj.type.name == 'MonoBehaviour':
                        saved = fields[(a[pid].assets_file.name.lower(), pid)]
                        assert saved['payload_sha256'] == sha(a[pid].get_raw_data())
                        decoded = schemas.read(obj)
                        previous_fields = saved['fields']
                    else:
                        decoded = obj.read_typetree(check_read=True)
                        previous_fields = a[pid].read_typetree(check_read=True)
                    left = normalize(previous_fields, a[pid]) if reindexed_fields else previous_fields
                    right = normalize(decoded, obj) if reindexed_fields else decoded
                    same_native_fields(left, right)
                    same_native_fields(right, left)
                    previous_pointers = dict(pointers(previous_fields))
                    for field, value in pointers(decoded):
                        file_id, path_id = value['m_FileID'], str(value['m_PathID'])
                        old_value = previous_pointers[field]
                        old_file_id = old_value['m_FileID']
                        assert normalize(old_value, a[pid]) == normalize(value, obj), (row['path'], field)
                        if file_id:
                            assert old_file_id and old_external[old_file_id - 1] == new_external[file_id - 1], ('Used external identity changes', field)
                            references.append(dict(owner=pid, field=field, previous_file_id=old_file_id, file_id=file_id, path_id=path_id, cab=new_external[file_id - 1]))
                        elif path_id not in b:
                            old, new = a[pid].assets_file.objects[int(path_id)], obj.assets_file.objects[int(path_id)]
                            assert a[pid].assets_file.name.lower() == obj.assets_file.name.lower()
                            assert old.type.name == new.type.name and old.peek_name() == new.peek_name()
                            references.append(dict(owner=pid, field=field, file_id=0, path_id=path_id, type=new.type.name, name=new.peek_name()))
            binding_index, record = installed[row['path']]
            target = record['prefab']['path']
            if target in dirty or target + '.meta' in dirty:
                pending.append(dict(path=target, original_path=row['path'], reason='Concurrent edit'))
                continue
            payload, meta = read(target), read(target + '.meta')
            assert sha(payload.replace(b'\r\n', b'\n')) == record['prefab']['sha256'], target
            assert sha(meta.replace(b'\r\n', b'\n')) == record['meta']['sha256'], target
            file_id = int(record['fileID'])
            assert re.search(rb'(?m)^--- !u!1 &' + str(file_id).encode() + rb'\r?$', payload)
            outputs.append(dict(path=target, previous_sha256=sha(payload), sha256=sha(payload), meta_sha256=sha(meta),
                source=apk.provenance(current), object_sha256=sha(current.get_raw_data()), file_id=file_id,
                original_path=row['path'], original_selection_pointer='/selection/prefabs/' + str(index),
                bundle_proof=name, objects=after, previous_objects=before, external_table=new_external, historical_external_table=old_external,
                used_reference_comparison=used_references, references=references,
                reindexed_fields=reindexed_fields,
                historical=dict(receipt=BINDING, pointer='/bindings/' + str(binding_index), binding=record),
                format='Same complete typed hierarchy fields after resolving native reference-table indices to actual CAB/PID identities; prefab bytes, GUIDs and local IDs retained' if reindexed_fields else 'Same complete native hierarchy/raw fields and actual used reference identities; unused external-table differences allowed only with explicit typed reference comparison; prefab bytes, GUIDs and local IDs retained'))
            inputs.pop(target)
    own_script = 'scripts/bind_current_unchanged_map14_prefab_graphs.py'
    inputs[own_script] = sha((ROOT / own_script).read_bytes())
    read('scripts/bind_current_unchanged_map14_prefabs.py')
    if used_references:
        for name in ('scripts/current_component_schemas.py', 'scripts/official_unity_schema.py',
                     'scripts/bind_current_map14_environment_prefabs.py', 'scripts/refresh_current_weapon_meshes.py',
                     'scripts/current_native_apk.py', 'scripts/official_apk.py'):
            read(name)
        for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
            read((source.prepared_path / name).relative_to(ROOT).as_posix())
        managed = source.prepared_path / 'native-conversion/changed-inputs/Managed'
        if not managed.is_dir():
            managed = source.prepared_path / 'native-conversion/inputs/Managed'
        for path in managed.glob('*.dll'):
            read(path.relative_to(ROOT).as_posix())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    assert outputs
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_input_snapshot=snapshot, bundles=list(bundles.values()), outputs=outputs, pending=pending,
        historical_component_snapshot=component_snapshot, schemas=schemas.records if schemas else {},
        operation='Compare every native GameObject/component/descendant. Normally require identical raw bytes and the complete ordered external table; used-reference mode decodes complete current MonoBehaviour fields against the exact historical snapshot and compares actual CAB/PID identities. Explicit reindexed-fields mode additionally compares complete old/current builtin and managed fields in both directions after resolving pointer-table indices; all other fields and native object IDs/types must match. Retain installed historical prefab bytes, GUIDs and local IDs. Same format: no runtime validation. External asset contents, changed references/graphs and runtime code remain separate scopes.')
    (ROOT / receipt).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Retained complete current Map14 prefab graphs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--used-references', action='store_true')
    parser.add_argument('--recovered-references', action='store_true')
    parser.add_argument('--reindexed-fields', action='store_true')
    args = parser.parse_args()
    bind(work=args.work, used_references=args.used_references or args.recovered_references or args.reindexed_fields,
         recovered_references=args.recovered_references, reindexed_fields=args.reindexed_fields)
