"""Prepare a private Unity check of the existing bound home function menu."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules

ROOTS=('Assets/Game/Resources/Home/OfflineHomeFunctionMenuAssets.asset',
       'Assets/Game/Resources/Home/OfflineHomeHudAssets.asset')
ASSEMBLIES=('Zjcs.Official.HomeFunctionMenuUI','Zjcs.Official.HomeHudUI',
    'Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI','Zjcs.Official.HomePlayerPanelUI',
    'Zjcs.Official.HomeMainUiControls','Zjcs.Official.HomeScreenUI',
    'Zjcs.Offline.HomeFunctionMenuUI','Zjcs.Offline.HomeHudUI')
def sha(value):return hashlib.sha256(value).hexdigest()
def prepare(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=json.loads((work/'.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=json.loads((work/'home-function-menu-window-plan.json').read_bytes())
    bound=json.loads((work/'home-function-menu-bound-plan.json').read_bytes())
    stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',ASSEMBLIES)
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
        data=source.read_bytes();inputs['unity/'+path.as_posix()]=sha(data)
        dest=project/path;dest.parent.mkdir(parents=True,exist_ok=True)
        if 'unity/'+path.as_posix()==plan['output']['path']:
            data=(work/'home-function-menu-window-candidate.prefab').read_bytes()
            assert sha(data)==plan['output']['sha256']
        elif 'unity/'+path.as_posix()==bound['output']['path']:
            data=(work/'home-function-menu-bound-candidate.prefab').read_bytes()
            assert sha(data)==bound['output']['sha256']
        dest.write_bytes(data)
        meta=Path(str(path)+'.meta')
        if (ROOT/'unity'/meta).is_file() and meta not in seen:pending.append(meta)
        if path.suffix.lower() in ('.asset','.prefab','.mat','.controller','.anim','.playable'):
            for key in re.findall(rb'\bguid:\s*([0-9a-f]{32})',data):
                token=key.decode()
                if token in index and (ROOT/'unity'/index[token]).is_file():pending.append(index[token])
                elif not token.startswith('0000000000000000'):external.add(token)
    # Stage the original recovered source too; the catalog points to the bound copy.
    candidate=work/'home-function-menu-window-candidate.prefab';target=project/Path(plan['output']['path']).relative_to('unity')
    target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(candidate,target)
    old=ROOT/plan['output']['path'];meta=Path(str(old)+'.meta');shutil.copyfile(meta,Path(str(target)+'.meta'))
    source=(ROOT/'scripts/fixtures/home_function_menu_native_validation.cs').read_text(encoding='utf8')
    owner=(ROOT/'scripts/fixtures/current_home_function_menu_owner_validation.cs').read_text(encoding='utf8')
    services=source[source.index('    sealed class MenuCondition:'):]
    folder=project/'Assets/HomeFunctionMenuOwnerValidation';folder.mkdir(exist_ok=True)
    (folder/'HomeFunctionMenuOwnerRunner.cs').write_text(owner,encoding='utf8',newline='\n')
    (folder/'ControlledServices.cs').write_text('#if UNITY_EDITOR\n'+source[:source.index('public sealed partial class')]+
        'public sealed partial class HomeFunctionMenuOwnerRunner\n{\n'+services+'\n#endif\n',encoding='utf8',newline='\n')
    references=['Unity.ugui','Unity.TextMeshPro','UniTask',*ASSEMBLIES]
    (folder/'Zjcs.HomeFunctionMenuOwnerValidation.asmdef').write_text(json.dumps(dict(
        name='Zjcs.HomeFunctionMenuOwnerValidation',references=references),indent=2)+'\n',encoding='utf8',newline='\n')
    record=dict(source_candidate_sha256=plan['output']['sha256'],bound_candidate_sha256=bound['output']['sha256'],
        inputs=inputs,external_guids=sorted(external),fixture_sha256=sha(owner.encode()))
    (work/'home-function-menu-window-overlay.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Prepared existing native menu owner and assets in private project.',flush=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work)
