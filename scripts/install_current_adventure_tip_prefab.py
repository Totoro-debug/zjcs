"""Install the current adventure tooltip after its native Unity validation."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from prepare_current_adventure_tip_validation import CATALOG, FIXTURE, FONT, HOST
from stage_current_adventure_tip_prefab import HISTORY, TARGET

RECEIPT='assets/reference/current-partner-adventure-tip-prefab-source-manifest.json'
ATLAS='unity/Assets/Official/Partners/UI/Card/Converted/ac573a40fda4c096.asset'
SOUND='Assets/Game/Runtime/Offline/PartnersUI/OfflinePartnerUiSoundScope.cs'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def load(path): return json.loads(path.read_text(encoding='utf-8-sig'))


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    plan_path=work/'adventure-tip-plan.json';plan=load(plan_path);candidate=work/'adventure-tip-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate)==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha(ROOT/path)==digest,path
    assert sha(ROOT/TARGET)==plan['output']['previous_sha256'] and sha(ROOT/(TARGET+'.meta'))==plan['output']['meta_sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    assert TARGET not in dirty and TARGET+'.meta' not in dirty
    validation=load(work/'adventure-tip-validation-inputs.json');project=work/'focused-unity'
    assert Path(validation['project']).resolve()==project and validation['plan_sha256']==sha(plan_path)
    assert validation['fixture_sha256']==sha(ROOT/FIXTURE) and validation['host_sha256']==sha(ROOT/HOST)
    editor=project/'Assets/Editor/PartnerAdventureTipValidation'
    fixture=editor/'PartnerAdventureTipRenderValidation.cs'
    assert sha(fixture)==validation['staged_fixture_sha256']
    assert fixture.read_text('utf8')==(ROOT/FIXTURE).read_text('utf8')
    assert sha(editor/'PartnerPanelHostValidation.cs')==validation['generated_helper_sha256']
    assembly=load(editor/'PartnerAdventureTipValidation.asmdef')
    assert assembly['name']=='PartnerAdventureTipValidation' and 'Zjcs.Official.PartnerDetailUI' in assembly['references']
    assert sha(project/'Assets/Editor/FZY4K.ttf')==validation['font_sha256']==sha(ROOT/'unity'/FONT)
    assert validation['copied']['unity/'+CATALOG]==sha(project/CATALOG)
    assert validation['copied'][TARGET]==plan['output']['sha256']
    for path,digest in validation['copied'].items():
        staged=project/Path(path).relative_to('unity')
        if path==ATLAS:
            assert 'FZY4K SDF - dynamic Atlas' in staged.read_text('utf8')
        else: assert sha(staged)==digest,path
        if path==TARGET:continue
        if path in dirty:
            raw=subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT)
            assert hashlib.sha256(raw).hexdigest()==digest,path
        else:assert sha(ROOT/path)==digest,path
    assert sha(project/Path(TARGET).relative_to('unity'))==sha(candidate)
    runtime={};ignore=[]
    for directory in ('Assets/Game/Runtime/Official/PartnersUI/Detail','Assets/Game/Runtime/Offline/PartnersUI',
                      'Assets/Game/Runtime/Official/WorldUI','Assets/Game/Runtime/Official/ProfessionUI'):
        for staged in (project/directory).rglob('*.cs'):
            relative=staged.relative_to(project).as_posix();path='unity/'+relative
            current=(ROOT/path).read_bytes()
            if path in dirty:current=subprocess.check_output(['git','show','HEAD:'+path],cwd=ROOT)
            if staged.read_bytes().replace(b'\r\n',b'\n')!=current.replace(b'\r\n',b'\n'):
                assert relative==SOUND and 'OfflinePartnerUiSoundScope' not in fixture.read_text('utf8')
                ignore.append(relative);continue
            runtime[path]=hashlib.sha256(current).hexdigest()
    assert len(runtime)>0 and len(ignore)<=1
    result=load(work/'adventure-tip-unity-exit.json')
    assert result['exit_code']==0 and Path(result['project']).resolve()==project
    log=(work/'adventure-tip-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'PARTNER_ADVENTURE_TIP_RENDER_OK' in log and 'Verified original adventure icon branches: 18; presentation sprites: 118' in log
    assert 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'adventure-tip-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==3
    for path,digest in visual['screenshots'].items():
        picture=Path(path);assert picture.parent==work and sha(picture)==digest
    tools=('scripts/stage_current_adventure_tip_prefab.py','scripts/prepare_current_adventure_tip_validation.py',
        'scripts/test_current_adventure_tip_unity.ps1','scripts/run_on_validation_desktop.py',
        'scripts/install_current_adventure_tip_prefab.py',FIXTURE,HOST)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='All original adventure tooltip icon branches, localized text, screen-edge placement, pointer closure and resource lifetime; actual rendered captures inspected.',
        limits='Production home integration and Windows Player are separate.',
        runtime_inputs=runtime,fixture_sha256=sha(fixture),tools={name:sha(ROOT/name) for name in tools})
    backup=work/'adventure-tip-original.prefab';assert not backup.exists();backup.write_bytes((ROOT/TARGET).read_bytes())
    assert sha(backup)==plan['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current adventure tooltip prefab.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
