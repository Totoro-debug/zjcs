"""Refresh installed minimap marker/resource graphs and current state-config entries."""
import argparse
from copy import copy, deepcopy
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import urllib.request

from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_map14_environment_prefabs import hierarchy, pointers
from compare_native_pointer_indices import compare
from refresh_current_weapon_meshes import documents, same_format
from UnityPy.helpers import TypeTreeHelper
from UnityPy.helpers.TypeTreeNode import TypeTreeNode
from UnityPy.streams import EndianBinaryReader, EndianBinaryWriter


RECEIPT = 'assets/reference/official-map/current-minimap-marker-resource-graphs-source-manifest.json'
MARKERS = 'assets/reference/official-map/mainline-current-minimap-markers-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def managed_snapshot(before, after, schemas):
    owner = copy(after.assets_file)
    owner.externals = before.assets_file.externals
    reader = copy(after)
    reader.assets_file = owner
    reader.reader = EndianBinaryReader(before.get_raw_data(), endian=after.reader.endian)
    reader.byte_start, reader.byte_size = 0, len(before.get_raw_data())
    return schemas.read(reader)


def state_config_change(before, after, fields, tree, schemas):
    previous = managed_snapshot(before, after, schemas)
    a, b = previous['references']['RefIds'], fields['references']['RefIds']
    assert len(a) == len(b) == 1 and a[0]['rid'] == b[0]['rid'] and a[0]['type'] == b[0]['type']
    assert b[0]['type'] == dict(**{'class': 'StateGameObjectConfig', 'ns': '', 'asm': 'Framework'})
    old = a[0]['data']['mStateGameObjectData']['GoConfig']
    new = b[0]['data']['mStateGameObjectData']['GoConfig']
    assert len(old) == 1 and len(new) == 2 and new[0] == old[0]
    assert new[1]['GameObjects'] == old[0]['GameObjects'] and new[1]['State'] != old[0]['State']
    restored_fields = deepcopy(fields)
    restored_fields['references']['RefIds'][0]['data']['mStateGameObjectData']['GoConfig'] = old
    assert restored_fields == previous, 'Other managed entry fields changed'

    def resolver(reference, assetsfile):
        typ = reference['type']
        if not typ['class']:
            return None
        full = '.'.join(filter(None, (typ['ns'], typ['class'])))
        schemas.tree(typ['asm'] + '.dll', full)
        nodes, skip = [], False
        for node in schemas.cache[typ['asm'] + '.dll:' + full]:
            if node['level'] == 1:
                skip = node['name'] in ('m_GameObject', 'm_Enabled', 'm_Script', 'm_Name')
            if not skip:
                nodes.append(node)
        return TypeTreeNode.from_list([TypeTreeNode(n['level'], n['type'], n['name'], 0, 0, m_MetaFlag=n['flags']) for n in nodes])

    original_resolver = TypeTreeHelper.get_ref_type_node
    try:
        TypeTreeHelper.get_ref_type_node = resolver
        writer = EndianBinaryWriter(endian=after.reader.endian)
        TypeTreeHelper.write_typetree(fields, tree, writer, after.assets_file)
        assert writer.bytes == after.get_raw_data(), 'Current managed registry roundtrip differs'
        writer = EndianBinaryWriter(endian=after.reader.endian)
        TypeTreeHelper.write_typetree(restored_fields, tree, writer, after.assets_file)
        assert writer.bytes == before.get_raw_data(), 'Managed changes exceed the current GoConfig entry'
    finally:
        TypeTreeHelper.get_ref_type_node = original_resolver
    return dict(rid=b[0]['rid'], previous=old, current=new,
        historical_sha256=sha(before.get_raw_data()), current_sha256=sha(after.get_raw_data()),
        format='Same registry version, referenced class and entry fields; official GoConfig array content expanded')


