"""Bind existing partner card, property rows, dialogue items and star-god groups after complete native field comparison."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
from types import SimpleNamespace

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents

TARGETS = ('unity/Assets/Official/Partners/UI/Card/NpcPanelNpcItem.prefab',
           'unity/Assets/Official/Partners/UI/DetailWindow/NativePrefabs/a4081d638ae98b84.prefab',
           'unity/Assets/Official/Partners/UI/DialoguePlayback/NativePrefabs/9e4e500e3555f2fa.prefab',
           'unity/Assets/Official/Partners/UI/StarGod/NativePrefabs/246afa590cd378a4.prefab')
RECEIPT = 'assets/reference/current-partner-secondary-prefabs-source-manifest.json'


def exact_numbers(value):
    """Keep signed zero and all finite native floating-point bits significant."""
    if isinstance(value, float):
        return {'ieee754_float64': struct.pack('<d', value).hex()}
    if isinstance(value, list):
        return [exact_numbers(item) for item in value]
    if isinstance(value, dict):
        return {key: exact_numbers(item) for key, item in value.items()}
    return value


def bind(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    source = OfficialSource()
    assert selection['manifest'] == source.version
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty, ('Concurrent input edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    code = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    assert sha(read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    outputs = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for target in TARGETS:
            assert target in tracked and target + '.meta' in tracked
            raw, meta = read(target), read(target + '.meta')
            entry, = [row for row in selection['remaining'] if row['path'] == target]
            assert sha(raw) == entry['sha256']
            historical = next(row for row in entry['historical'] if row['manifest'] == '884_156692' and row['sha256'] == sha(raw))
            history = json.loads(read(historical['receipt']))
            assert (target, sha(raw), historical['manifest'], historical['pointer'], historical.get('meta_sha256')) in set(records(history))
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            if target.endswith('/Card/NpcPanelNpcItem.prefab'):
                binding = json.loads(read('assets/reference/partner-card-binding-source-manifest.json'))
                assert binding['root']['guid'] == guid and binding['installed_root'] == Path(target).parent.as_posix()
                assert binding['outputs'][Path(target).name] == sha(raw)
                assert binding['outputs'][Path(target).name + '.meta'] == sha(meta)
                owner = json.loads(read('assets/reference/partner-panel-native-source-manifest.json'))
                recovered, = [row for row in owner['native_recovery']['prefabs'] if row['name'] == 'NpcPanelNpcItem']
                native_root = recovered['originalRoot']
                original = recovered['originalSource']
            else:
                owner = ('partner-detail-window-native' if '/DetailWindow/' in target else
                         'partner-dialogue-playback-native' if '/DialoguePlayback/' in target else 'partner-panel-native')
                binding = json.loads(read('assets/reference/' + owner + '-source-manifest.json'))
                native_root, record = next((key, value) for key, value in binding['objects'].items() if value.get('guid') == guid)
                assert target.endswith(record['output']) and record['mapped_objects'] > 0
                original = record['source']
            cab, pid = native_root.split(':')
            pid = int(pid)
            bundle_path = work / (original['bundle_hash'] + '.bundle')
            if not bundle_path.exists():
                import requests
                url = original.get('url') or 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + original['bundle_hash'] + '.bundle'
                response = requests.get(url, timeout=(15, 60))
                response.raise_for_status()
                payload = response.content
                assert sha(payload) == original.get('raw_sha256', original.get('bundle_sha256'))
                bundle_path.write_bytes(payload)
            bundle_raw = bundle_path.read_bytes()
            assert hashlib.md5(bundle_raw).hexdigest() == original['bundle_hash']
            assert sha(bundle_raw) == original.get('raw_sha256', original.get('bundle_sha256'))
            assert len(bundle_raw) == original.get('raw_size', original.get('bundle_size'))
            old = UnityPy.load(Apk.decode(bundle_raw))
            old.path = str(work)
            previous, = [obj for obj in old.objects if obj.assets_file.name.lower() == cab.lower() and obj.path_id == pid]
            if not target.endswith('/Card/NpcPanelNpcItem.prefab'):
                assert sha(previous.get_raw_data()) == record['original_sha256']
            current, = [obj for obj in apk.objects(original['bundle']) if obj.assets_file.name.lower() == cab.lower() and obj.path_id == pid]
            old_graph, new_graph = graph(previous), graph(current)
            assert old_graph.keys() == new_graph.keys()
            installed = documents(raw.decode('utf-8-sig'))
            assert len(installed) == len(old_graph)
            assert Counter(next(iter(body)) for body in installed.values()) == Counter(previous.assets_file.objects[int(key)].type.name for key in old_graph)
            assert Counter(body['GameObject']['m_Name'] for body in installed.values() if 'GameObject' in body) == Counter(
                previous.assets_file.objects[int(key)].peek_name() for key in old_graph if previous.assets_file.objects[int(key)].type.name == 'GameObject')
            old_external = [item.path for item in previous.assets_file.externals]
            new_external = [item.path for item in current.assets_file.externals]
            objects = []
            for key in sorted(new_graph):
                a, b = previous.assets_file.objects[int(key)], current.assets_file.objects[int(key)]
                assert a.type.name == b.type.name
                script_identity = None
                if b.type.name == 'MonoBehaviour':
                    script = b.read(check_read=False).m_Script.read()
                    name = (script.m_Namespace + '.' if script.m_Namespace else '') + script.m_ClassName
                    # Decode both complete byte streams using the same selected
                    # official field schema; do not resolve obsolete script caches.
                    try:
                        left = schemas.read(SimpleNamespace(assets_file=a.assets_file, read=b.read, read_typetree=a.read_typetree))
                        right = schemas.read(b)
                    except Exception as exc:
                        raise ValueError((target, key, name, a.byte_size, b.byte_size)) from exc
                    script_identity = dict(assembly=script.m_AssemblyName, name=name)
                else:
                    left, right = a.read_typetree(check_read=True), b.read_typetree(check_read=True)
                left = exact_numbers(canonical(left, old_external))
                right = exact_numbers(canonical(right, new_external))
                assert left == right, ('Actual field or PPtr target changed', target, key)
                objects.append(dict(path_id=key, type=b.type.name, old_sha256=old_graph[key], sha256=new_graph[key],
                    canonical_fields_sha256=sha(json.dumps(right, sort_keys=True, separators=(',', ':')).encode()), script=script_identity))
            outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(current),
                native_root=native_root, historical_record=historical, historical_owner=original,
                historical_bundle=dict(sha256=sha(bundle_raw), size=len(bundle_raw)),
                historical_external=old_external, current_external=new_external, native_objects=objects,
                raw_changed_objects=[key for key in old_graph if old_graph[key] != new_graph[key]]))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/bind_current_884_shifted_ui_prefabs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/inventory_resource_source_versions.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        format_changed=False, component_schemas=schemas.records,
        operation='Only the existing installed 884 card, property-row group, dialogue-playback item and star-god card group are selected; native roots come from authenticated historical binding and recovery records. Authenticate original complete bundles and historical installed output hashes; strictly decode every complete object on both sides with the current official field schema. Object sets, fields, IEEE floating-point values and actual canonical PPtr targets all match. Raw differences only reindex references; retain local projection, GUIDs, subtree adapters and loading identity. External payload contents and runtime rules keep independent provenance. No runtime verification or unused resource conversion for identical content and format.')
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Bound current secondary partner prefabs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
