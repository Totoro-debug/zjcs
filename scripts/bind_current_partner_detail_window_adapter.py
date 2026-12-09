"""Refresh the existing complete-detail adapter after its native window migration."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from inventory_resource_source_versions import sha
from npc_travel_language import language
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents

TARGET = 'unity/Assets/Game/Resources/Partners/OfficialPartnerDetailWindowAssetCatalog.asset'
PREFAB = 'unity/Assets/Official/Partners/UI/DetailWindow/NpcDetailPanel.prefab'
HISTORY = 'assets/reference/partner-detail-window-native-source-manifest.json'
NATIVE = 'assets/reference/current-partner-detail-window-prefab-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-detail-window-adapter-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/PartnersUI/OfficialPartnerDetailWindowAssetCatalog.cs'


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    source=OfficialSource();inputs={}
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    def read(path):
        assert path not in dirty,('Concurrent edit',path)
        raw=(ROOT/path).read_bytes();inputs[path]=sha(raw);return raw
    raw,meta=read(TARGET),read(TARGET+'.meta')
    assert subprocess.check_output(['git','show','HEAD:'+TARGET],cwd=ROOT)==raw
    history=json.loads(read(HISTORY));assert history['manifest']=='884_156692'
    assert history['installed_output_sha256'][TARGET]==sha(raw)
    native=json.loads(read(NATIVE));assert native['manifest']==source.version and native['installed'] and native['validation']['visual_inspected']
    record,=[r for r in native['outputs'] if r['path']==PREFAB]
    assert sha(read(PREFAB))==record['sha256'] and sha(read(PREFAB+'.meta'))==record['meta_sha256']
    docs=documents(raw.decode('utf-8-sig'));body,=docs.values();fields=body['MonoBehaviour']
    assert set(k for k in fields if not k.startswith('m_'))=={'panelPrefab','texts'}
    guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})',(ROOT/(PREFAB+'.meta')).read_bytes())[1].decode()
    assert fields['panelPrefab']==dict(fileID=1709254077376921,guid=guid,type=3)
    assert fields['m_Script']['guid']==re.search(rb'(?m)^guid: ([a-f0-9]{32})',read(SCRIPT+'.meta'))[1].decode()
    read(SCRIPT)
    old=fields['texts'];assert all(set(r)=={'key','text'} and isinstance(r['text'],str) for r in old)
    keys={r['key'] for r in old};assert len(keys)==len(old)
    current,origins=language(keys,source)
    assert set(current)==keys and all(r['manifest']==source.version for r in origins.values())
    changed=[r['key'] for r in old if r['text']!=current[r['key']]]
    candidate=raw
    if changed:
        updated=[dict(key=r['key'],text=current[r['key']]) for r in old]
        assert raw.count(b'  texts:\n')==1
        prefix=raw[:raw.index(b'  texts:\n')]
        candidate=prefix+b'  texts:\n'+''.join('  - '+json.dumps(row,ensure_ascii=False)+'\n' for row in updated).encode()
        final=documents(candidate.decode('utf-8-sig'))
        expected=json.loads(json.dumps(docs));expected[str(next(iter(docs)))]['MonoBehaviour']['texts']=updated
        assert json.loads(json.dumps(final))==expected
    for name in ('official-source.json',Path(__file__).relative_to(ROOT).as_posix(),'scripts/npc_travel_language.py','scripts/official_bundle_reader.py'):
        read(name)
    for path,digest in inputs.items():assert sha((ROOT/path).read_bytes())==digest,path
    output=dict(path=TARGET,previous_sha256=sha(raw),sha256=sha(candidate),meta_sha256=sha(meta))
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,format_changed=False,inputs=inputs,outputs=[output],
        panel_proof=dict(receipt=NATIVE,output=record),language_inputs=origins,changed_texts=changed,
        operation='Only the existing 884 complete-detail adapter is selected. Authenticate its committed snapshot, unchanged panel GUID/root, current validated complete native window, and every existing official Chinese key. Preserve ordered text rows and all references/schema; replace changed text content directly in the same format. Other controllers and payloads retain independent provenance; no unused keys or resource conversion.')
    (ROOT/TARGET).write_bytes(candidate)
    (ROOT/RECEIPT).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf-8')
    print('Bound current complete-detail adapter:',len(keys),'existing texts; changed:',len(changed),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    bind(parser.parse_args().work.resolve())
