"""Install the current fast-hang-up item after native Unity validation."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from prepare_current_fast_hangup_item_validation import (CATALOG, FIXTURE, RULE_RECEIPT, RULES,
    WINDOW, WINDOW_RECEIPT, derived_fixture)
from stage_current_fast_hangup_item_prefab import HISTORY, TARGET

RECEIPT='assets/reference/current-home-fast-hangup-item-prefab-source-manifest.json'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    plan_path=work/'fast-hangup-item-plan.json';plan=load(plan_path);candidate=work/'fast-hangup-item-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate)==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha(ROOT/path)==digest,path
    assert sha(ROOT/TARGET)==plan['output']['previous_sha256'] and sha(ROOT/(TARGET+'.meta'))==plan['output']['meta_sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,RULES,RULE_RECEIPT,CATALOG,FIXTURE,HISTORY,WINDOW,WINDOW_RECEIPT):assert path not in dirty and path+'.meta' not in dirty,path
    proof=load(work/'fast-hangup-unity-overlay.json');project=work/'focused-unity'
    assert Path(proof['project']).resolve()==project and proof['plan_sha256']==sha(plan_path)
    assert proof['prefab_sha256']==sha(candidate)==sha(project/Path(TARGET).relative_to('unity'))
    fixture=project/'Assets/HomeFastHangUpNativeValidation/HomeFastHangUpNativeValidation.cs'
    data=project/'Assets/HomeFastHangUpNativeValidation/fixture.json'
    assert proof['fixture_sha256']==sha(fixture) and fixture.read_text('utf8')==derived_fixture()
    assert proof['fixture_source_sha256']==sha(ROOT/FIXTURE)
    assert proof['fixture_data_sha256']==sha(data) and json.loads(data.read_bytes())==json.loads((ROOT/HISTORY).read_bytes())
    assert proof['rules_sha256']==sha(ROOT/RULES)==sha(project/Path(RULES).relative_to('unity'))
    assert proof['rule_receipt_sha256']==sha(ROOT/RULE_RECEIPT)
    assert proof['catalog_sha256']==sha(ROOT/CATALOG)==sha(project/Path(CATALOG).relative_to('unity'))
    assert proof['window_sha256']==sha(ROOT/WINDOW)==sha(project/Path(WINDOW).relative_to('unity'))
    assert proof['window_receipt_sha256']==sha(ROOT/WINDOW_RECEIPT)
    assert sha(project/(str(Path(TARGET).relative_to('unity'))+'.meta'))==plan['output']['meta_sha256']
    runtime={}
    for directory in ('Assets/Game/Runtime/Official/HomeFastHangUpUI','Assets/Game/Runtime/Official/HomeHangUpWindowsUI',
        'Assets/Game/Runtime/Official/HomeHangUpTips','Assets/Game/Runtime/Official/HomeCountControlsUI',
        'Assets/Game/Runtime/Official/HomeScreenUI','Assets/Game/Runtime/Official/HomeSceneUiControls',
        'Assets/Game/Runtime/Official/HomeUI','Assets/Game/Runtime/Offline/HomeCurrencyUI'):
        for staged in (project/directory).rglob('*.cs'):
            path='unity/'+staged.relative_to(project).as_posix()
            current=(ROOT/path).read_bytes() if path not in dirty else subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT)
            assert staged.read_bytes().replace(b'\r\n',b'\n')==current.replace(b'\r\n',b'\n'),path
            runtime[path]=hashlib.sha256(current).hexdigest()
    assert runtime
    result=load(work/'fast-hangup-unity-exit.json');assert result['exit_code']==0 and Path(result['project']).resolve()==project
    log=(work/'fast-hangup-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'HOME_FAST_HANGUP_NATIVE_PASSED' in log and 'CURRENT_FAST_ITEM_FORMAT_FIELDS_PASSED' in log
    assert 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'fast-hangup-item-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==3
    for path,digest in visual['screenshots'].items():
        picture=Path(path);assert picture.parent==work and sha(picture)==digest
    tools=('scripts/stage_current_fast_hangup_item_prefab.py','scripts/prepare_current_fast_hangup_item_validation.py',
        'scripts/test_current_884_home_fast_hangup_unity.ps1','scripts/run_on_validation_desktop.py',
        'scripts/install_current_fast_hangup_item_prefab.py',FIXTURE)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='Serialized quantity format fields, native item selection, quantity controls, preview, confirmations, input, result presentation and lifecycle.',
        limits='Requests, rewards and confirmations use controlled ports; production profile and Windows Player are separate.',
        fixture_sha256=sha(fixture),rule_receipt=RULE_RECEIPT,rule_receipt_sha256=sha(ROOT/RULE_RECEIPT),
        runtime_inputs=runtime,tools={name:sha(ROOT/name) for name in tools})
    backup=work/'fast-hangup-item-original.prefab';assert not backup.exists();backup.write_bytes((ROOT/TARGET).read_bytes())
    assert sha(backup)==plan['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current fast-hang-up item prefab.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
