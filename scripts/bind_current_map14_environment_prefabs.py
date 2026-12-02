"""Bind existing environment prefabs using full native graphs and typed reference identities."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes.PPtr import PPtr

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource


SOURCE = 'assets/reference/official-map/map14-native-environment-scene-source-manifest.json'
BINDING = 'assets/reference/official-map/map14-native-environment-scene-binding-source-manifest.json'
INPUT = 'assets/reference/official-map/map14-native-input-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map14-environment-prefabs-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def hierarchy(root):
    result, pending = {}, [root]
    while pending:
        obj = pending.pop()
        assert obj.assets_file is root.assets_file and str(obj.path_id) not in result
        result[str(obj.path_id)] = obj
        for pair in obj.read().m_Component:
            component = pair.component.deref()
            assert component.assets_file is root.assets_file and str(component.path_id) not in result
            result[str(component.path_id)] = component
            if component.type.name in ('Transform', 'RectTransform'):
                pending.extend(child.read().m_GameObject.deref() for child in component.read().m_Children)
    return result


def shape(value):
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [shape(v) for v in value]
    return 'scalar'


def pointers(value, path=''):
    if isinstance(value, dict):
        if value.keys() == {'m_FileID', 'm_PathID'}:
            if value['m_PathID']:
                yield path, value
        else:
            for key, child in value.items():
                yield from pointers(child, path + '/' + key)
    elif isinstance(value, (list, tuple)):
        for index, child in enumerate(value):
            yield from pointers(child, path + '/' + str(index))


def bind(work, *, selection_name=None, receipt=None, allow_reindex=False, map_id=14):
    assert map_id in (12, 13, 14)
    prefix = f'assets/reference/official-map/map{map_id}-'
    SOURCE = prefix + 'native-environment-scene-source-manifest.json'
    BINDING = prefix + 'native-environment-scene-binding-source-manifest.json'
    INPUT = prefix + 'native-input-source-manifest.json'
    selection_name = selection_name or f'map{map_id}-environment-typed-graph-comparison.json'
    receipt = receipt or f'assets/reference/official-map/current-map{map_id}-environment-prefabs-source-manifest.json'
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / receipt).exists()
    selection = json.loads((work / selection_name).read_bytes())['selected']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, snapshots = {}, [], [], []

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def historical(filename):
        snapshot, = json.loads((work / filename).read_bytes())
        raw = subprocess.check_output(['git', 'show', snapshot['revision'] + ':' + snapshot['path']], cwd=ROOT)
        assert sha(raw) == snapshot['sha256']
        snapshots.append(snapshot)
        return json.loads(raw)

    original = historical(f'map{map_id}-environment-historical-input-snapshot.json')
    environment = historical(f'map{map_id}-environment-source-snapshot.json')
    components = historical(f'map{map_id}-environment-components-snapshot.json')
    binding = json.loads(read(BINDING))
    assert binding['source_sha256'] == snapshots[1]['sha256']
    assert environment['original_input_manifest'] == dict(path=INPUT, sha256=snapshots[0]['sha256'])
    assert original['outputs'][0] == dict(path=snapshots[2]['path'], sha256=snapshots[2]['sha256'])
    current_original, current_environment = json.loads(read(INPUT)), json.loads(read(SOURCE))
    for key in ('roots', 'inputs', 'builtins', 'serialized_files'):
        assert original[key] == current_original[key]
    for key in ('roots', 'original_input_manifest'):
        assert environment[key] == current_environment[key]
    historical_outputs = {r['path']: r for r in environment['outputs']}
    current_outputs = {r['path']: r for r in current_environment['outputs']}
    for row in selection:
        path = row['native_path']
        assert historical_outputs[path] == current_outputs[path], ('Prefab source record changed', path)
    old_inputs = {r['name']: r for r in original['inputs']}
    roots = {r['path'].lower(): r for r in environment['roots']}
    installed = {r['path']: (i, r) for i, r in enumerate(binding['imported'])}
    old_fields = {(r['cab'].lower(), str(r['path_id'])): r for r in components['components']}
    old_cabs = {r['serialized_file'].lower(): r['source'] for r in original['serialized_files']}
    groups = defaultdict(list)
    for row in selection:
        assert roots[row['path'].lower()]['native_path'] == row['native_path']
        groups[row['source']['bundle']].append(row)
    schemas = CurrentSchemas()
    cache = source.prepared_path / 'native-conversion'
    read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())
    managed = cache / 'changed-inputs/Managed'
    if not managed.is_dir():
        managed = cache / 'inputs/Managed'
    for path in sorted(managed.glob('*.dll')):
        read(path.relative_to(ROOT).as_posix())
    from refresh_current_weapon_meshes import same_native_fields

    with CurrentNativeApk(cache, source.version) as apk:
        relocated_materials, historical_dependencies = {}, {}

        def relocated_reference(before_owner, after_owner, field, before_pointer, after_pointer):
            assert allow_reindex and before_pointer['m_PathID'] == after_pointer['m_PathID']
            old_cab = before_owner.assets_file.externals[before_pointer['m_FileID'] - 1].path.rsplit('/', 1)[-1]
            current = PPtr(**after_pointer, assetsfile=after_owner.assets_file).deref()
            assert current.type.name == 'Material', ('Changed reference needs explicit resource migration', field)
            key = old_cab.lower(), str(current.path_id), current.assets_file.name.lower()
            if key in relocated_materials:
                return relocated_materials[key]
            dependency_name = old_cabs[old_cab.lower()]
            dependency = old_inputs[dependency_name]
            raw_path = '.tools/source-packages/cloud/DefaultPackage/' + dependency['raw_md5'] + '.bundle'
            if dependency_name not in historical_dependencies:
                raw = read(raw_path)
                assert sha(raw) == dependency['raw_sha256'] and hashlib.md5(raw).hexdigest() == dependency['raw_md5']
                env = UnityPy.load(Apk.decode(raw))
                historical_dependencies[dependency_name] = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects}
            previous = historical_dependencies[dependency_name][(old_cab.lower(), str(current.path_id))]
            assert previous.type.name == current.type.name and previous.peek_name() == current.peek_name()
            from compare_native_pointer_indices import compare
            try:
                normalized = compare(previous, current)
            except AssertionError:
                normalized = None
            if normalized is not None:
                proof = dict(historical_input=dict(path=raw_path, sha256=inputs[raw_path]),
                    historical_cab=old_cab, historical_object_sha256=sha(previous.get_raw_data()),
                    current_cab=current.assets_file.name, source=apk.provenance(current),
                    object_sha256=sha(current.get_raw_data()), type='Material', name=current.peek_name(),
                    pointer_index_normalization=normalized,
                    equivalence='Complete material raw bytes and every actual CAB/PID reference unchanged after typed index restoration')
                relocated_materials[key] = proof
                return proof
            matches = []
            for material_receipt in ('assets/reference/current-material-dependency-aliases-source-manifest.json',
                                     'assets/reference/current-material-property-maps-source-manifest.json'):
                material_document = json.loads(read(material_receipt))
                assert material_document['manifest'] == source.version
                matches.extend((material_receipt, i, entry, candidate)
                    for i, entry in enumerate(material_document['outputs']) for candidate in entry.get('sources', [])
                    if candidate['source'] == apk.provenance(current)
                    and candidate['cab'].lower() == current.assets_file.name.lower()
                    and candidate['object_sha256'] == sha(current.get_raw_data()))
            assert len(matches) == 1, ('Current material installation is ambiguous', old_cab,
                apk.provenance(current), current.peek_name(), matches)
            material_receipt, material_index, installed_material, candidate = matches[0]
            material_path = installed_material['path']
            material_raw, material_meta = read(material_path), read(material_path + '.meta')
            assert sha(material_raw) == installed_material['sha256']
            assert sha(material_meta) == installed_material['meta_sha256']
            material_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', material_meta)[1].decode()
            assert re.search(rb'(?m)^--- !u!21 &2100000\r?$', material_raw)
            proof = dict(historical_input=dict(path=raw_path, sha256=inputs[raw_path]),
                historical_cab=old_cab, historical_object_sha256=sha(previous.get_raw_data()),
                current_cab=current.assets_file.name, source=apk.provenance(current),
                object_sha256=sha(current.get_raw_data()), type='Material', name=current.peek_name(),
                installed_material=dict(path=material_path, sha256=sha(material_raw), meta_sha256=sha(material_meta),
                    pointer=dict(fileID=2100000, guid=material_guid, type=2), receipt=material_receipt,
                    record_pointer='/outputs/' + str(material_index)),
                content_changes=candidate['content_changes'],
                equivalence='Same material path ID and name; complete current material and dependency bindings already installed by the authenticated current material receipt. Material contents may change independently of the retained prefab hierarchy.')
            relocated_materials[key] = proof
            return proof

        for name, rows in groups.items():
            old = old_inputs[name]
            old_path = '.tools/source-packages/cloud/DefaultPackage/' + old['raw_md5'] + '.bundle'
            old_raw = read(old_path)
            assert sha(old_raw) == old['raw_sha256'] and hashlib.md5(old_raw).hexdigest() == old['raw_md5']
            old_env = UnityPy.load(Apk.decode(old_raw))
            files = {o.assets_file.name: o.assets_file for o in old_env.objects}
            # Read only AssetBundle main GameObjects. Environment.container
            # eagerly traverses unrelated preload dependencies; container paths
            # also repeat for Mesh subassets of the same prefab.
            before_roots = defaultdict(list)
            for file in files.values():
                for path, ptr in file.container.items():
                    if ptr.type.name == 'GameObject':
                        before_roots[path.lower()].append(ptr)
            after_roots = defaultdict(list)
            for path, ptr in apk.container(name):
                if ptr.type.name == 'GameObject':
                    after_roots[path.lower()].append(ptr)
            for row in rows:
                path = row['native_path']
                if path in dirty or path + '.meta' in dirty:
                    pending.append(dict(path=path, reason='Concurrent prefab or metadata edit'))
                    continue
                before_ptr, = before_roots[row['path'].lower()]
                after_ptr, = after_roots[row['path'].lower()]
                before, after = before_ptr.deref(), after_ptr.deref()
                assert before.type.name == after.type.name == 'GameObject'
                old_graph, new_graph = hierarchy(before), hierarchy(after)
                assert old_graph.keys() == new_graph.keys()
                old_external = [e.path for e in before.assets_file.externals]
                new_external = [e.path for e in after.assets_file.externals]
                objects, references, types, reindexed = {}, [], set(), {}
                for pid, obj in new_graph.items():
                    previous = old_graph[pid]
                    assert previous.type.name == obj.type.name
                    if previous.get_raw_data() != obj.get_raw_data():
                        assert allow_reindex
                        from compare_native_pointer_indices import compare
                        reindexed[pid] = compare(previous, obj, relocated_reference=relocated_reference)
                    objects[pid] = dict(type=obj.type.name, sha256=sha(obj.get_raw_data()))
                    if obj.type.name == 'MonoBehaviour':
                        fields = schemas.read(obj)
                        saved = old_fields[(previous.assets_file.name.lower(), pid)]
                        assert saved['payload_sha256'] == objects[pid]['sha256']
                        script = obj.read(check_read=False).m_Script.read()
                        kind = '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                        assert kind == saved['type']
                        assert script.m_AssemblyName.removesuffix('.dll') == saved['assembly'].removesuffix('.dll')
                        assert shape(fields) == shape(saved['fields']), ('Component field schema changed', kind)
                        same_native_fields(fields, saved['fields'])
                        types.add(kind)
                    else:
                        fields = obj.read_typetree(check_read=True)
                    old_references = dict(pointers(previous.read_typetree(check_read=True))) if pid in reindexed else None
                    for field, value in pointers(fields):
                        file_id, target_id = value['m_FileID'], str(value['m_PathID'])
                        if file_id:
                            old_file_id = old_references[field]['m_FileID'] if old_references is not None else file_id
                            relocation = None
                            if old_external[old_file_id - 1] != new_external[file_id - 1]:
                                relocation = relocated_reference(previous, obj, field,
                                    dict(m_FileID=old_file_id, m_PathID=value['m_PathID']), value)
                            references.append(dict(owner=pid, field=field, file_id=file_id, path_id=target_id,
                                                   historical_file_id=old_file_id, cab=new_external[file_id - 1], relocation=relocation))
                        elif target_id not in new_graph:
                            a = previous.assets_file.objects[int(target_id)]
                            b = obj.assets_file.objects[int(target_id)]
                            assert previous.assets_file.name.lower() == obj.assets_file.name.lower()
                            assert a.type.name == b.type.name and a.peek_name() == b.peek_name()
                            references.append(dict(owner=pid, field=field, file_id=0, path_id=target_id,
                                                   type=b.type.name, name=b.peek_name()))
                assert 'objects' not in row or objects == row['objects']
                index, record = installed[path]
                payload, metadata = read(path), read(path + '.meta')
                assert sha(payload.replace(b'\r\n', b'\n')) == record['sha256'], path
                assert sha(metadata.replace(b'\r\n', b'\n')) == record['meta_sha256'], path
                assert re.search(rb'(?m)^--- !u!1 &-?\d+\r?$', payload)
                for reference in references:
                    if (reference.get('relocation') or {}).get('installed_material'):
                        pointer = reference['relocation']['installed_material']['pointer']
                        assert re.search(rb'\{fileID: 2100000, guid: ' + pointer['guid'].encode()
                            + rb', type: 2\}', payload), ('Relocated material is not bound in the installed prefab', path)
                outputs.append(dict(path=path, previous_sha256=sha(payload), sha256=sha(payload), meta_sha256=sha(metadata),
                    source=apk.provenance(after), object_sha256=sha(after.get_raw_data()), original_path=row['path'],
                    historical=dict(receipt=BINDING, pointer='/imported/' + str(index), binding=record),
                    historical_native_input=dict(path=old_path, sha256=sha(old_raw)), objects=objects, mono_types=sorted(types),
                    historical_external_table=old_external, current_external_table=new_external, references=references,
                    reindexed_objects=reindexed,
                    format='Complete native hierarchy and typed fields unchanged except proven external table index reordering; moved material references require an authenticated installed current material binding. Prefab bytes, GUIDs and local IDs retained'))
                inputs.pop(path)
            print('Bound existing environment prefabs:', len(outputs), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('scripts/bind_current_map14_environment_prefabs.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/refresh_current_weapon_meshes.py'):
        if name == 'scripts/bind_current_map14_environment_prefabs.py':
            inputs[name] = sha((ROOT / name).read_bytes())
        else:
            read(name)
    if allow_reindex:
        read('scripts/compare_native_pointer_indices.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert outputs
    proof = dict(format=1, map_class_id=map_id, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_snapshots=snapshots, outputs=outputs, pending=pending, schemas=schemas.records,
        relocated_materials=list(relocated_materials.values()),
        operation=f'Bind only existing historical Map{map_id} environment prefabs. Compare every GameObject/component/descendant raw byte and the complete currently decoded MonoBehaviour fields against authenticated historical field records. When explicitly enabled, restore exact historical raw bytes by changing typed external reference indices only and independently parse the restored bytes to prove no other fields changed. Compare each actually used external CAB/PID and local asset identity; a moved Material requires its authenticated current installation and retained prefab GUID binding. Recover exact original Git snapshots without rewriting historical receipts. Preserve prefab bytes, metadata, local file IDs and GUIDs. Same serialization format: no runtime validation. Other external asset contents, changed graphs and runtime code remain separate migration scopes.')
    (ROOT / receipt).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print(f'Bound current Map{map_id} environment prefabs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection')
    parser.add_argument('--receipt')
    parser.add_argument('--map-id', type=int, default=14, choices=(12, 13, 14))
    parser.add_argument('--allow-reindex', action='store_true')
    args = parser.parse_args()
    bind(args.work, selection_name=args.selection, receipt=args.receipt, allow_reindex=args.allow_reindex, map_id=args.map_id)
