"""Bind existing region-label prefabs to complete unchanged native hierarchies."""
import argparse
import gc
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from official_apk import ROOT, Apk, UnityPy
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from bind_current_unchanged_map14_prefab_graphs import graph
from prepare_unity_bundle_inputs import serialized_files
from current_component_schemas import CurrentSchemas


BASE = 'assets/reference/official-map/current-identical-region-label-prefabs-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pointers(value):
    if isinstance(value, dict):
        if value.keys() == {'m_FileID', 'm_PathID'}:
            yield value
        else:
            for child in value.values():
                yield from pointers(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from pointers(child)


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, bundles, snapshots = {}, [], [], {}, {}
    schemas = None

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    base = json.loads(read(BASE))
    assert base['manifest'] == source.version and base['apk_sha256'] == source.apk_sha256

    def historical(path, expected):
        raw = read(path)
        if sha(raw) != expected:
            snapshot = base['historical_input_snapshots'][path]
            assert snapshot['sha256'] == expected
            raw = subprocess.check_output(['git', 'show', snapshot['revision'] + ':' + path], cwd=ROOT)
            snapshots[path] = snapshot
        assert sha(raw) == expected, path
        return json.loads(raw)

    covered = {r['path'] for r in base['outputs']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        locations = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}
        for map_id in (12, 13, 14):
            prefix = f'assets/reference/official-map/map{map_id}-native-region-labels'
            binding_path, source_path = prefix + '-binding-source-manifest.json', prefix + '-source-manifest.json'
            binding = json.loads(read(binding_path))
            old = historical(source_path, binding['source_sha256'])
            native = old['original_input_manifest']
            native_inputs = {r['name']: r for r in historical(native['path'], native['sha256'])['inputs']}
            installed = {r['path']: r for r in binding['imported']}
            loaded = {}
            for index, root in enumerate(old['roots']):
                path, original_path = root['native_path'], root['path']
                if path in covered:
                    continue
                if path in dirty or path + '.meta' in dirty:
                    pending.append(dict(path=path, reason='Concurrent prefab or importer edit'))
                    continue
                location = locations.get(original_path)
                if location:
                    name = location['bundle']
                else:
                    token = 'defaultpackage_' + original_path.replace('/', '_').lower()
                    names = [n for n in native_inputs if n.endswith('.bundle') and token.startswith(n.removesuffix('.bundle') + '_')]
                    assert names, original_path
                    name = max(names, key=len)
                previous = native_inputs[name]
                old_path = '.tools/source-packages/cloud/DefaultPackage/' + previous['raw_md5'] + '.bundle'
                if not (ROOT / old_path).is_file():
                    pending.append(dict(path=path, reason='Historical native bundle requires recovery', historical_input=old_path))
                    continue
                if name not in loaded:
                    raw = read(old_path)
                    assert sha(raw) == previous['raw_sha256'] and hashlib.md5(raw).hexdigest() == previous['raw_md5']
                    env = UnityPy.load(Apk.decode(raw))
                    loaded[name] = env
                    bundles[f'{map_id}:{name}'] = dict(historical_input=old_path, sha256=sha(raw),
                        historical_receipt=native['path'], historical_input_record=previous)
                # Environment.container eagerly resolves every preload entry,
                # including unrelated external dependencies. Read the native
                # container directly and follow only this existing prefab.
                original, = [pointer.deref() for bundle in loaded[name].files.values()
                    for file in serialized_files(bundle) for key, pointer in file.container.items()
                    if key.lower() == original_path.lower()]
                current = apk.asset(name, original_path)
                before, after = graph(original), graph(current)
                old_external = [r.path for r in original.assets_file.externals]
                new_external = [r.path for r in current.assets_file.externals]
                changed_indices = [i + 1 for i in range(max(len(old_external), len(new_external)))
                    if (old_external[i] if i < len(old_external) else None) !=
                       (new_external[i] if i < len(new_external) else None)]
                # Every external PPtr carries its file index as an int32. An
                # index absent from every byte position in every complete native
                # hierarchy object cannot be used by that hierarchy. This is a
                # conservative proof: incidental integer occurrences stay pending.
                possible_used_indices = [i for i in changed_indices if any(
                    struct.pack('<i', i) in current.assets_file.objects[int(pid)].get_raw_data() for pid in after)]
                decoded_objects = []
                if before == after and possible_used_indices:
                    unresolved = set()
                    for pid in after:
                        obj = current.assets_file.objects[int(pid)]
                        suspected = [i for i in possible_used_indices if struct.pack('<i', i) in obj.get_raw_data()]
                        if not suspected:
                            continue
                        if obj.type.name == 'MonoBehaviour':
                            if schemas is None:
                                cache = source.prepared_path / 'native-conversion'
                                export = json.loads(read((cache / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()))
                                code_raw = read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
                                code = json.loads(code_raw)
                                assert export['manifest'] == code['manifest'] == source.version
                                # The export receipt retains its historical code
                                # manifest hash. Check actual loaded hot DLLs
                                # against the current code manifest below.
                                assert code['apk_sha256'] == source.apk_sha256
                                for dependency in export['type_dependencies']:
                                    raw_dll = read((cache / dependency['output']).relative_to(ROOT).as_posix())
                                    assert sha(raw_dll) == dependency['sha256']
                                for name, assembly in code['assemblies'].items():
                                    dll = cache / 'inputs/Managed' / name
                                    assert sha(read(dll.relative_to(ROOT).as_posix())) == assembly['decoded_sha256']
                                schemas = CurrentSchemas(cache / 'inputs/Managed')
                            fields = schemas.read(obj)
                        else:
                            fields = obj.read_typetree(check_read=True)
                            old_fields = original.assets_file.objects[int(pid)].read_typetree(check_read=True)
                            assert fields == old_fields
                        # Built-in object schemas decode every byte. Lengths,
                        # names and ordinary integer fields can contain the same
                        # bytes as an external file index without being PPtrs.
                        used = [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed_indices]
                        unresolved.update(p['m_FileID'] for p in used)
                        decoded_objects.append(dict(path_id=pid, type=obj.type.name, pointers=list(pointers(fields))))
                    possible_used_indices = sorted(unresolved)
                if before != after or possible_used_indices or original.assets_file.name.lower() != current.assets_file.name.lower():
                    pending.append(dict(path=path, original_path=original_path,
                        different_objects=sum(before.get(pid) != after.get(pid) for pid in set(before) | set(after)),
                        external_table_changed=old_external != new_external,
                        changed_external_indices=changed_indices, possible_used_changed_indices=possible_used_indices,
                        reason='Full native hierarchy or ordered external table changed; migrate separately'))
                    continue
                payload, meta = read(path), read(path + '.meta')
                record = installed[path]
                assert record['sha256'] in (sha(payload), sha(payload.replace(b'\r\n', b'\n'))), path
                assert record['meta_sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
                outputs.append(dict(path=path, sha256=sha(payload), previous_sha256=sha(payload), meta_sha256=sha(meta),
                    map_class_id=map_id, source=apk.provenance(current), object_sha256=sha(current.get_raw_data()),
                    original_path=original_path, objects=after, external_table=new_external, historical_external_table=old_external,
                    cab=current.assets_file.name, changed_external_indices=changed_indices,
                    reference_proof='Changed file indices are either absent at every byte offset or excluded from actual non-null PPtrs by complete native schema decoding. Every used external table entry and own CAB are unchanged.',
                    decoded_reference_objects=decoded_objects,
                    historical=dict(receipt=binding_path, source_receipt=source_path, root_pointer='/roots/' + str(index)),
                    bundle_proof=f'{map_id}:{name}',
                    format='Complete hierarchy object IDs, types and native bytes identical; all possibly used external identities unchanged; installed prefab format and metadata retained'))
                inputs.pop(path)
            loaded.clear()
            gc.collect()
            print('Compared native region-label hierarchies:', map_id, 'bound:', len(outputs), 'pending:', len(pending), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('bind_current_region_label_graphs.py', 'bind_current_unchanged_map14_prefab_graphs.py',
                 'current_native_apk.py', 'official_apk.py', 'official_manifest.py', 'prepare_unity_bundle_inputs.py',
                 'current_component_schemas.py', 'official_unity_schema.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    if schemas is not None:
        for path in (source.prepared_path / 'native-conversion/inputs/Managed').glob('*.dll'):
            read(path.relative_to(ROOT).as_posix())
        read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
        read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_input_snapshots=snapshots, bundles=bundles, outputs=outputs, pending=pending,
        schemas=schemas.records if schemas is not None else {},
        operation='Bind only previously installed native region-label prefabs whose full hierarchy objects match the authenticated historical official input. Changed external indices must be absent from all raw bytes or from actual non-null PPtrs after full schema decoding. All used external entries and own CAB are unchanged. Verify installed prefab and metadata snapshots. Retain bytes, GUIDs, local IDs and formats without runtime validation. Changed objects, external asset payloads and runtime code remain separate scopes. No unused resource is converted.')
    (work / 'native-label-graph-selection.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    if outputs:
        (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound unchanged native label graphs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
