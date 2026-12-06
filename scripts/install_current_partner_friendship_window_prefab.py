"""Install the current friendship window after isolated native interaction checks."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from stage_current_partner_friendship_window_prefab import HISTORY, TARGET
from validation_assemblies import resolve_runtime_modules

RECEIPT='assets/reference/current-partner-friendship-window-prefab-source-manifest.json'
FIXTURE='scripts/fixtures/partner_friendship_dialog_validation.cs'
ROOTS=('Assets/Official/Partners/UI/FriendshipWindow/NpcFriendshipDialog.prefab',
    'Assets/Official/Partners/UI/FriendshipDialog/partner-friendship-dialog-texts.json',
    'Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset')
ASSEMBLIES=('Zjcs.Official.PartnerFriendshipDialogUI','Zjcs.Official.World.Map13MiniMapWindows',
    'Zjcs.Official.StoryPlayables','Zjcs.Official.ProfessionUI','Zjcs.Official.WorldUI')


def sha(raw):return hashlib.sha256(raw).hexdigest()
def load(path):return json.loads(path.read_text(encoding='utf-8-sig'))


def fixture():
    text=(ROOT/FIXTURE).read_text('utf8')
    replacements=(
        ('using PopupWindow = Zjcs.Official.World.Map13MiniMapWindows.PopupWindow;','using PopupWindow = Zjcs.Official.WorldUI.WorldPopupWindow;'),
        ('window.GetComponent<PopupWindow>().Hide(instant).Forget();','window.GetComponent<Zjcs.Official.World.Map13MiniMapWindows.PopupWindow>().Hide(instant).Forget();'),
        ('    public static void Run()\n    {\n','    public static void Run()\n    {\n        Application.runInBackground = true;\n'),
        ('Assets/PartnerGift/partner-friendship-dialog-texts.json','Assets/Official/Partners/UI/FriendshipDialog/partner-friendship-dialog-texts.json'),
        ('catalog.manifest == "884_156692"','catalog.manifest == "911_156995"'),
        ('Assets/PartnerGift/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset','Assets/Official/Partners/UI/Card/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic_0.asset'),
        ('new GameObject("NativeFriendshipCamera", typeof(Camera))','new GameObject("NativeFriendshipCamera", typeof(Camera), typeof(AudioListener))'),
        ('dialogGo.SetActive(false); popup.WindowManager = context;','dialogGo.SetActive(false);'),
        ('context.OnWindowsOpening += go => opening++;','popup.OnShowing += go => opening++;'),
        ('context.OnWindowOpened += go => opened++;','popup.OnShow += go => opened++;'),
        ('context.OnWindowClosing += go => closing++;','popup.OnHiding += go => closing++;'),
        ('context.OnWindowClosed += go => closed++;','popup.OnHide += go => closed++;'),
        ('popup.Show(false).Forget();','dialogGo.SetActive(true); popup.Show();'),
        ('popup.Hide(true).Forget();','popup.Hide(null);'),
        ('AssetDatabase.LoadAssetAtPath<GameObject>("Assets/PartnerGift/" + name + ".prefab")',
         'AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Official/Partners/UI/FriendshipWindow/" + name + ".prefab")'))
    for old,new in replacements:
        assert text.count(old)>=1,old;text=text.replace(old,new)
    return text


def install(work):
    work=work.resolve();assert work.parent==(ROOT/'output/validation').resolve()
    marker=load(work/'.zjcs-validation.json');assert marker['format']==1 and Path(marker['repository']).resolve()==ROOT
    project=work/'focused-unity';assert not (project/'Temp/UnityLockfile').exists()
    plan=load(work/'partner-friendship-window-plan.json');candidate=work/'partner-friendship-window-candidate.prefab'
    assert plan['manifest']=='911_156995' and plan['format_changed'] and not plan['installed']
    assert plan['output']['path']==TARGET and sha(candidate.read_bytes())==plan['output']['sha256'] and not (ROOT/RECEIPT).exists()
    for path,digest in plan['inputs'].items():assert sha((ROOT/path).read_bytes())==digest,path
    assert sha((ROOT/TARGET).read_bytes())==plan['output']['previous_sha256']
    assert sha((ROOT/(TARGET+'.meta')).read_bytes())==plan['output']['meta_sha256']
    assert sha((project/Path(TARGET).relative_to('unity')).read_bytes())==plan['output']['sha256']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    for path in (TARGET,HISTORY,FIXTURE):assert path not in dirty and path+'.meta' not in dirty,path
    test=project/'Assets/CurrentPartnerFriendshipWindowValidation/PartnerFriendshipDialogValidation.cs'
    assert test.read_text('utf8')==fixture()
    result=load(work/'partner-friendship-window-unity-exit.json')
    assert result['exit_code']==0 and Path(result['project']).resolve()==project
    log=(work/'partner-friendship-window-unity.log').read_text(encoding='utf8',errors='replace')
    assert 'PARTNER_FRIENDSHIP_DIALOG_PASSED:' in log and 'Shader error' not in log and 'error CS' not in log
    visual=load(work/'partner-friendship-window-visual-inspection.json');assert visual['reviewed'] and len(visual['screenshots'])==3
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
    font=Path('Assets/Official/Partners/UI/Card/Fonts/FZY4K.TTF');font_bytes=committed(font)
    assert (project/'Assets/Editor/FZY4K.ttf').read_bytes()==font_bytes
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
    assert len(runtime)>100 and len(inputs)>50
    tools=('scripts/stage_current_partner_friendship_window_prefab.py','scripts/test_current_partner_friendship_window_unity.ps1',
        'scripts/run_on_validation_desktop.py','scripts/install_current_partner_friendship_window_prefab.py',FIXTURE)
    plan['historical_bundle_url']=load(work/'comparison.json')['downloads'][plan['historical_source']['bundle_hash']]['url']
    plan['installed']=True
    plan['validation']=dict(mode='Isolated Unity native Play Mode',visual_inspected=True,
        scope='Native show/hide animation, assist condition, rank and travel gates, simulated scroll and mask click, reused-row lifecycle.',
        limits='Partner data, sound and window services use controlled ports; production provider and populated gift icons are separate.',
        fixture_sha256=sha(test.read_bytes()),font_source_sha256=sha(font_bytes),asset_inputs=inputs,dynamic_font_atlases=dynamic,
        unmapped_external_guids=sorted(external),external_assemblies=sorted(external_assemblies),runtime_inputs=runtime,
        tools={name:sha((ROOT/name).read_bytes()) for name in tools})
    backup=work/'partner-friendship-window-original.prefab';assert not backup.exists();backup.write_bytes((ROOT/TARGET).read_bytes())
    assert sha(backup.read_bytes())==plan['output']['previous_sha256']
    (ROOT/TARGET).write_bytes(candidate.read_bytes())
    (ROOT/RECEIPT).write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
    print('Installed validated current partner friendship window.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    install(parser.parse_args().work)