def managed_indices(before, after, fields, tree, schemas, has_registry):
    old_external = [r.path for r in before.assets_file.externals]
    new_external = [r.path for r in after.assets_file.externals]
    replacements, changes = {}, []
    expected = deepcopy(fields)
    for field, pointer in pointers(expected):
        current_id = pointer['m_FileID']
        if not current_id:
            continue
        cab = new_external[current_id - 1]
        matches = [i + 1 for i, name in enumerate(old_external) if name == cab]
        assert len(matches) == 1, ('Used managed reference identity moved', field, cab)
        old_id = matches[0]
        if old_id != current_id:
            key = struct.pack('<iq', current_id, pointer['m_PathID'])
            value = struct.pack('<iq', old_id, pointer['m_PathID'])
            assert key not in replacements or replacements[key] == value
            replacements[key] = value
            changes.append(dict(field=field, historical_file_id=old_id, current_file_id=current_id, cab=cab, path_id=str(pointer['m_PathID'])))
            pointer['m_FileID'] = old_id
    raw = after.get_raw_data()
    restored = re.sub(b'|'.join(re.escape(k) for k in replacements), lambda m: replacements[m[0]], raw) if replacements else raw
    assert restored == before.get_raw_data(), 'Managed native fields changed beyond typed external indices'
    if not changes:
        # CurrentSchemas already consumed the complete managed registry. Exact
        # native bytes and unchanged identities of every decoded PPtr suffice
        # without decoding that registry a second time outside its resolver.
        assert restored == raw
        return dict(historical_sha256=sha(restored), current_sha256=sha(raw), changes=[])
    if has_registry:
        # Decode the restored bytes through the existing complete managed-type
        # resolver. Copies isolate the historical external table and byte stream
        # from the live current objects and their verified source data.
        owner = copy(after.assets_file)
        owner.externals = before.assets_file.externals
        reader = copy(after)
        reader.assets_file = owner
        reader.reader = EndianBinaryReader(restored, endian=after.reader.endian)
        reader.byte_start, reader.byte_size = 0, len(restored)
        decoded = schemas.read(reader)
    else:
        decoded = TypeTreeHelper.read_typetree(tree, EndianBinaryReader(restored, endian=after.reader.endian),
            as_dict=True, assetsfile=after.assets_file, byte_size=len(restored), check_read=True)
    assert decoded == expected, 'Managed reference restoration changed other fields'
    return dict(historical_sha256=sha(restored), current_sha256=sha(raw), changes=changes)


def field_layout(native, installed, path=()):
    if isinstance(native, dict):
        if native.keys() == {'m_FileID', 'm_PathID'}:
            assert isinstance(installed, dict) and 'fileID' in installed, ('PPtr field layout changed', path)
            return
        assert isinstance(installed, dict), ('Field container changed', path)
        for key, value in native.items():
            assert key in installed, ('Serialized field missing', path + (key,))
            field_layout(value, installed[key], path + (key,))
    elif isinstance(native, (list, tuple)) and native:
        assert isinstance(installed, list) and installed, ('Array field layout changed', path)
        field_layout(native[0], installed[0], path + (0,))


def installed_layout(root, fields, payload):
    docs = documents(payload)
    root_id, = [i for i, d in docs.items() if d['__class__'] == 1 and d['GameObject']['m_Name'] == root.peek_name()]
    pending = [(root, root_id)]
    checked, mapping = 0, {}
    while pending:
        native, local_id = pending.pop()
        mapping[str(native.path_id)] = local_id
        local = docs[local_id]['GameObject']
        assert local['m_Name'] == native.peek_name()
        a, b = native.read().m_Component, local['m_Component']
        assert len(a) == len(b), 'Installed native component sequence changed'
        for original, pointer in zip(a, b):
            obj = original.component.deref()
            document = docs[pointer['component']['fileID']]
            mapping[str(obj.path_id)] = pointer['component']['fileID']
            assert document['__class__'] == int(obj.type), 'Installed component class changed'
            if obj.type.name == 'MonoBehaviour':
                field_layout(fields[str(obj.path_id)], document['MonoBehaviour'])
                checked += 1
            if obj.type.name in ('Transform', 'RectTransform'):
                children = document[obj.type.name]['m_Children']
                assert len(children) == len(obj.read().m_Children)
                for x, y in zip(obj.read().m_Children, children):
                    child = docs[y['fileID']]
                    go_id = child.get('RectTransform', child.get('Transform'))['m_GameObject']['fileID']
                    pending.append((x.read().m_GameObject.deref(), go_id))
    return checked, mapping


