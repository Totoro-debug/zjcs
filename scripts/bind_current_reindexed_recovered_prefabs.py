"""Bind remaining installed 884 prefabs with identical complete current native graphs."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
from types import SimpleNamespace
from bind_current_reindexed_control_subtrees import exact_numbers
import re
import subprocess

import requests
from official_source import ROOT, OfficialSource
from official_apk import Apk, UnityPy
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_unchanged_map14_prefab_graphs import graph
from bind_current_884_shifted_ui_prefabs import canonical
from inventory_resource_source_versions import records, sha
from prepare_current_partner_native import documents

RECEIPT = 'assets/reference/current-reindexed-recovered-prefabs-source-manifest.json'
IDENTITY = re.compile(r'cab-[a-f0-9]+:-?[0-9]+')


def bind(work, selection_path):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert Path(marker['repository']).resolve() == ROOT
    source = OfficialSource()
    assert selection_path.is_relative_to(ROOT / 'output/validation')
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, histories, candidates, sources = {}, {}, {}, {}

    def read(name):
        assert name not in dirty, ('Concurrent input', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    for row in selection['remaining']:
        path = row['path']
        if not path.endswith('.prefab') or path not in tracked or path in dirty or path + '.meta' in dirty:
            continue
        for h in row['historical']:
            if h['manifest'] != '884_156692' or h['receipt'] in dirty or h['sha256'] != row['sha256']:
                continue
            if h['receipt'] not in histories:
                histories[h['receipt']] = json.loads(read(h['receipt']))
            history = histories[h['receipt']]
            if history.get('manifest') != '884_156692':
                continue
            prefabs = history.get('recovery', history.get('native_recovery', {})).get('prefabs', [])
            choices = [(p, p['originalRoot'], 'complete_recovered_root') for p in prefabs
                       if Path(path).stem == p['name'] and p.get('originalSource', {}).get('manifest') == '884_156692']
            if not choices and isinstance(history.get('objects'), dict):
                meta = read(path + '.meta')
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                matching = [(key, record) for key, record in history['objects'].items()
                            if isinstance(record, dict) and history.get('guid_aliases', {}).get(record.get('guid'), record.get('guid')) == guid and record.get('source', {}).get('manifest') == '884_156692'
                            and path.endswith(record.get('output', 'MISSING')) and IDENTITY.fullmatch(key)]
                if matching:
                    key, record = matching[0]
                    choices = [(dict(name=Path(path).stem, originalRoot=key, originalSource=record['source'],
                                     root_sha256=record.get('original_sha256')), key, 'installed_external_prefab')]
            if not choices and prefabs and isinstance(history.get('roots'), dict):
                meta = read(path + '.meta')
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                roots = [ref for ref in history['roots'].values() if isinstance(ref, dict) and ref.get('guid') == guid]
                if len(roots) == 1:
                    local = documents(read(path).decode('utf-8-sig'))
                    root_name = local.get(roots[0]['fileID'], {}).get('GameObject', {}).get('m_Name')
                    choices = [(record, record['originalRoot'], 'historically_aliased_recovered_root') for record in prefabs
                               if record['name'] == root_name and record.get('originalSource', {}).get('manifest') == '884_156692']
            if not choices:
                template = history.get('template_selection', {})
                root = (template.get('source_root') or template.get(Path(path).stem, {}).get('source_root')) if isinstance(template, dict) else None
                if not isinstance(root, str) or not IDENTITY.fullmatch(root):
                    continue
                raw, meta = read(path), read(path + '.meta')
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                matching_roots = [name for name, ref in history.get('roots', {}).items() if ref.get('guid') == guid]
                if len(matching_roots) != 1:
                    continue
                owner = [p for p in prefabs if p['originalRoot'].split(':')[0].lower() == root.split(':')[0].lower()]
                if not owner or any({k:v for k,v in p['originalSource'].items() if k != 'path_id'} != {k:v for k,v in owner[0]['originalSource'].items() if k != 'path_id'} for p in owner):
                    continue
                choices = [(owner[0], root, 'installed_template_subtree')]
            prefab, native_root, kind = choices[0]
            assert all(p['originalSource'] == prefab['originalSource'] and r == native_root for p, r, _ in choices)
            original = prefab['originalSource']
            if not original.get('bundle_hash') or not original.get('raw_sha256', original.get('bundle_sha256')):
                continue
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw) == row['sha256']
            assert any(p == path and digest == sha(raw) and version == '884_156692'
                       for p, digest, version, _, _ in records(history))
            record = dict(path=path, history=h['receipt'], history_record=h, prefab=prefab,
                          native_root=native_root, binding_kind=kind, sha256=sha(raw), meta_sha256=sha(meta))
            if path in candidates:
                assert candidates[path]['native_root'] == native_root
                break
            candidates[path] = record
            if original['bundle_hash'] in sources:
                previous = sources[original['bundle_hash']]
                assert previous.get('raw_sha256', previous.get('bundle_sha256')) == original.get('raw_sha256', original.get('bundle_sha256'))
            sources[original['bundle_hash']] = original
            break

    def historical(item):
        digest, original = item
        path = work / (digest + '.bundle')
        url = original.get('url') or 'https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + digest + '.bundle'
        try:
            if path.exists():
                raw = path.read_bytes()
            else:
                response = requests.get(url, timeout=(15, 60))
                response.raise_for_status()
                raw = response.content
            assert hashlib.md5(raw).hexdigest() == digest
            assert sha(raw) == original.get('raw_sha256', original.get('bundle_sha256'))
            assert len(raw) == original.get('raw_size', original.get('bundle_size'))
            if not path.exists():
                path.write_bytes(raw)
            return digest, dict(path=path, url=url, sha256=sha(raw), size=len(raw))
        except (OSError, ValueError, AssertionError, requests.RequestException) as exc:
            return digest, dict(error=str(exc), url=url)

    with ThreadPoolExecutor(max_workers=6) as pool:
        downloads = dict(pool.map(historical, sources.items()))
    print('Selected existing prefab roots:', len(candidates), 'historical bundles:', len(downloads), flush=True)
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    outputs, pending, old_bundles = [], [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for path, candidate in sorted(candidates.items()):
            original = candidate['prefab']['originalSource']
            download = downloads[original['bundle_hash']]
            if 'error' in download:
                pending.append(dict(path=path, reason=download['error']))
                continue
            try:
                if original['bundle_hash'] not in old_bundles:
                    env = UnityPy.load(Apk.decode(download['path'].read_bytes()))
                    env.path = str(work)
                    old_bundles[original['bundle_hash']] = {o.assets_file.name.lower() + ':' + str(o.path_id): o for o in env.objects}
                previous = old_bundles[original['bundle_hash']][candidate['native_root'].lower()]
                current_objects = {o.assets_file.name.lower() + ':' + str(o.path_id): o for o in apk.objects(original['bundle'])}
                current = current_objects[candidate['native_root'].lower()]
                if candidate['prefab'].get('root_sha256'):
                    assert sha(previous.get_raw_data()) == candidate['prefab']['root_sha256']
                assert previous.type.name == current.type.name == 'GameObject'
                before, after = graph(previous), graph(current)
                local = documents(read(path).decode('utf-8-sig'))
                assert len(local) == len(before), 'Installed projection is not the complete recorded subtree'
                local_kinds = Counter(next(iter(document)) for document in local.values())
                native_kinds = Counter(previous.assets_file.objects[int(pid)].type.name for pid in before)
                assert local_kinds == native_kinds, 'Installed subtree component types differ from the recorded root'
                local_names = Counter(document['GameObject']['m_Name'] for document in local.values() if 'GameObject' in document)
                native_names = Counter(previous.assets_file.objects[int(pid)].peek_name() for pid in before if previous.assets_file.objects[int(pid)].type.name == 'GameObject')
                assert local_names == native_names, 'Installed subtree node names differ from the recorded root'
                assert before.keys() == after.keys(), 'Native object membership changed; format validation required'
                old_external = [item.path for item in previous.assets_file.externals]
                new_external = [item.path for item in current.assets_file.externals]
                objects = []
                for pid in sorted(after):
                    a, b = previous.assets_file.objects[int(pid)], current.assets_file.objects[int(pid)]
                    assert a.type.name == b.type.name
                    if b.type.name == 'MonoBehaviour':
                        try:
                            left = schemas.read(SimpleNamespace(assets_file=a.assets_file, read=b.read, read_typetree=a.read_typetree))
                            right = schemas.read(b)
                        except (AssertionError, ValueError, TypeError, KeyError, IndexError, EOFError) as exc:
                            name = b.read(check_read=False).m_Script.read().m_ClassName
                            raise ValueError(('Review serialized schema', pid, name, a.byte_size, b.byte_size, str(exc))) from exc
                    else:
                        left, right = a.read_typetree(check_read=True), b.read_typetree(check_read=True)
                    left = exact_numbers(canonical(left, old_external))
                    right = exact_numbers(canonical(right, new_external))
                    assert left == right, ('Native field or reference changed; review replacement', pid)
                    objects.append(dict(path_id=pid, type=b.type.name, previous_sha256=sha(a.get_raw_data()),
                        sha256=sha(b.get_raw_data()), canonical_fields_sha256=sha(json.dumps(right,sort_keys=True,separators=(',', ':')).encode())))
                raw, meta = read(path), read(path + '.meta')
                assert sha(raw) == candidate['sha256'] and sha(meta) == candidate['meta_sha256']
                outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(current),
                    native_root=candidate['native_root'], binding_kind=candidate['binding_kind'], native_objects=objects,
                    historical_receipt=candidate['history'], historical_record=candidate['history_record'], historical_owner=original,
                    historical_bundle=dict(url=download['url'], sha256=download['sha256'], size=download['size']),
                    previous_external=old_external, current_external=new_external))
                print('Retain identical current root:', path, flush=True)
            except (AssertionError, KeyError, ValueError, TypeError, OSError) as exc:
                pending.append(dict(path=path, reason=str(exc)))
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/bind_current_884_shifted_ui_prefabs.py',
                 'scripts/inventory_resource_source_versions.py', 'scripts/bind_current_reindexed_control_subtrees.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert outputs
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False, inputs=inputs, outputs=outputs, pending=pending,
        operation='Only historically installed 884 prefab outputs matching their recorded bytes are selected. Recover exact complete historical bundles; locate complete native roots or explicitly recorded installed template subtrees. Strictly decode both complete original object graphs using current authenticated schemas. Object sets, complete fields, IEEE floating-point bits and canonical PPtr targets must match; raw reference numbering may differ. Retain installed projection, subtree adaptations, GUIDs and object IDs without runtime validation for identical content/format. Changed graphs remain pending; external payload contents, other prefab projections and runtime logic have independent provenance. No uninstalled resources converted.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Current equal reindexed recovered roots:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    args = parser.parse_args()
    bind(args.work, args.selection.resolve())
