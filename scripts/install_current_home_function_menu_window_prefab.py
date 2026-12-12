"""Install the current function menu window after native interaction and lifecycle checks."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from prepare_current_partner_native import documents
from stage_current_home_function_menu_window_prefab import HISTORY, TARGET
from validation_assemblies import resolve_runtime_modules
from stage_current_home_function_menu_bound_prefab import BOUND, OWNER
from prepare_current_home_function_menu_validation import ROOTS, ASSEMBLIES

RECEIPT='assets/reference/current-home-function-menu-window-prefab-source-manifest.json'
FIXTURE='scripts/fixtures/current_home_function_menu_owner_validation.cs'



def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=load(work/'home-function-menu-window-plan.json');candidate=work/'home-function-menu-window-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate.read_bytes())==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    assert sha((ROOT/TARGET).read_bytes())==plan['output']['previous_sha256']
    assert sha((ROOT/(TARGET+'.meta')).read_bytes())==plan['output']['meta_sha256']
    assert sha((project/Path(TARGET).relative_to('unity')).read_bytes())==plan['output']['sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,HISTORY,FIXTURE):assert path not in dirty and path+'.meta' not in dirty,path
    test=project/'Assets/HomeFunctionMenuOwnerValidation/HomeFunctionMenuOwnerRunner.cs'
    assert test.read_bytes()==(ROOT/FIXTURE).read_bytes()
    source=(ROOT/'scripts/fixtures/home_function_menu_native_validation.cs').read_text(encoding='utf8')
    services=source[source.index('    sealed class MenuCondition:'):]
    expected='#if UNITY_EDITOR\n'+source[:source.index('public sealed partial class')]+ \
        'public sealed partial class HomeFunctionMenuOwnerRunner\n{\n'+services+'\n#endif\n'
    assert (project/'Assets/HomeFunctionMenuOwnerValidation/ControlledServices.cs').read_text(encoding='utf8')==expected
    bound=load(work/'home-function-menu-bound-plan.json');bound_candidate=work/'home-function-menu-bound-candidate.prefab'
    assert bound['manifest']==current_version() and bound['output']['path']==BOUND
    assert sha(bound_candidate.read_bytes())==bound['output']['sha256']
    for path,digest in bound['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    assert sha((ROOT/BOUND).read_bytes())==bound['output']['previous_sha256']
    assert sha((ROOT/(BOUND+'.meta')).read_bytes())==bound['output']['meta_sha256']
    assert sha((project/Path(BOUND).relative_to('unity')).read_bytes())==bound['output']['sha256']
    result=load(work/'home-function-menu-window-unity-exit.json')
    assert result['exit_code']==0 and Path(result['project']).resolve()==project
    log=(work/'home-function-menu-window-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'HOME_FUNCTION_MENU_OWNER_PASSED' in log and 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'home-function-menu-window-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==2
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
        elif 'unity/'+path.as_posix()==BOUND:assert sha(actual)==bound['output']['sha256']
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
            if actual.replace(b'\r\n',b'\n')!=original.replace(b'\r\n',b'\n'):
                # The menu fixture never runs battle execution; preserve the unrelated compiled snapshot.
                assert name=='unity/Assets/Game/Runtime/Official/Combat/FightBattleExecutor.cs',name
                support_differences[name]=dict(tested_sha256=sha(actual),current_sha256=sha(original))
            runtime[name]=sha(actual)
    assert len(runtime)>100 and len(inputs)>100
    tools=('scripts/stage_current_home_function_menu_window_prefab.py',
        'scripts/stage_current_home_function_menu_bound_prefab.py',
        'scripts/prepare_current_home_function_menu_validation.py',
        'scripts/test_current_home_function_menu_window_unity.ps1',
        'scripts/run_on_validation_desktop.py','scripts/install_current_home_function_menu_window_prefab.py',
        'scripts/fixtures/home_function_menu_native_validation.cs',FIXTURE)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True;plan['bound']=bound
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='Production bound menu owner, task/settings/decoration buttons, popup animation, hide/reopen, and subscription disposal.',
        limits='Navigation destinations, activity, download, tips and audio owners use controlled ports; full production HUD and Windows Player remain separate.',
        fixture_sha256=sha(test.read_bytes()),asset_inputs=inputs,dynamic_font_atlases=dynamic,
        unmapped_external_guids=sorted(external),external_assemblies=sorted(external_assemblies),runtime_inputs=runtime,
        unrelated_support_code_differences=support_differences,uncommitted_support_code=uncommitted_support,
        tools={name:sha((ROOT/name).read_bytes()) for name in tools})
    for path,item,name in ((TARGET,plan,'home-function-menu-window-original.prefab'),
                           (BOUND,bound,'home-function-menu-bound-original.prefab')):
        backup=work/name;assert not backup.exists();backup.write_bytes((ROOT/path).read_bytes())
        assert sha(backup.read_bytes())==item['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/BOUND).write_bytes(bound_candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current home function menu window.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
