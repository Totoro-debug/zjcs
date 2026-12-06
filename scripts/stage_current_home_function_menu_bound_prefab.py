"""Stage the existing function menu's production SafeArea-bound counterpart."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from official_apk import ROOT

BASE='unity/Assets/Official/Home/UI/FunctionMenu/FunctionEntryDialog.prefab'
BOUND='unity/Assets/Official/Home/UI/FunctionMenu/FunctionEntryDialogBound.prefab'
OWNER='assets/reference/home-function-menu-owner-source-manifest.json'
OLD='unity/Assets/Game/Runtime/Official/WorldUI/WorldSafeArea.cs.meta'
NEW='unity/Assets/Game/Runtime/Official/HomeScreenUI/SafeArea.cs.meta'
def sha(value):return hashlib.sha256(value).hexdigest()
def stage(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    plan=json.loads((work/'home-function-menu-window-plan.json').read_bytes())
    assert plan['output']['path']==BASE and plan['format_changed'] and not plan['installed']
    owner=json.loads((ROOT/OWNER).read_bytes());assert owner['manifest']=='884_156692'
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    inputs={}
    def read(path):
        assert path not in dirty,path
        value=(ROOT/path).read_bytes();inputs[path]=sha(value);return value
    original=read(BASE);bound=read(BOUND);meta=read(BOUND+'.meta');read(OWNER)
    assert sha(original)==plan['output']['previous_sha256']
    assert sha(original) == owner['inputs'][BASE] and sha(bound)==owner['runtime'][BOUND]
    assert sha(meta)==owner['runtime'][BOUND+'.meta']
    old,new=(re.search(rb'(?m)^guid: ([0-9a-f]{32})',read(path)).group(1) for path in (OLD,NEW))
    normalized=lambda data:data.replace(b'\r\n',b'\n')
    assert normalized(original).count(old)==1 and normalized(original).replace(old,new)==normalized(bound)
    current=(work/'home-function-menu-window-candidate.prefab').read_bytes()
    assert sha(current)==plan['output']['sha256'] and current.count(old)==1
    target=current.replace(old,new)
    if b'\r\n' in bound:target=target.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
    result=work/'home-function-menu-bound-candidate.prefab';assert not result.exists();result.write_bytes(target)
    read('scripts/stage_current_home_function_menu_bound_prefab.py')
    receipt=dict(manifest='911_156995',inputs=inputs,source_candidate_sha256=sha(current),
        safe_area_source_guid=old.decode(),safe_area_bound_guid=new.decode(),
        output=dict(path=BOUND,previous_sha256=sha(bound),sha256=sha(target),meta_sha256=sha(meta)))
    (work/'home-function-menu-bound-plan.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Staged current function menu SafeArea binding; Unity validation required.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);stage(parser.parse_args().work)
