"""Bind installed Map11 UI projections to complete unchanged current native graphs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import UnityPy
from bind_current_map14_environment_prefabs import hierarchy, pointers
from bind_current_minimap_prefab_graphs import managed_indices
from compare_native_pointer_indices import compare
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha


ORIGINAL = 'unity/Assets/Official/World/Map/11/UI/source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map11-ui-native-graphs-source-manifest.json'


def bind(work, receipt_path=RECEIPT):
    if work.parent != ROOT / 'output/validation' or Path(json.loads(
            (work / '.zjcs-validation.json').read_bytes())['repository']).resolve() != ROOT:
        raise ValueError('Use an owned isolated validation directory')
    if (ROOT / receipt_path).exists():
        raise FileExistsError(receipt_path)
    selection = json.loads((work / 'comparison.json').read_bytes())['selected']
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, old_bundles = {}, [], {}

    def read(path):
        if path in dirty and path != Path(__file__).relative_to(ROOT).as_posix():
            raise ValueError('Concurrent Map11 UI input edit: ' + path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    original = json.loads(read(ORIGINAL))['source']
    roots = dict(original['prefabs'], **original['minimapMarkPrefabs'])
    code = source.prepared_path
    read((code / 'code-manifest.json').relative_to(ROOT).as_posix())
    read((code / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())
    managed = code / 'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():
        managed = code / 'native-conversion/inputs/Managed'
    for dll in managed.glob('*.dll'):
        read(dll.relative_to(ROOT).as_posix())
    schemas = CurrentSchemas()
    with CurrentNativeApk(code / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for selected in selection:
            path = selected['path']
            if not path.startswith('unity/Assets/Game/Resources/Map11/UI/') or not path.endswith('.prefab'):
                raise ValueError('Map11 installed UI prefabs only')
            if path not in tracked or path + '.meta' not in tracked:
                raise ValueError('Only bind existing tracked prefab assets')
            payload, meta = read(path), read(path + '.meta')
            if sha(payload) != selected['sha256']:
                raise ValueError('Selected Map11 UI prefab changed')
            historical = []
            for row in selected['historical']:
                document = json.loads(read(row['receipt']))
                record = document
                for token in row['pointer'].strip('/').split('/'):
                    token = token.replace('~1', '/').replace('~0', '~')
                    record = record[int(token)] if isinstance(record, list) else record[token]
                expected = record.get('sha256') if isinstance(record, dict) else record
                if expected in {sha(payload), sha(payload.replace(b'\r\n', b'\n'))}:
                    historical.append(row)
            if not historical:
                raise ValueError('Installed projection lacks matching historical output evidence')
            key = Path(path).stem
            previous = roots[key]
            if previous != selected['original']:
                raise ValueError('Original prefab source selection changed')
            digest = previous['bundle_hash']
            old_path = '.tools/source-packages/cloud/DefaultPackage/' + digest + '.bundle'
            if digest not in old_bundles:
                raw = read(old_path)
                if hashlib.md5(raw).hexdigest() != digest or sha(raw) != previous.get(
                        'bundle_sha256', previous.get('raw_sha256')):
                    raise ValueError('Original native bundle differs from its recorded input')
                env = UnityPy.load(Apk.decode(raw))
                old_bundles[digest] = {str(o.path_id): o for o in env.objects}
            before = old_bundles[digest][str(previous['path_id'])]
            after, = [o for o in apk.objects(previous['bundle'])
                      if str(o.path_id) == str(previous['path_id']) and o.type.name == 'GameObject']
            if before.peek_name() != key or after.peek_name() != key or before.assets_file.name != after.assets_file.name:
                raise ValueError('Native root identity changed')
            old, current = hierarchy(before), hierarchy(after)
            if old.keys() != current.keys():
                raise ValueError('Native hierarchy selection changed')
            objects, normalizations, local_dependencies = {}, {}, []
            for pid, obj in current.items():
                previous_obj = old[pid]
                if previous_obj.type != obj.type:
                    raise ValueError('Native component type changed')
                if obj.type.name == 'MonoBehaviour':
                    fields = schemas.read(obj)
                    script = obj.read(check_read=False).m_Script.read()
                    full = '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                    tree = schemas.tree(script.m_AssemblyName, full)
                    has_registry = any(n['type'] == 'ReferencedObject' for n in schemas.records[
                        script.m_AssemblyName + ':' + full])
                    proof = managed_indices(previous_obj, obj, fields, tree, schemas, has_registry)
                else:
                    fields = obj.read_typetree(check_read=True)
                    proof = compare(previous_obj, obj)
                objects[pid] = dict(type=obj.type.name, historical_sha256=sha(previous_obj.get_raw_data()),
                                    sha256=sha(obj.get_raw_data()))
                if proof['changes']:
                    normalizations[pid] = proof
                for field, ptr in pointers(fields):
                    target = str(ptr['m_PathID'])
                    if not ptr['m_FileID'] and target not in current:
                        old_target = previous_obj.assets_file.objects[int(target)]
                        new_target = obj.assets_file.objects[int(target)]
                        if old_target.type != new_target.type or old_target.peek_name() != new_target.peek_name():
                            raise ValueError('Local resource dependency identity changed')
                        local_dependencies.append(dict(owner=pid, field=field, path_id=target,
                                                       type=new_target.type.name, name=new_target.peek_name()))
            if objects != selected['objects'] or normalizations != selected['normalizations']:
                raise ValueError('Native graph comparison changed since selection')
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                                source=apk.provenance(after), object_sha256=sha(after.get_raw_data()),
                                original_input=dict(path=old_path, sha256=inputs[old_path]),
                                historical=historical, objects=objects, typed_reference_index_changes=normalizations,
                                local_dependencies=local_dependencies, format_change=False))
            inputs.pop(path)
            print('Bound current Map11 UI graph:', key, len(objects), flush=True)
    for name in ('scripts/bind_current_map11_ui_graphs.py', 'scripts/bind_current_map14_environment_prefabs.py',
                 'scripts/bind_current_minimap_prefab_graphs.py', 'scripts/compare_native_pointer_indices.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py'):
        read(name)
    for path, digest in inputs.items():
        if sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Map11 UI comparison input changed')
    for row in outputs:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha(
                (ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Concurrent installed prefab edit')
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                 outputs=outputs, schemas=schemas.records,
                 scope='Existing Map11 UI prefab hierarchy and component projection only. Runtime adapters and external fonts, sprites, materials, animation and other resource contents retain their individual provenance.',
                 operation='Authenticate original official bundle hashes and installed historical projection hashes. Compare every current hierarchy GameObject and component, fully decode managed fields, and restore exact historical bytes through typed external table indices only. Preserve prefab payloads, metadata, GUIDs and local IDs where the complete native graph is unchanged. No unused conversion or same-format runtime validation.')
    (work / 'map11-ui-graph-proof.json').write_bytes(encode(proof))
    (ROOT / receipt_path).write_bytes(encode(proof))
    print('Bound existing current Map11 UI prefabs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--receipt', default=RECEIPT)
    args = parser.parse_args()
    destination = (ROOT / args.receipt).resolve()
    if not destination.is_relative_to(ROOT / 'assets/reference') or not destination.name.endswith('-source-manifest.json'):
        raise ValueError('Use a source receipt beneath assets/reference')
    bind(args.work.resolve(), destination.relative_to(ROOT).as_posix())
