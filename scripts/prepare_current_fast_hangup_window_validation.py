"""Overlay the staged fast-hang-up prefab into the existing focused Unity fixture."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT
from stage_current_fast_hangup_window_prefab import HISTORY, TARGET

FIXTURE='scripts/fixtures/home_fast_hangup_native_validation.cs'
RULES='unity/Assets/Official/Home/UI/FastHangUp/home-fast-hangup-rules.json'
RULE_RECEIPT='assets/reference/home-fast-hangup-current-rules-source-manifest.json'
CATALOG='unity/Assets/Game/Resources/Home/OfficialHomeFastHangUpAssetCatalog.asset'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert (project/'ProjectSettings/ProjectVersion.txt').is_file()
    assert not (project/'Temp/UnityLockfile').exists()
    plan_path=work/'fast-hangup-window-plan.json';plan=json.loads(plan_path.read_bytes())
    staged=work/'fast-hangup-window-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(staged)==plan['output']['sha256']
    for path,digest in plan['inputs'].items():assert sha(ROOT/path)==digest,path
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,RULES,RULE_RECEIPT,CATALOG,FIXTURE,HISTORY):assert path not in dirty and path+'.meta' not in dirty,path
    rule_proof=json.loads((ROOT/RULE_RECEIPT).read_bytes())
    assert rule_proof['manifest']==current_version() and rule_proof['output']['sha256']==sha(ROOT/RULES)
    for path in (RULES,CATALOG):assert sha(project/Path(path).relative_to('unity'))==sha(ROOT/path),path
    fixture=project/'Assets/HomeFastHangUpNativeValidation/HomeFastHangUpNativeValidation.cs'
    assert fixture.read_text('utf8')==(ROOT/FIXTURE).read_text('utf8')
    fixture_data=project/'Assets/HomeFastHangUpNativeValidation/fixture.json'
    assert json.loads(fixture_data.read_bytes())==json.loads((ROOT/HISTORY).read_bytes())
    target=project/Path(TARGET).relative_to('unity')
    assert sha(target)==plan['output']['previous_sha256'] and sha(Path(str(target)+'.meta'))==plan['output']['meta_sha256']
    shutil.copy2(staged,target)
    proof=dict(project=str(project),plan_sha256=sha(plan_path),prefab_sha256=sha(target),
        fixture_sha256=sha(fixture),fixture_data_sha256=sha(fixture_data),
        rules_sha256=sha(ROOT/RULES),rule_receipt_sha256=sha(ROOT/RULE_RECEIPT),catalog_sha256=sha(ROOT/CATALOG),
        scope='Original selection, native quantity controls, preview, input, confirmations and result lifecycle; controlled request and reward ports.')
    (work/'fast-hangup-unity-overlay.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared current fast-hang-up prefab for native Unity validation.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work)
