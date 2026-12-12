"""Install the current fast-hang-up progress window after native Play Mode checks."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from stage_current_fast_hangup_progress_prefab import HISTORY, TARGET
from validation_assemblies import resolve_runtime_modules

RECEIPT='assets/reference/current-home-fast-hangup-progress-prefab-source-manifest.json'
FIXTURE='scripts/fixtures/home_fast_hangup_progress_validation.cs'
ROOTS=(
    'Assets/Game/Resources/Home/OfficialHomeFastHangUpProgressAssetCatalog.asset',
    'Assets/Game/Resources/Home/OfficialHomeFastHangUpAssetCatalog.asset',
    'Assets/Game/Resources/Home/OfflineHomeHudAssets.asset',
    'Assets/Official/Partners/Appearance/Resources/Partners/appearance-resources.asset',
    'Assets/Game/Resources/Partners/OfficialPartnerPlayerPortraitResources.asset',
    'Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/appearance-tables.json',
    'Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/skin-defaults.json',
    'Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/AppearanceAnimNameCombineRule.asset',
    'Assets/Official/Partners/Appearance/Resources/Partners/appearance-asset-manager-config.asset',
    'Assets/Official/DailyChallenges/UI/Rank/Resources/DailyChallenges/Rank/PartAssets.asset',
    'Assets/Official/Character/character-progression.json','Assets/Official/Character/item-time-limits.json',
    'Assets/Official/CharacterCreation/wardrobe.json','Assets/Official/CharacterCreation/wardrobe-rules.json',
    'Assets/Official/Character/character-overview.json')
ASSEMBLIES=('Zjcs.Offline.HomeFastHangUpProgressUI','Zjcs.Official.HomeFastHangUpProgressUI',
    'Zjcs.Official.CombatAppearance','Zjcs.Offline.Progression','Zjcs.Offline.State',
    'Zjcs.Offline.HomeHudUI','Zjcs.Offline.PartnersUI','Zjcs.Offline.ProfessionUI')


def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=load(work/'fast-hangup-progress-plan.json');candidate=work/'fast-hangup-progress-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate.read_bytes())==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    assert sha((ROOT/TARGET).read_bytes())==plan['output']['previous_sha256']
    assert sha((ROOT/(TARGET+'.meta')).read_bytes())==plan['output']['meta_sha256']
    assert sha((project/Path(TARGET).relative_to('unity')).read_bytes())==plan['output']['sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,HISTORY,FIXTURE):assert path not in dirty and path+'.meta' not in dirty,path
    test=project/'Assets/CurrentFastHangUpProgressValidation/HomeFastHangUpProgressValidation.cs'
    assert test.read_bytes()==(ROOT/FIXTURE).read_bytes()
    result=load(work/'fast-hangup-progress-unity-exit.json')
    assert result['exit_code']==0 and Path(result['project']).resolve()==project
    assert load(work/'progress-result.json')['success']
    log=(work/'fast-hangup-progress-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'HOME_FAST_HANGUP_PROGRESS_PASSED:' in log and 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'fast-hangup-progress-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==2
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
            strip=lambda data:re.sub(rb'(?m)^  _typelessdata: [0-9a-f]+$',b'  _typelessdata: <dynamic>',data.replace(b'\r\n',b'\n'))
            assert strip(actual)==strip(original),str(path)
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
    textures={};folder=Path('Assets/Official/Partners/Appearance/HighTextures/Resources/Partners/HighTexturePayloads')
    for staged in (project/folder).glob('*.asset'):
        for path in (staged.relative_to(project),Path(str(staged.relative_to(project))+'.meta')):
            original=committed(path);assert (project/path).read_bytes()==original,str(path)
            textures['unity/'+path.as_posix()]=sha(original)
    assert len(textures)>=44
    root=ROOT/'unity/Assets/Game/Runtime';modules,selected,external_assemblies=resolve_runtime_modules(root,ASSEMBLIES)
    tracked=set(subprocess.check_output(['git','ls-files','-z','--','unity/Assets/Game/Runtime'],cwd=ROOT).decode().split('\0'))
    runtime={}
    for assembly in selected:
        folder=modules[assembly].parent
        for src in folder.rglob('*.cs'):
            parent=src.parent
            while parent!=folder and not list(parent.glob('*.asmdef')) and not list(parent.glob('*.asmref')):parent=parent.parent
            if parent!=folder:continue
            name=src.relative_to(ROOT).as_posix();assert name in tracked,name
            path=Path(name).relative_to('unity');original=committed(path);actual=(project/path).read_bytes()
            assert actual.replace(b'\r\n',b'\n')==original.replace(b'\r\n',b'\n'),name
            runtime[name]=sha(original)
    assert len(runtime)>1000 and len(inputs)>100
    tools=('scripts/stage_current_fast_hangup_progress_prefab.py','scripts/test_current_fast_hangup_progress_unity.ps1',
        'scripts/run_on_validation_desktop.py','scripts/install_current_fast_hangup_progress_prefab.py',FIXTURE)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='Original ordered reward filtering, actual male and female saved appearance, sleeping and bubble animation, reward sprites, close callback and resource disposal.',
        limits='Unlocks, reward lookup and window ownership use controlled ports; production transactions and Windows Player remain separate.',
        fixture_sha256=sha(test.read_bytes()),asset_inputs=inputs,dynamic_texture_inputs=textures,dynamic_font_atlases=dynamic,
        unmapped_external_guids=sorted(external),external_assemblies=sorted(external_assemblies),runtime_inputs=runtime,
        tools={name:sha((ROOT/name).read_bytes()) for name in tools})
    backup=work/'fast-hangup-progress-original.prefab';assert not backup.exists();backup.write_bytes((ROOT/TARGET).read_bytes())
    assert sha(backup.read_bytes())==plan['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current fast-hang-up progress window.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
