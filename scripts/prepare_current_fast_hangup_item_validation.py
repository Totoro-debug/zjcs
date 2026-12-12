"""Prepare isolated native interaction validation of the current quantity item."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT
from prepare_current_fast_hangup_window_validation import CATALOG, FIXTURE, RULE_RECEIPT, RULES, sha
from stage_current_fast_hangup_item_prefab import HISTORY, TARGET
from install_current_fast_hangup_window_prefab import RECEIPT as WINDOW_RECEIPT

WINDOW = 'unity/Assets/Official/Home/UI/FastHangUp/FurnitureFastHangUpDialog.prefab'
ANCHOR = '        var slider=ActiveSlider();Require(slider.CurrentCount==DefaultFastItemUseCount'
ADDITION = '''        var slider=ActiveSlider();
        var countType=typeof(Zjcs.Official.HomeCountControlsUI.SetCountSlider);
        Require((string)countType.GetField("mCountFormatKey", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).GetValue(slider)=="ui_common_contrast_1" &&
            (string)countType.GetField("mZeroCountFormatKey", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).GetValue(slider)=="", "current serialized count formatting fields");
        Debug.Log("CURRENT_FAST_ITEM_FORMAT_FIELDS_PASSED");
        Require(slider.CurrentCount==DefaultFastItemUseCount'''


def derived_fixture():
    source=(ROOT/FIXTURE).read_text(encoding='utf8')
    assert source.count(ANCHOR)==1
    return source.replace(ANCHOR,ADDITION,1)


def prepare(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert (project/'ProjectSettings/ProjectVersion.txt').is_file()
    assert not (project/'Temp/UnityLockfile').exists()
    plan_path=work/'fast-hangup-item-plan.json';plan=json.loads(plan_path.read_bytes())
    staged=work/'fast-hangup-item-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(staged)==plan['output']['sha256']
    for path,digest in plan['inputs'].items():assert sha(ROOT/path)==digest,path
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,RULES,RULE_RECEIPT,CATALOG,FIXTURE,HISTORY,WINDOW,WINDOW_RECEIPT):assert path not in dirty and path+'.meta' not in dirty,path
    rule=json.loads((ROOT/RULE_RECEIPT).read_bytes());assert rule['manifest']==current_version() and rule['output']['sha256']==sha(ROOT/RULES)
    window=json.loads((ROOT/WINDOW_RECEIPT).read_bytes());assert window['manifest']==current_version() and window['output']['sha256']==sha(ROOT/WINDOW)
    for path in (RULES,CATALOG,WINDOW):assert sha(project/Path(path).relative_to('unity'))==sha(ROOT/path),path
    fixture=project/'Assets/HomeFastHangUpNativeValidation/HomeFastHangUpNativeValidation.cs'
    assert fixture.read_text('utf8')==(ROOT/FIXTURE).read_text('utf8')
    data=project/'Assets/HomeFastHangUpNativeValidation/fixture.json'
    assert json.loads(data.read_bytes())==json.loads((ROOT/HISTORY).read_bytes())
    target=project/Path(TARGET).relative_to('unity')
    assert sha(target)==plan['output']['previous_sha256'] and sha(Path(str(target)+'.meta'))==plan['output']['meta_sha256']
    # Preserve the successful preceding window validation before a fresh attempt.
    previous=work/'fast-hangup-window-validated';assert not previous.exists();previous.mkdir()
    for name in ('fast-hangup-unity-overlay.json','fast-hangup-unity.log','fast-hangup-unity-exit.json',
                 'fast-hangup-selection.png','fast-hangup-quantity.png','fast-hangup-closed.png'):
        shutil.move(str(work/name),str(previous/name))
    shutil.copy2(staged,target);fixture.write_text(derived_fixture(),encoding='utf8',newline='\n')
    proof=dict(project=str(project),plan_sha256=sha(plan_path),prefab_sha256=sha(target),
        fixture_sha256=sha(fixture),fixture_source_sha256=sha(ROOT/FIXTURE),fixture_data_sha256=sha(data),
        rules_sha256=sha(ROOT/RULES),rule_receipt_sha256=sha(ROOT/RULE_RECEIPT),catalog_sha256=sha(ROOT/CATALOG),
        window_sha256=sha(ROOT/WINDOW),window_receipt_sha256=sha(ROOT/WINDOW_RECEIPT))
    (work/'fast-hangup-unity-overlay.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared current native fast-hang-up item validation.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work)
