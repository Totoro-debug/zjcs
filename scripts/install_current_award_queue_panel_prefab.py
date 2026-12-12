"""Install the current award queue panel after isolated native interaction checks."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from stage_current_award_queue_panel_prefab import HISTORY, TARGET

RECEIPT='assets/reference/current-home-award-queue-panel-prefab-source-manifest.json'
FIXTURE='scripts/fixtures/home_award_queue_validation.cs'
ROOTS=('Assets/Game/Resources/Home/OfficialHomeAwardQueueAssetCatalog.asset',
       'Assets/Game/Resources/Home/OfficialHomeHangUpWindowAssetCatalog.asset',
       'Assets/Game/Resources/Home/home-award-queue-data.json')
RUNTIME=('Assets/Game/Runtime/Official/HomeAwardUI',
    'Assets/Game/Runtime/Presentation/Opening/OfficialCoffeeUIParticle',
    'Assets/Game/Runtime/Official/HomeHangUpWindowsUI','Assets/Game/Runtime/Official/ProfessionUI',
    'Assets/Game/Runtime/Official/WorldUI','Assets/Game/Runtime/Offline/HomeHudUI',
    'Assets/Game/Runtime/Offline/PartnersUI','Assets/Game/Runtime/Offline/ProfessionUI')


def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def fixture():
    text=(ROOT/FIXTURE).read_text('utf8')
    replacements=(
        ('Resources.Load<TextAsset>("home-award-queue-fixture")','Resources.Load<TextAsset>("Home/home-award-queue-data")'),
        ('    public static void Run()\n    {\n','    public static void Run()\n    {\n        Application.runInBackground = true;\n'),
        ('        EditorApplication.isPlaying = false;\n        EditorApplication.delayCall += () => EditorApplication.Exit(error == null ? 0 : 1);',
         '        EditorApplication.Exit(error == null ? 0 : 1);'),
        ('camera = new GameObject("FixtureCamera", typeof(Camera)).GetComponent<Camera>();',
         'camera = new GameObject("FixtureCamera", typeof(Camera), typeof(AudioListener)).GetComponent<Camera>();'),
        ('        Capture("home-award-queue-spring.png");\n        yield return new WaitForSeconds(.7f);',
         '        Capture("home-award-queue-spring.png");\n        yield return new WaitForSeconds(.2f); Capture("home-award-queue-spring-later.png");\n        yield return new WaitForSeconds(.5f);'))
    for old,new in replacements:
        assert text.count(old)==1,old
        text=text.replace(old,new,1)
    return text


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=load(work/'award-queue-panel-plan.json');candidate=work/'award-queue-panel-candidate.prefab'
    assert plan['manifest']==current_version() and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate.read_bytes())==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    assert sha((ROOT/TARGET).read_bytes())==plan['output']['previous_sha256']
    assert sha((ROOT/(TARGET+'.meta')).read_bytes())==plan['output']['meta_sha256']
    assert sha((project/Path(TARGET).relative_to('unity')).read_bytes())==plan['output']['sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,HISTORY,FIXTURE):assert path not in dirty and path+'.meta' not in dirty,path
    test=project/'Assets/CurrentHomeAwardDataValidation/HomeAwardQueueValidation.cs'
    assert test.read_text('utf8')==fixture()
    result=load(work/'award-queue-panel-unity-exit.json')
    assert result['exit_code']==0 and Path(result['project']).resolve()==project
    log=(work/'award-queue-panel-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'HOME_AWARD_QUEUE_PASSED:' in log and 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'award-queue-panel-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==4
    for path,digest in visual['screenshots'].items():
        path=Path(path);assert path.parent==work and sha(path.read_bytes())==digest
    # Verify each loaded asset reference and native code against the latest committed
    # version, preserving concurrent uncommitted edits in the shared working tree.
    index={}
    for line in (work/'current-guid-index-recovered.txt').read_text(encoding='utf8').splitlines():
        match=re.match(r'(.+\.meta):guid: ([0-9a-f]{32})$',line)
        if match:
            path=Path(match.group(1)[:-5])
            if (ROOT/'unity'/path).is_file():index[match.group(2)]=path
    def committed(path):
        name='unity/'+path.as_posix()
        return subprocess.check_output(['git','show','HEAD:'+name],cwd=ROOT) if name in dirty else (ROOT/name).read_bytes()
    pending=[Path(x) for x in ROOTS];seen=set();inputs={};external=set();dynamic_atlas={}
    while pending:
        path=pending.pop()
        if path in seen:continue
        seen.add(path);src=ROOT/'unity'/path;staged=project/path
        assert src.is_file() and staged.is_file(),str(path)
        original=committed(path);actual=staged.read_bytes()
        if 'unity/'+path.as_posix()==TARGET:assert sha(actual)==plan['output']['sha256']
        elif path.as_posix()=='Assets/Official/Partners/UI/Card/Converted/ac573a40fda4c096.asset':
            # The dynamically populated font atlas is written during Play Mode.
            assert b'm_Name: FZY4K SDF - dynamic Atlas' in original
            strip=lambda data:re.sub(rb'(?m)^  _typelessdata: [0-9a-f]+$',b'  _typelessdata: <dynamic>',data.replace(b'\r\n',b'\n'))
            assert strip(actual)==strip(original)
            dynamic_atlas=dict(path='unity/'+path.as_posix(),initial_sha256=sha(original),after_play_sha256=sha(actual))
        else:assert actual.replace(b'\r\n',b'\n')==original.replace(b'\r\n',b'\n'),str(path)
        inputs['unity/'+path.as_posix()]=sha(original)
        meta=Path(str(path)+'.meta')
        if (ROOT/'unity'/meta).is_file() and meta not in seen:pending.append(meta)
        if path.suffix.lower() in ('.asset','.prefab','.mat','.controller','.anim','.playable'):
            for token in re.findall(rb'\bguid:\s*([0-9a-f]{32})',original):
                token=token.decode()
                if token in index:pending.append(index[token])
                elif not token.startswith('0000000000000000'):external.add(token)
    runtime={}
    for directory in RUNTIME:
        for staged in (project/directory).rglob('*.cs'):
            path=staged.relative_to(project);original=committed(path)
            assert staged.read_bytes().replace(b'\r\n',b'\n')==original.replace(b'\r\n',b'\n'),str(path)
            runtime['unity/'+path.as_posix()]=sha(original)
    assert len(runtime)>500 and len(inputs)>100
    tools=('scripts/stage_current_award_queue_panel_prefab.py','scripts/test_current_884_home_award_queue_unity.ps1',
        'scripts/run_on_validation_desktop.py','scripts/install_current_award_queue_panel_prefab.py',FIXTURE)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='Original XP reward queue: merge, icon input, raw and extra amounts, animation, spring queue timing, fullscreen close and subscription release.',
        limits='XP-only fixture with controlled reward, sound and window services; production collection and general reward catalog remain separate.',
        fixture_sha256=sha(test.read_bytes()),asset_inputs=inputs,dynamic_font_atlas=dynamic_atlas,unmapped_external_guids=sorted(external),
        runtime_inputs=runtime,tools={name:sha((ROOT/name).read_bytes()) for name in tools})
    backup=work/'award-queue-panel-original.prefab';assert not backup.exists();backup.write_bytes((ROOT/TARGET).read_bytes())
    assert sha(backup.read_bytes())==plan['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current award queue panel.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