def apply_state_config(payload, changes, mapping):
    text = payload.decode('utf8').replace('\r\n', '\n')
    for pid, change in changes.items():
        component_id = mapping[pid]
        pattern = r'(?ms)^--- !u!114 &' + str(component_id) + r'\n.*?(?=^--- !u!|\Z)'
        block, = re.findall(pattern, text)
        docs = documents(block.encode())
        refs = docs[component_id]['MonoBehaviour']['references']['RefIds']
        assert len(refs) == 1 and int(refs[0]['rid']) == change['rid']
        config = refs[0]['data']['mStateGameObjectData']['GoConfig']
        assert len(config) == 1 and len(config[0]['GameObjects']) == 1
        old_state = change['previous'][0]['State']['mValue']
        new_state = change['current'][1]['State']['mValue']
        target = change['current'][1]['GameObjects'][0]
        assert target['m_FileID'] == 0 and config[0]['GameObjects'][0]['fileID'] == mapping[str(target['m_PathID'])]
        assert int(config[0]['State']['mValue']) == old_state
        entry_pattern = r'(?m)^          - State: \{mValue: ' + str(old_state) + r'\}\n            GameObjects:\n            - \{fileID: ' + str(mapping[str(target['m_PathID'])]) + r'\}\n'
        entry, = re.findall(entry_pattern, block)
        expanded = entry + entry.replace('mValue: ' + str(old_state), 'mValue: ' + str(new_state), 1)
        converted = block.replace(entry, expanded, 1)
        same_format(documents(block.encode()), documents(converted.encode()))
        text, count = re.subn(pattern, lambda m: converted, text)
        assert count == 1
    return text.replace('\n', '\r\n' if b'\r\n' in payload else '\n').encode()


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, restored_inputs, writes = {}, [], [], {}, {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source_config = json.loads(read('official-source.json'))
    assert source_config['active'] == source.version
    groups = []
    document = json.loads(read(MARKERS))
    prefix = 'unity/Assets/Official/World/Shared/NativeMiniMapMarkersCurrent/Markers/'
    groups.append((MARKERS, document, [(prefix + row['name'] + '.prefab', row['source']) for row in document['root_source']]))
    for map_id in (10, 11, 12, 13, 14, 16):
        receipt = f'assets/reference/official-map/map{map_id}-current-minimap-resources-source-manifest.json'
        document = json.loads(read(receipt))
        paths = [p for p in document['outputs'] if p.endswith('.prefab') and '/Boards/' in p]
        roots = [(path, next(row['source'] for row in document['board_sources'] if path.endswith('/' + row['source']['name'] + '.prefab'))) for path in paths]
        groups.append((receipt, document, roots))
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith('.dll') or path.endswith('/code-manifest.json') or path.endswith('/global-metadata.dat'):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    old_objects, current_objects = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def historical(original):
            digest = original['bundle_hash']
            if digest in old_objects:
                return old_objects[digest]
            profile = source_config['profiles'][original['manifest']]
            target = ROOT / profile['cloud_cache'] / 'DefaultPackage' / (digest + '.bundle')
            assert target.resolve().is_relative_to((ROOT / '.tools/source-packages').resolve())
            paths = [target, ROOT / '.tools/source-packages/cloud/DefaultPackage' / (digest + '.bundle')]
            path = next((p for p in paths if p.is_file()), target)
            if not path.exists():
                assert original['origin'] == 'official_cdn'
                with urllib.request.urlopen(original['url'], timeout=30) as response:
                    raw = response.read()
                assert sha(raw) == original['bundle_sha256'] and hashlib.md5(raw).hexdigest() == digest
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            raw = read(path.relative_to(ROOT).as_posix())
            assert sha(raw) == original.get('bundle_sha256', original.get('raw_sha256'))
            assert hashlib.md5(raw).hexdigest() == digest
            env = UnityPy.load(Apk.decode(raw))
            objects = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects}
            old_objects[digest] = objects
            restored_inputs[digest] = dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(raw), source=original)
            return objects

        for receipt, document, roots in groups:
            for path, record in roots:
                try:
                    assert path not in dirty and path + '.meta' not in dirty, 'Concurrent prefab edit'
                    original = record['originalSource']
                    name = original['bundle']
                    old = historical(original)
                    before = old[tuple(record['originalRoot'].split(':'))]
                    if name not in current_objects:
                        current_objects[name] = {str(o.path_id): o for o in apk.objects(name)}
                    after = current_objects[name][original['path_id']]
                    assert before.type.name == after.type.name == 'GameObject'
                    assert before.peek_name() == after.peek_name() == record['name']
                    assert before.assets_file.name.lower() == after.assets_file.name.lower()
                    a, b = hierarchy(before), hierarchy(after)
                    assert a.keys() == b.keys(), 'Native hierarchy object selection changed'
                    native_objects, normalizations, decoded_fields, state_updates = {}, {}, {}, {}
                    for pid, obj in b.items():
                        previous = a[pid]
                        assert previous.type == obj.type and previous.assets_file.unity_version == obj.assets_file.unity_version
                        if obj.type.name == 'MonoBehaviour':
                            fields = schemas.read(obj)
                            script = obj.read(check_read=False).m_Script.read()
                            full = '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                            tree = schemas.tree(script.m_AssemblyName, full)
                            has_registry = any(n['type'] == 'ReferencedObject' for n in schemas.records[script.m_AssemblyName + ':' + full])
                            try:
                                proof = managed_indices(previous, obj, fields, tree, schemas, has_registry)
                            except AssertionError:
                                assert full == 'MiniMapActiveSwitcherSupport' and has_registry
                                state_updates[pid] = state_config_change(previous, obj, fields, tree, schemas)
                                proof = dict(changes=[])
                        else:
                            fields = obj.read_typetree(check_read=True)
                            proof = compare(previous, obj)
                        native_objects[pid] = dict(type=obj.type.name, historical_sha256=sha(previous.get_raw_data()), sha256=sha(obj.get_raw_data()))
                        decoded_fields[pid] = fields
                        if proof['changes']:
                            normalizations[pid] = proof
                        for _, pointer in pointers(fields):
                            if not pointer['m_FileID'] and str(pointer['m_PathID']) not in b:
                                old_target = previous.assets_file.objects[pointer['m_PathID']]
                                new_target = obj.assets_file.objects[pointer['m_PathID']]
                                assert old_target.type == new_target.type and old_target.peek_name() == new_target.peek_name()
                    payload, meta = read(path), read(path + '.meta')
                    assert sha(payload) == document['outputs'][path]
                    assert sha(meta) == document['outputs'][path + '.meta']
                    layout_count, mapping = installed_layout(after, decoded_fields, payload)
                    converted = apply_state_config(payload, state_updates, mapping) if state_updates else payload
                    if converted != payload:
                        writes[path] = converted
                    outputs.append(dict(path=path, sha256=sha(converted), previous_sha256=sha(payload), meta_sha256=sha(meta),
                        source=apk.provenance(after), object_sha256=sha(after.get_raw_data()), historical=dict(receipt=receipt, root=record),
                        objects=native_objects, typed_reference_index_changes=normalizations,
                        installed_managed_field_layouts_checked=layout_count,
                        state_config_updates=state_updates,
                        historical_external_table=[r.path for r in before.assets_file.externals],
                        current_external_table=[r.path for r in after.assets_file.externals],
                        format='Existing prefab serialization, managed registry version/class and field layouts retained; content changes limited to authenticated current state-config entries and typed external indices'))
                    inputs.pop(path)
                except (AssertionError, KeyError, ValueError, OSError) as error:
                    pending.append(dict(path=path, reason=str(error)))
            print('Compared minimap prefab group:', receipt, 'bound:', len(outputs), 'pending:', len(pending), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('bind_current_minimap_prefab_graphs.py', 'compare_native_pointer_indices.py', 'bind_current_map14_environment_prefabs.py',
                 'current_component_schemas.py', 'official_unity_schema.py', 'current_native_apk.py', 'official_apk.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for path, raw in writes.items():
        (ROOT / path).write_bytes(raw)
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, historical_bundle_inputs=list(restored_inputs.values()), schemas=schemas.records,
        operation='Refresh only historically installed minimap markers and resource boards. Compare every hierarchy object, builtin/managed field, used PPtr identity and installed field layout. Unchanged objects restore exact historical bytes through typed external indices only. State-config additions require complete current and historical managed-registry writer roundtrips, unchanged registry/class/entry fields and existing mapped GameObjects. Verify installed snapshots and preserve format, GUIDs and local IDs without runtime validation. No unused resource is converted. Dependency payloads, selection tables, managers and runtime code retain independent provenance.')
    (work / 'minimap-graph-selection.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    if outputs:
        (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
