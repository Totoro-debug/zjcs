"""Install the current bed window after native interaction and lifecycle checks."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from stage_current_home_bed_window_prefab import HISTORY, TARGET
from validation_assemblies import resolve_runtime_modules

RECEIPT='assets/reference/current-home-bed-window-prefab-source-manifest.json'
FIXTURE='scripts/fixtures/home_hangup_windows_native_validation.cs'
FIX='unity/Assets/Game/Runtime/Official/HomeHangUpWindowsUI/OutputAdditionDetailButton.cs'
ROOTS=('Assets/Game/Resources/Home/OfficialHomeHangUpWindowAssetCatalog.asset',
    'Assets/Game/Resources/Home/OfficialHomeRepairAssetCatalog.asset',
    'Assets/Game/Resources/Home/OfflineHomeHudAssets.asset',
    'Assets/Game/Resources/Partners/OfficialPartnerFriendshipWindowAssetCatalog.asset',
    'Assets/Official/Partners/partner-property-ui.json')
ASSEMBLIES=('Zjcs.Official.HomeHangUpTips','Zjcs.Official.HomeHangUpWindowsUI',
    'Zjcs.Official.HomeSceneUiControls','Zjcs.Official.HomeScreenUI','Zjcs.Official.HomeUI',
    'Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Offline.HomeHudUI',
    'Zjcs.Offline.PartnersUI','Zjcs.Offline.ProfessionUI','Zjcs.Presentation.World')


def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=load(work/'home-bed-window-plan.json');candidate=work/'home-bed-window-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate.read_bytes())==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    assert sha((ROOT/TARGET).read_bytes())==plan['output']['previous_sha256']
    assert sha((ROOT/(TARGET+'.meta')).read_bytes())==plan['output']['meta_sha256']
    assert sha((project/Path(TARGET).relative_to('unity')).read_bytes())==plan['output']['sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,HISTORY,FIXTURE):assert path not in dirty and path+'.meta' not in dirty,path
    old_code=subprocess.check_output(['git','show','HEAD:'+FIX],cwd=ROOT).replace(b'\r\n',b'\n')
    code=(ROOT/FIX).read_bytes().replace(b'\r\n',b'\n')
    line=b'\t\tServices.Player.OnAddOutputAdditionData += OnNewDay;'
    assert old_code.count(line)==1 and code==old_code.replace(line,b'\t\tServices.Player.OnAddOutputAdditionData -= OnNewDay;\n'+line,1)
    source=OfficialSource();official=source.prepared_path/'official-code/client-source/OutputAdditionDetailButton.cs'
    official_proof=source.verify_code_files([official])
    assert b'mDisposableBag.Dispose()' in official.read_bytes()
    test=project/'Assets/HomeHangUpWindowsNativeValidation/HomeHangUpWindowsNativeValidation.cs'
    assert test.read_bytes()==(ROOT/FIXTURE).read_bytes()
    assert load(project/'Assets/HomeHangUpWindowsNativeValidation/fixture.json')==load(ROOT/HISTORY)
    result=load(work/'home-bed-window-unity-exit.json')
    assert result['exit_code']==0 and Path(result['project']).resolve()==project
    log=(work/'home-bed-window-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'HOME_HANGUP_WINDOWS_NATIVE_PASSED:' in log and 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'home-bed-window-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==4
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
        if name==FIX:return (ROOT/FIX).read_bytes()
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
            if name not in tracked:
                # This unrelated equipment type is required to compile the
                # existing support assembly, but the bed fixture never uses it.
                assert name=='unity/Assets/Game/Runtime/Official/EquipmentUI/EquipmentIconAssets.cs',name
                snapshot=work/'bed-disabled-uncommitted-support/EquipmentIconAssets.cs'
                assert staged.read_bytes()==snapshot.read_bytes()
                uncommitted_support[name]=sha(staged.read_bytes())
                continue
            original=committed(staged.relative_to(project));actual=staged.read_bytes()
            if actual.replace(b'\r\n',b'\n')!=original.replace(b'\r\n',b'\n'):
                # The isolated blur assembly also compiles unrelated map and
                # battle presenters. Its only exercised method is the unchanged
                # OfficialDungeonPopupMask.Blur; preserve the tested snapshots.
                assert name.startswith(('unity/Assets/Game/Runtime/Presentation/World/',
                    'unity/Assets/Game/Runtime/Presentation/Combat/',
                    'unity/Assets/Game/Runtime/Offline/World/MainlineStoryPlayables/')),name
                assert not name.endswith('/OfficialDungeonPopupMask.cs'),name
                support_differences[name]=dict(tested_sha256=sha(actual),current_sha256=sha(original))
            runtime[name]=sha(actual)
    assert FIX in runtime and len(runtime)>100 and len(inputs)>100
    tools=('scripts/stage_current_home_bed_window_prefab.py','scripts/test_current_home_bed_window_unity.ps1',
        'scripts/run_on_validation_desktop.py','scripts/install_current_home_bed_window_prefab.py',FIXTURE)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='Original bed window, simulated collect, foldouts and quick receive, reward order, failure rollback, confirmation priority, timer, popup clips and subscription disposal.',
        limits='Player, transactions, property values, secondary windows and tip owners use controlled ports; production binding and Windows Player remain separate.',
        adapter_fix=dict(path=FIX,sha256=sha((ROOT/FIX).read_bytes()),official_source=official_proof,
            reason='Keep the local addition-change listener single when initialization and enable both fire; release it on disable.'),
        fixture_sha256=sha(test.read_bytes()),asset_inputs=inputs,dynamic_font_atlases=dynamic,
        unmapped_external_guids=sorted(external),external_assemblies=sorted(external_assemblies),runtime_inputs=runtime,
        unrelated_support_code_differences=support_differences,uncommitted_support_code=uncommitted_support,
        tools={name:sha((ROOT/name).read_bytes()) for name in tools})
    backup=work/'home-bed-window-original.prefab';assert not backup.exists();backup.write_bytes((ROOT/TARGET).read_bytes())
    assert sha(backup.read_bytes())==plan['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current home bed window.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
