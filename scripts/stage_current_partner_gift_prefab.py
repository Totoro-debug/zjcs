"""Stage the existing gift panel with the current native child layout."""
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

TARGETS = ('unity/Assets/Official/Partners/UI/GiftController/NpcGiftContent.prefab',)
RECEIPT = 'assets/reference/current-partner-gift-prefab-source-manifest.json'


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
            template = history['template_selection']
            native_root = template['gift_panel']['source_root']
            cab, pid = native_root.split(':')
            pid = int(pid)
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            assert sum(ref.get('guid') == guid for ref in history['roots'].values()) == 1
            owners = [row for row in history.get('recovery', history.get('native_recovery', {}))['prefabs']
                      if row['originalRoot'].split(':')[0].lower() == cab.lower()]
            assert owners and all({k: v for k, v in row['originalSource'].items() if k != 'path_id'} ==
                {k: v for k, v in owners[0]['originalSource'].items() if k != 'path_id'} for row in owners)
            original = owners[0]['originalSource']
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
            current, = [obj for obj in apk.objects(original['bundle']) if obj.assets_file.name.lower() == cab.lower() and obj.path_id == pid]
            if previous.type.name != 'GameObject':
                previous = previous.read(check_read=False).m_GameObject.deref()
                current = current.read(check_read=False).m_GameObject.deref()
                assert previous.path_id == current.path_id
                native_root = previous.assets_file.name.lower() + ':' + str(previous.path_id)
            old_graph, new_graph = graph(previous), graph(current)
            print(target, previous.type.name, previous.peek_name(), len(old_graph), len(new_graph), flush=True)
            removed = set(old_graph) - set(new_graph)
            assert not (set(new_graph) - set(old_graph)) and len(removed) == 6
            native_removed = {}
            removed_root, = [previous.assets_file.objects[int(key)] for key in removed
                            if previous.assets_file.objects[int(key)].type.name == 'GameObject']
            assert removed_root.peek_name() == 'OverrideMask'
            assert set(graph(removed_root)) == removed
            assert Counter(previous.assets_file.objects[int(key)].type.name for key in removed) == {
                'GameObject': 1, 'RectTransform': 1, 'CanvasRenderer': 1, 'MonoBehaviour': 3}
            for key in removed:
                obj = previous.assets_file.objects[int(key)]
                value = obj.read(check_read=False)
                script = value.m_Script.read().m_ClassName if obj.type.name == 'MonoBehaviour' else None
                native_removed[key] = dict(type=obj.type.name, name='OverrideMask', script=script, sha256=old_graph[key])
            assert {row['script'] for row in native_removed.values() if row['script']} == {'UIBloomGraphicElement', 'LayoutElement', 'Image'}
            removed_transform, = [previous.assets_file.objects[int(key)] for key in removed
                                  if previous.assets_file.objects[int(key)].type.name == 'RectTransform']
            parent_id = str(removed_transform.read().m_Father.path_id)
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
                if key == parent_id:
                    assert a.type.name == 'RectTransform'
                    children = left['m_Children']
                    left['m_Children'] = [row for row in children if str(row['m_PathID']) not in removed]
                    assert len(children) - len(left['m_Children']) == 1
                left = exact_numbers(canonical(left, old_external))
                right = exact_numbers(canonical(right, new_external))
                assert left == right, ('Actual field or PPtr target changed', target, key)
                objects.append(dict(path_id=key, type=b.type.name, old_sha256=old_graph[key], sha256=new_graph[key],
                    canonical_fields_sha256=sha(json.dumps(right, sort_keys=True, separators=(',', ':')).encode()), script=script_identity))
            local_root, = [pid for pid, body in installed.items() if body.get('GameObject', {}).get('m_Name') == 'OverrideMask']
            local_removed = {local_root, *[row['component']['fileID'] for row in installed[local_root]['GameObject']['m_Component']]}
            assert len(local_removed) == 6
            local_transform, = [pid for pid in local_removed if 'RectTransform' in installed[pid]]
            local_parent = installed[local_transform]['RectTransform']['m_Father']['fileID']
            assert Counter(next(iter(installed[pid])) for pid in local_removed) == Counter(row['type'] for row in native_removed.values())
            candidate = raw
            line = re.compile(rb'(?m)^  - \{fileID: ' + str(local_transform).encode() + rb'\}\r?\n')
            assert len(line.findall(candidate)) == 1
            candidate = line.sub(b'', candidate)
            for pid in local_removed:
                section = re.compile(rb'(?ms)^--- !u!\d+ &' + str(pid).encode() + rb'\r?\n.*?(?=^--- !u!|\Z)')
                assert len(section.findall(candidate)) == 1
                candidate = section.sub(b'', candidate)
            updated = documents(candidate.decode('utf-8-sig'))
            assert set(installed) - set(updated) == local_removed and not (set(updated) - set(installed))
            for pid, body in updated.items():
                if pid == local_parent:
                    expected = dict(installed[pid]['RectTransform'])
                    expected['m_Children'] = [row for row in expected['m_Children'] if row['fileID'] not in local_removed]
                    assert body == {'RectTransform': expected}
                else:
                    assert body == installed[pid]
            for pid in local_removed:
                assert not re.search(rb'fileID: ' + str(pid).encode() + rb'\b', candidate)
            staged = work / 'partner-gift-candidate.prefab'
            assert not staged.exists()
            staged.write_bytes(candidate)
            outputs.append(dict(path=target, previous_sha256=sha(raw), sha256=sha(candidate), meta_sha256=sha(meta),
                staged=staged.relative_to(ROOT).as_posix(), source=apk.provenance(current),
                native_root=native_root, historical_record=historical, historical_owner=original,
                historical_bundle=dict(path=bundle_path.relative_to(ROOT).as_posix(), sha256=sha(bundle_raw), size=len(bundle_raw)),
                historical_external=old_external, current_external=new_external, native_objects=objects,
                removed_native=native_removed, removed_local_file_ids=sorted(local_removed)))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/bind_current_884_shifted_ui_prefabs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/inventory_resource_source_versions.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        format_changed=True, installed=False, component_schemas=schemas.records,
        operation='Only the existing installed 884 gift-panel subtree is selected. Authenticate historical bundle and installed outputs, and decode all native objects strictly with the current official schema. Current content removes exactly the OverrideMask child and its five components; all remaining complete fields and actual PPtr targets match. Remove the matching local child, its components and its parent-list entry only; preserve metadata, layout, object IDs and all other fields. Unity import and affected native interaction/render/save validation required before install.')
    (work / 'partner-gift-plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Staged current partner gift panel; validation required:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
