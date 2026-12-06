"""Prepare an isolated native stage-status popup and its existing dependencies."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules

ROOTS=('Assets/Game/Resources/Combat/OfficialBattleHudCatalog.asset',
 'Assets/Game/Resources/Combat/unit-bars-runtime.json','Assets/Game/Resources/Combat/unit-bars-runtime-source-manifest.json',
 'Assets/Game/Resources/Combat/battle-status-icons.json','Assets/Game/Resources/Map11/UI/WorldCanvas.prefab',
 'Assets/Game/Resources/World/Mainline/ScreenBlur.mat','Assets/Game/Resources/Home/OfflineHomeHudAssets.asset',
 'Assets/Official/Combat/StageStatusUI/Resources/Combat/StageStatusUI/texts.json',
 'Assets/Official/Combat/StageStatusUI/Resources/Combat/StageStatusUI/FightStageStatusDialog.prefab')
ASSEMBLIES=('Zjcs.Presentation.Combat','Zjcs.Official.BattleStageStatusUI','Zjcs.Offline.HomeHudUI')
MASK='Assets/Game/Runtime/Presentation/Combat/OfficialBattlePopupMask.cs'
VIEW='Assets/Game/Runtime/Presentation/Combat/OfficialBattleStageStatusDialogView.cs'
def sha(value):return hashlib.sha256(value).hexdigest()
def prepare(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=json.loads((work/'battle-stage-status-dialog-plan.json').read_bytes())
    stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',ASSEMBLIES)
    # Replace only screenshot capture in the private test process. All mask
    # behavior, the source code in the main project, and real input stay intact.
    mask=project/MASK;before=mask.read_bytes();data=before.replace(b'yield return new WaitForEndOfFrame();',b'yield return null;')
    assert data!=before and data.count(b'ScreenCapture.CaptureScreenshotIntoRenderTexture(capture);')==1
    data=data.replace(b'ScreenCapture.CaptureScreenshotIntoRenderTexture(capture);',b'Graphics.Blit(Camera.main.targetTexture, capture);')
    mask.write_bytes(data)
    assert b'view.bindings.manifest != "911_156995"' in (project/VIEW).read_bytes()
    index={}
    for line in (work/'current-guid-index-recovered.txt').read_text(encoding='utf8').splitlines():
        match=re.match(r'(.+\.meta):guid: ([0-9a-f]{32})$',line)
        if match:index[match.group(2)]=Path(match.group(1)[:-5])
    inputs={};external=set();pending=[Path(x) for x in ROOTS];seen=set()
    while pending:
        path=pending.pop()
        if path in seen:continue
        seen.add(path);source=ROOT/'unity'/path
        if not source.is_file():raise FileNotFoundError(source)
        name='unity/'+path.as_posix()
        # The shared world canvas may be edited by another session. Stage its
        # committed snapshot; its mask dependencies are traversed from that data.
        raw=(subprocess.check_output(['git','show','HEAD:'+name],cwd=ROOT)
             if path.as_posix()=='Assets/Game/Resources/Map11/UI/WorldCanvas.prefab' else source.read_bytes())
        inputs[name]=sha(raw)
        data=raw
        if 'unity/'+path.as_posix()==plan['output']['path']:
            data=(work/'battle-stage-status-dialog-candidate.prefab').read_bytes();assert sha(data)==plan['output']['sha256']
        dest=project/path;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
        meta=Path(str(path)+'.meta')
        if (ROOT/'unity'/meta).is_file() and meta not in seen:pending.append(meta)
        if path.suffix.lower() in ('.asset','.prefab','.mat','.controller','.anim','.playable'):
            for key in re.findall(rb'\bguid:\s*([0-9a-f]{32})',data):
                token=key.decode()
                if token in index and (ROOT/'unity'/index[token]).is_file():pending.append(index[token])
                elif not token.startswith('0000000000000000'):external.add(token)
    folder=project/'Assets/CurrentStageStatusDialogValidation';folder.mkdir(exist_ok=True)
    fixture=(ROOT/'scripts/fixtures/current_battle_stage_status_dialog_validation.cs').read_bytes()
    (folder/'CurrentStageStatusDialogValidation.cs').write_bytes(fixture)
    refs=['Unity.ugui','UnityEngine.UI','Unity.TextMeshPro',*ASSEMBLIES,'Zjcs.Official.WorldUI','Zjcs.Combat.Official','Zjcs.Official.ProfessionUI']
    (folder/'Zjcs.CurrentStageStatusDialogValidation.asmdef').write_text(json.dumps(dict(name='Zjcs.CurrentStageStatusDialogValidation',references=refs,includePlatforms=['Editor']),indent=2)+'\n',encoding='utf8',newline='\n')
    record=dict(inputs=inputs,external_guids=sorted(external),fixture_sha256=sha(fixture),
        original_mask_sha256=sha(before),test_mask_sha256=sha(mask.read_bytes()),
        view_sha256=sha((project/VIEW).read_bytes()),candidate_sha256=plan['output']['sha256'])
    (work/'battle-stage-status-dialog-overlay.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared actual stage-status dialog with process-owned screenshot capture.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work)
