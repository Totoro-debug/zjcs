"""Bind selected existing UI prefabs whose complete current native graph is unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from bind_current_region_label_graphs import pointers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource

RECEIPT = ROOT / 'assets/reference/current-884-additional-ui-prefabs-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    comparison = json.loads((work / 'comparison.json').read_bytes())
    selected = [row for row in comparison['results'] if row['status'] == 'same graph']
    assert selected and not RECEIPT.exists()
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed/name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    outputs, pending, historical_inputs, loaded = [], [], {}, {}
    with CurrentNativeApk(source.prepared_path/'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for row in selected:
            path, history_path, original = row['path'], row['history'], row['prefab']['originalSource']
            try:
                history = json.loads(read(history_path))
                if path.endswith('/PinnedTasks/TaskListItem.prefab') and path not in history.get('installed_output_sha256', {}):
                    history_path = 'assets/reference/home-task-ui-native-source-manifest.json'
                    history = json.loads(read(history_path))
                assert history['manifest'] == original['manifest'] == '884_156692'
                exact = [v for v in history['native_recovery']['prefabs'] if v == row['prefab']]
                assert len(exact) == 1
                payload, meta = read(path), read(path+'.meta')
                installed = history.get('installed_output_sha256', history.get('installed', {}))
                assert installed[path] in (sha(payload),sha(payload.replace(b'\r\n',b'\n')))
                assert installed[path+'.meta'] in (sha(meta),sha(meta.replace(b'\r\n',b'\n')))
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})',meta)[1].decode()
                if 'roots' in history:
                    assert guid == history['roots'][row['prefab']['name']]['guid']
                old = comparison['downloads'][original['bundle_hash']]
                old_path = Path(old['path']).resolve()
                assert old_path.parent == work and old_path.name == original['bundle_hash']+'.bundle'
                raw = old_path.read_bytes()
                digest = original.get('raw_sha256',original.get('bundle_sha256'))
                assert sha(raw) == old['sha256'] == digest
                assert len(raw) == original.get('raw_size',original.get('bundle_size'))
                assert hashlib.md5(raw).hexdigest() == original['bundle_hash']
                expected_url = original.get('url') or ('https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/'+original['bundle_hash']+'.bundle')
                assert old['url'] == expected_url
                if old_path not in loaded: loaded[old_path] = UnityPy.load(Apk.decode(raw))
                before, = [o for o in loaded[old_path].objects if str(o.path_id)==original['path_id']]
                current, = [o for o in apk.objects(original['bundle']) if str(o.path_id)==original['path_id']]
                assert row['prefab']['originalRoot'].lower() == before.assets_file.name.lower()+':'+str(before.path_id)
                assert before.assets_file.name.lower() == current.assets_file.name.lower()
                old_graph, current_graph = graph(before), graph(current)
                assert old_graph == current_graph
                old_external = [e.path for e in before.assets_file.externals]
                new_external = [e.path for e in current.assets_file.externals]
                changed = [i+1 for i in range(max(len(old_external),len(new_external))) if
                    (old_external[i] if i<len(old_external) else None) != (new_external[i] if i<len(new_external) else None)]
                decoded = []
                for pid in current_graph:
                    obj = current.assets_file.objects[int(pid)]
                    if not any(struct.pack('<i',i) in obj.get_raw_data() for i in changed): continue
                    fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                    used = [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed]
                    assert not used, ('Changed external reference is used',pid,used)
                    decoded.append(dict(path_id=pid,type=obj.type.name))
                historical_inputs[original['bundle_hash']] = dict(url=expected_url,sha256=digest,bytes=len(raw),source=original)
                outputs.append(dict(path=path,sha256=sha(payload),previous_sha256=sha(payload),meta_sha256=sha(meta),
                    guid=guid,historical_receipt=history_path,source=apk.provenance(current),
                    original_root=row['prefab']['originalRoot'],native_objects=current_graph,
                    previous_external=old_external,current_external=new_external,
                    changed_external_indices=changed,fully_decoded_candidates=decoded))
            except (AssertionError,KeyError,ValueError,TypeError,OSError) as exc:
                pending.append(dict(path=path,reason=str(exc)))
                print('Pending:',path,str(exc),flush=True)
    assert outputs
    for path in ('scripts/bind_current_884_additional_ui_prefabs.py','scripts/bind_current_region_label_graphs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py','scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py','scripts/official_apk.py'):
        read(path)
    for path,digest in inputs.items(): assert sha((ROOT/path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT/row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT/(row['path']+'.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1,manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,
        historical_inputs=historical_inputs,outputs=outputs,pending=pending,
        operation='Bind only existing prefabs with identical complete native object graphs and no typed pointers to changed external table entries. Preserve installed projections and metadata; referenced assets have separate provenance.')
    RECEIPT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Bound unchanged current UI prefabs:',len(outputs),'pending:',len(pending),flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    bind(parser.parse_args().work)
