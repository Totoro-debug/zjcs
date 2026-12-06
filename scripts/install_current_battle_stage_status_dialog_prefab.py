"""Install the current battle stage-status dialog after native interaction and lifecycle checks."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from prepare_current_partner_native import documents
from stage_current_battle_stage_status_dialog_prefab import HISTORY, TARGET
from validation_assemblies import resolve_runtime_modules
from prepare_current_battle_stage_status_dialog_validation import ROOTS, ASSEMBLIES, MASK, VIEW

RECEIPT='assets/reference/battle-hud/current-stage-status-dialog-prefab-source-manifest.json'
FIXTURE='scripts/fixtures/current_battle_stage_status_dialog_validation.cs'



def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=load(work/'battle-stage-status-dialog-plan.json');candidate=work/'battle-stage-status-dialog-candidate.prefab'
    assert plan['manifest']=='911_156995' and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate.read_bytes())==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    assert sha((ROOT/TARGET).read_bytes())==plan['output']['previous_sha256']
    assert sha((ROOT/(TARGET+'.meta')).read_bytes())==plan['output']['meta_sha256']
    assert sha((project/Path(TARGET).relative_to('unity')).read_bytes())==plan['output']['sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,HISTORY,FIXTURE):assert path not in dirty and path+'.meta' not in dirty,path
    view_path='unity/'+VIEW
    old_view=subprocess.check_output(['git','show','HEAD:'+view_path],cwd=ROOT).replace(b'\r\n',b'\n')
    new_view=(ROOT/view_path).read_bytes().replace(b'\r\n',b'\n')
    old_check=b'view.bindings.manifest != "884_156692"'
    assert old_view.count(old_check)==1 and new_view==old_view.replace(old_check,b'view.bindings.manifest != "911_156995"')
    assert (project/VIEW).read_bytes().replace(b'\r\n',b'\n')==new_view
    original_mask=(ROOT/'unity'/MASK).read_bytes().replace(b'\r\n',b'\n')
    adapted=original_mask.replace(b'yield return new WaitForEndOfFrame();',b'yield return null;')
    assert adapted!=original_mask and adapted.count(b'ScreenCapture.CaptureScreenshotIntoRenderTexture(capture);')==1
    adapted=adapted.replace(b'ScreenCapture.CaptureScreenshotIntoRenderTexture(capture);',b'Graphics.Blit(Camera.main.targetTexture, capture);')
    assert (project/MASK).read_bytes().replace(b'\r\n',b'\n')==adapted
    overlay=load(work/'battle-stage-status-dialog-overlay.json')
    assert overlay['view_sha256']==sha((project/VIEW).read_bytes()) and overlay['test_mask_sha256']==sha((project/MASK).read_bytes())
    test=project/'Assets/CurrentStageStatusDialogValidation/CurrentStageStatusDialogValidation.cs'
    assert test.read_bytes()==(ROOT/FIXTURE).read_bytes() and overlay['fixture_sha256']==sha(test.read_bytes())
    result=load(work/'battle-stage-status-dialog-unity-exit.json')
    assert result['exit_code']==0 and Path(result['project']).resolve()==project
    log=(work/'battle-stage-status-dialog-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'CURRENT_STAGE_STATUS_DIALOG_PASSED:' in log and 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'battle-stage-status-dialog-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==4
    for path,digest in visual['screenshots'].items():
        path=Path(path);assert path.parent==work and sha(path.read_bytes())==digest
    index={}
    for line in (work/'current-guid-index-recovered.txt').read_text(encoding='utf8').splitlines():
        match=re.match(r'(.+\.meta):guid: ([0-9a-f]{32})$',line)
        if match:
            path=Path(match.group(1)[:-5])
            if (ROOT/'unity'/path).is_file():index[match.group(2)]=path
    def committed(path):
        name='unity/'+path.as_posix()
        return subprocess.check_output(['git','show','HEAD:'+name],cwd=ROOT) if name in dirty else (ROOT/name).read_bytes()
    pending=[Path(x) for x in ROOTS];seen=set();inputs={};external=set();dynamic=[]
    while pending:
        path=pending.pop()
        if path in seen:continue
        seen.add(path);src=ROOT/'unity'/path;staged=project/path
        assert src.is_file() and staged.is_file(),str(path)
        original=committed(path);actual=staged.read_bytes()
        if 'unity/'+path.as_posix()==TARGET:assert sha(actual)==plan['output']['sha256']
        elif b'm_Name: FZY4K SDF - dynamic Atlas' in original:
            def without_dynamic_pixels(data):
                value=documents(data.decode('utf-8-sig'))
                for record in value.values():
                    for fields in record.values():
                        if isinstance(fields,dict):fields.pop('_typelessdata',None)
                def normalized(item):
                    if item is None:return ''
                    if isinstance(item,dict):return {key:normalized(val) for key,val in item.items()}
                    if isinstance(item,list):return [normalized(val) for val in item]
                    return item
                return normalized(value)
            assert without_dynamic_pixels(actual)==without_dynamic_pixels(original),str(path)
            dynamic.append(dict(path='unity/'+path.as_posix(),initial_sha256=sha(original),after_play_sha256=sha(actual)))
        elif path.as_posix()=='Assets/Game/Resources/Combat/FZY4K-Dynamic.asset':
            before,after=(documents(data.decode('utf-8-sig')) for data in (original,actual))
            old_font=before[11400000]['MonoBehaviour'];new_font=after[11400000]['MonoBehaviour']
            for key in ('m_GlyphTable','m_CharacterTable','m_UsedGlyphRects'):
                old_rows=old_font.pop(key);new_rows=new_font.pop(key)
                assert new_rows[:len(old_rows)]==old_rows,(path,key)
            old_font.pop('m_FreeGlyphRects');new_font.pop('m_FreeGlyphRects')
            for record in (before,after):
                for entry in record.values():
                    for fields in entry.values():
                        if isinstance(fields,dict):fields.pop('_typelessdata',None)
            assert before==after,str(path)
            dynamic.append(dict(path='unity/'+path.as_posix(),initial_sha256=sha(original),after_play_sha256=sha(actual)))
        else:assert actual.replace(b'\r\n',b'\n')==original.replace(b'\r\n',b'\n'),str(path)
        inputs['unity/'+path.as_posix()]=sha(original)
        meta=Path(str(path)+'.meta')
        if (ROOT/'unity'/meta).is_file() and meta not in seen:pending.append(meta)
        if path.suffix.lower() in ('.asset','.prefab','.mat','.controller','.anim','.playable'):
            for token in re.findall(rb'\bguid:\s*([0-9a-f]{32})',original):
                token=token.decode()
                if token in index:pending.append(index[token])
                elif not token.startswith('0000000000000000'):external.add(token)
    root=ROOT/'unity/Assets/Game/Runtime';modules,selected,external_assemblies=resolve_runtime_modules(root,ASSEMBLIES)
    tracked=set(subprocess.check_output(['git','ls-files','-z','--','unity/Assets/Game/Runtime'],cwd=ROOT).decode().split('\0'))
    runtime={};support_differences={};uncommitted_support={}
    for assembly in selected:
        folder=modules[assembly].parent;staged_folder=project/folder.relative_to(ROOT/'unity')
        for staged in staged_folder.rglob('*.cs'):
            src=ROOT/'unity'/staged.relative_to(project);parent=src.parent
            while parent!=folder and not list(parent.glob('*.asmdef')) and not list(parent.glob('*.asmref')):parent=parent.parent
            if parent!=folder:continue
            name=src.relative_to(ROOT).as_posix()
            assert name in tracked, ('Uncommitted runtime input',name)
            original=committed(staged.relative_to(project));actual=staged.read_bytes()
            if name==view_path:
                assert actual.replace(b'\r\n',b'\n')==new_view
            elif name=='unity/'+MASK:
                assert actual.replace(b'\r\n',b'\n')==adapted
            elif actual.replace(b'\r\n',b'\n')!=original.replace(b'\r\n',b'\n'):
                # This test opens the presentation directly and never executes a battle.
                assert name=='unity/Assets/Game/Runtime/Official/Combat/FightBattleExecutor.cs',name
                support_differences[name]=dict(tested_sha256=sha(actual),current_sha256=sha(original))
            runtime[name]=sha(actual)
    assert len(runtime)>100 and len(inputs)>100
    tools=('scripts/stage_current_battle_stage_status_dialog_prefab.py',
        'scripts/prepare_current_battle_stage_status_dialog_validation.py',
        'scripts/test_current_battle_stage_status_dialog_unity.ps1',
        'scripts/run_on_validation_desktop.py','scripts/install_current_battle_stage_status_dialog_prefab.py',FIXTURE)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='Actual stage-status dialog using current text catalog, virtual rows, wheel input, live scale descriptions and mask-close animation.',
        limits='The popup mask uses the test camera render target instead of screen capture; full battle HUD, actual battle state and Windows Player remain separate.',
        version_check_fix=dict(path=view_path,sha256=sha((ROOT/view_path).read_bytes()),previous_sha256=sha(old_view)),
        test_capture_adapter=dict(path='unity/'+MASK,original_sha256=sha(original_mask),tested_sha256=sha(adapted)),
        fixture_sha256=sha(test.read_bytes()),asset_inputs=inputs,dynamic_font_atlases=dynamic,
        unmapped_external_guids=sorted(external),external_assemblies=sorted(external_assemblies),runtime_inputs=runtime,
        unrelated_support_code_differences=support_differences,uncommitted_support_code=uncommitted_support,
        tools={name:sha((ROOT/name).read_bytes()) for name in tools})
    backup=work/'battle-stage-status-dialog-original.prefab';assert not backup.exists();backup.write_bytes((ROOT/TARGET).read_bytes())
    assert sha(backup.read_bytes())==plan['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current home battle stage-status dialog.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
