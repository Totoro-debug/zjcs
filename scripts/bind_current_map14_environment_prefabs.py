"""Bind existing environment prefabs using full native graphs and typed reference identities."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess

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


def bind(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selection = json.loads((work / 'map14-environment-typed-graph-comparison.json').read_bytes())['selected']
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

    original = historical('map14-environment-historical-input-snapshot.json')
    environment = historical('map14-environment-source-snapshot.json')
    components = historical('map14-environment-components-snapshot.json')
    binding = json.loads(read(BINDING))
    assert binding['source_sha256'] == snapshots[1]['sha256']
    assert environment['original_input_manifest'] == dict(path=INPUT, sha256=snapshots[0]['sha256'])
    assert original['outputs'][0] == dict(path=snapshots[2]['path'], sha256=snapshots[2]['sha256'])
    current_original, current_environment = json.loads(read(INPUT)), json.loads(read(SOURCE))
    for key in ('roots', 'inputs', 'builtins', 'serialized_files'):
        assert original[key] == current_original[key]
    for key in ('roots', 'outputs', 'original_input_manifest'):
        assert environment[key] == current_environment[key]
    old_inputs = {r['name']: r for r in original['inputs']}
    roots = {r['path'].lower(): r for r in environment['roots']}
    installed = {r['path']: (i, r) for i, r in enumerate(binding['imported'])}
    old_fields = {(r['cab'].lower(), str(r['path_id'])): r for r in components['components']}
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
                objects, references, types = {}, [], set()
                for pid, obj in new_graph.items():
                    previous = old_graph[pid]
                    assert previous.type.name == obj.type.name and previous.get_raw_data() == obj.get_raw_data()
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
                    for field, value in pointers(fields):
                        file_id, target_id = value['m_FileID'], str(value['m_PathID'])
                        if file_id:
                            assert old_external[file_id - 1] == new_external[file_id - 1]
                            references.append(dict(owner=pid, field=field, file_id=file_id, path_id=target_id,
                                                   cab=new_external[file_id - 1]))
                        elif target_id not in new_graph:
                            a = previous.assets_file.objects[int(target_id)]
                            b = obj.assets_file.objects[int(target_id)]
                            assert previous.assets_file.name.lower() == obj.assets_file.name.lower()
                            assert a.type.name == b.type.name and a.peek_name() == b.peek_name()
                            references.append(dict(owner=pid, field=field, file_id=0, path_id=target_id,
                                                   type=b.type.name, name=b.peek_name()))
                assert objects == row['objects']
                index, record = installed[path]
                payload, metadata = read(path), read(path + '.meta')
                assert sha(payload.replace(b'\r\n', b'\n')) == record['sha256'], path
                assert sha(metadata.replace(b'\r\n', b'\n')) == record['meta_sha256'], path
                assert re.search(rb'(?m)^--- !u!1 &-?\d+\r?$', payload)
                outputs.append(dict(path=path, previous_sha256=sha(payload), sha256=sha(payload), meta_sha256=sha(metadata),
                    source=apk.provenance(after), object_sha256=sha(after.get_raw_data()), original_path=row['path'],
                    historical=dict(receipt=BINDING, pointer='/imported/' + str(index), binding=record),
                    historical_native_input=dict(path=old_path, sha256=sha(old_raw)), objects=objects, mono_types=sorted(types),
                    historical_external_table=old_external, current_external_table=new_external, references=references,
                    format='Complete unchanged native hierarchy bytes and typed component fields; all actually referenced CAB/PID identities unchanged; installed prefab and metadata retained'))
                inputs.pop(path)
            print('Bound existing environment prefabs:', len(outputs), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('scripts/bind_current_map14_environment_prefabs.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/refresh_current_weapon_meshes.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert outputs
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_snapshots=snapshots, outputs=outputs, pending=pending, schemas=schemas.records,
        operation='Bind only existing historical Map14 environment prefabs. Compare every GameObject/component/descendant raw byte and the complete currently decoded MonoBehaviour fields against authenticated historical field records. Compare each actually used external CAB/PID and local asset identity; unused external-table additions do not change these references. Recover exact original Git snapshots without rewriting historical receipts. Preserve prefab bytes, metadata, local file IDs and GUIDs. Same content and format: no runtime validation. Changed graphs/references, external asset contents and runtime code remain separate migration scopes.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound current Map14 environment prefabs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
