"""Bind existing home player parent-layout snapshots to identical current objects."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from bind_current_region_label_graphs import pointers
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_current_partner_native import documents

INFO = 'unity/Assets/Official/Home/UI/PlayerInfo/original-parent-context.json'
PANEL = 'unity/Assets/Official/Home/UI/PlayerPanel/original-parent-context.json'
HISTORIES = {INFO:'assets/reference/home-player-info-native-source-manifest.json',
             PANEL:'assets/reference/home-player-panel-native-source-manifest.json'}
RECEIPT = 'assets/reference/current-home-player-parent-context-source-manifest.json'
EXPORT = 'ExportedProject/Assets/Prefabs/UI/Main/MainCanvas.prefab'


def sha(raw): return hashlib.sha256(raw).hexdigest()


def chain(objects, names):
    roots = [o for o in objects if o.type.name == 'GameObject' and o.read().m_Name == names[0]]
    assert len(roots) == 1
    current, result = roots[0], []
    for index, name in enumerate(names):
        go = current.read()
        assert go.m_Name == name
        transform = go.m_Component[0].component.deref()
        assert transform.type.name == 'RectTransform'
        result.append((current, transform))
        if index+1 < len(names):
            children = [p.deref().read().m_GameObject.deref() for p in transform.read().m_Children]
            matches = [o for o in children if o.read().m_Name == names[index+1]]
            assert len(matches) == 1
            current = matches[0]
    return result


def bind(work):
    work = work.resolve()
    assert work.parent == (ROOT/'output/validation').resolve()
    marker = json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert not (ROOT/RECEIPT).exists()
    dirty = set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit',path)
        raw = (ROOT/path).read_bytes(); inputs[path] = sha(raw); return raw
    histories = {path:json.loads(read(name)) for path,name in HISTORIES.items()}
    for history in histories.values(): assert history['manifest'] == '884_156692'
    source = OfficialSource(); cache = source.prepared_path/'native-conversion'
    checkpoint_path = (cache/'native-export-source-manifest.json').relative_to(ROOT).as_posix()
    checkpoint = json.loads(read(checkpoint_path))
    inventory_path = (cache/'source-manifest.json').relative_to(ROOT).as_posix()
    inventory = json.loads(read(inventory_path))
    assert checkpoint['manifest'] == inventory['manifest'] == source.version
    assert inventory['apk_sha256'] == source.apk_sha256 and checkpoint['input_manifest_sha256'] == inputs[inventory_path]
    assert code_receipt_matches(source.prepared_path/'code-manifest.json',checkpoint['code_manifest_sha256'],source.version)
    export = (cache/'native-export'/EXPORT).relative_to(ROOT).as_posix()
    native_raw = read(export)
    expected, = [x['sha256'] for x in checkpoint['outputs'] if x['path']==EXPORT]
    assert sha(native_raw) == expected
    native = documents(native_raw.decode('utf8'))
    comparison = json.loads((work/'comparison.json').read_bytes())
    record, = [r for r in comparison['results'] if r['path'].endswith('/HomeNameText.prefab') and r['status']=='same graph']
    original = record['prefab']['originalSource']
    assert original == next(r for r in histories[INFO]['native_recovery']['prefabs'] if r['name']=='HomeNameText')['originalSource']
    downloaded = comparison['downloads'][original['bundle_hash']]
    historical_path = Path(downloaded['path']).resolve()
    assert historical_path.parent == work and historical_path.name == original['bundle_hash']+'.bundle'
    raw = historical_path.read_bytes()
    assert sha(raw) == downloaded['sha256'] == original['bundle_sha256'] and len(raw) == original['bundle_size']
    assert hashlib.md5(raw).hexdigest() == original['bundle_hash'] and downloaded['url'] == original['url']
    old = UnityPy.load(Apk.decode(raw))
    outputs, object_proofs = [], {}
    with CurrentNativeApk(cache,source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current = apk.objects(original['bundle'])
        for path, history in histories.items():
            payload, meta = read(path), read(path+'.meta')
            installed = history['installed_output_sha256']
            assert installed[path] in (sha(payload),sha(payload.replace(b'\r\n',b'\n')))
            assert installed[path+'.meta'] in (sha(meta),sha(meta.replace(b'\r\n',b'\n')))
            value = json.loads(payload)
            expected_context = history['original_parent_context']
            assert value == (expected_context if path==INFO else dict(chain=expected_context))
            for key, rows in value.items():
                names = [row['name'] for row in reversed(rows)]
                before, after = chain(old.objects,names), chain(current,names)
                for index, (prior, new) in enumerate(zip(before,after)):
                    for a,b in zip(prior,new):
                        assert a.type.name == b.type.name and a.path_id == b.path_id
                        assert a.assets_file.name.lower() == b.assets_file.name.lower()
                        assert a.get_raw_data() == b.get_raw_data()
                        old_external = [e.path for e in a.assets_file.externals]
                        new_external = [e.path for e in b.assets_file.externals]
                        changed = [i+1 for i in range(max(len(old_external),len(new_external))) if
                            (old_external[i] if i<len(old_external) else None) != (new_external[i] if i<len(new_external) else None)]
                        if any(struct.pack('<i',i) in b.get_raw_data() for i in changed):
                            refs = pointers(b.read_typetree(check_read=True))
                            assert not [p for p in refs if p['m_PathID'] and p['m_FileID'] in changed]
                        object_proofs[str(b.path_id)] = dict(type=b.type.name,sha256=sha(b.get_raw_data()),
                            source=apk.provenance(b),previous_external=old_external,current_external=new_external,
                            changed_external_indices=changed)
                    snapshot = rows[len(rows)-1-index]
                    current_candidates = []
                    for native_id, doc in native.items():
                        rect = doc.get('RectTransform')
                        if rect is None: continue
                        go = native.get(rect['m_GameObject']['fileID'],{}).get('GameObject',{})
                        if go.get('m_Name') == names[index]: current_candidates.append((native_id,rect))
                    # Parent chain names disambiguate same-named nodes in the export.
                    found = []
                    for native_id,rect in current_candidates:
                        chain_names=[]; ident=native_id
                        while ident and ident in native:
                            t=native[ident].get('RectTransform') or native[ident].get('Transform')
                            if t is None: break
                            chain_names.append(native.get(t['m_GameObject']['fileID'],{}).get('GameObject',{}).get('m_Name'))
                            ident=t['m_Father']['fileID']
                        if chain_names == list(reversed(names[:index+1])): found.append(rect)
                    rect, = found
                    prior_rect = snapshot['rect']
                    skip = {'m_GameObject','m_Father','m_Children'}
                    assert {k:v for k,v in rect.items() if k not in skip} == {k:v for k,v in prior_rect.items() if k not in skip}
                    assert len(rect['m_Children']) == len(prior_rect['m_Children'])
            outputs.append(dict(path=path,sha256=sha(payload),previous_sha256=sha(payload),meta_sha256=sha(meta),
                historical_receipt=HISTORIES[path]))
    for name in ('scripts/bind_current_home_player_parent_context.py','scripts/bind_current_region_label_graphs.py','scripts/prepare_current_partner_native.py',
                 'scripts/current_native_apk.py','scripts/official_apk.py'):
        read(name)
    for path,digest in inputs.items(): assert sha((ROOT/path).read_bytes()) == digest,path
    result = dict(format=1,manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,
        historical_bundle=dict(url=original['url'],sha256=sha(raw),bytes=len(raw),source=original),
        objects=object_proofs,outputs=outputs,
        operation='Compare complete original GameObject and RectTransform bytes along the existing player parent chains, and compare their exported non-reference layout fields. Retain the historical export identities and installed JSON metadata.')
    (ROOT/RECEIPT).write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Bound existing home player parent contexts:',len(outputs),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    bind(parser.parse_args().work)
