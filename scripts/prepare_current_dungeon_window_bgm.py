"""Verify and prepare current popup-window music controller lifecycle validation."""
import argparse
import json
from pathlib import Path
import re
import shutil
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory


def verify_source():
    source=OfficialSource();base=source.prepared_path/'official-code'
    original=base/'client-source/PopupWindowBgmController.cs';popup=base/'framework-firstpass-source/PopupWindow.cs'
    source.verify_code_files([original,popup])
    text=original.read_text('utf-8-sig').replace('using Framework.DependencyInjection;\n','').replace('using Sound.Bgm;',
        'using Zjcs.Official.BattleBgm;\nusing Zjcs.Official.WorldUI;\nusing Object = UnityEngine.Object;')
    text=re.sub(r'\bPopupWindow\b','WorldPopupWindow',text).replace('\t[Inject]\n','').replace('private IBgmManager BgmManager','public IBgmManager BgmManager')
    start=text.index('public class PopupWindowBgmController');expected=text[:start]+'namespace Zjcs.Official.WorldWindowBgm\n{\n'+text[start:].rstrip()+'\n}\n'
    port=ROOT/'unity/Assets/Game/Runtime/Official/WorldWindowBgm/PopupWindowBgmController.cs'
    if port.read_text('utf-8-sig')!=expected:raise ValueError('Review changed original popup BGM controller body')
    property_text='public string WindowName { get; set; }'
    local=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/WorldPopupWindow.cs'
    if property_text not in popup.read_text('utf-8-sig')or property_text not in local.read_text('utf-8-sig'):
        raise ValueError('Restore the original popup window music key property')
    return dict(original=identity(original),port=identity(port),window_name_source=identity(popup),popup_port=identity(local),
        adapters='Complete original controller with popup type/member aliases, namespace and explicit dependency injection. Original window-name property is restored in the shared popup port; original BgmEventConfig and BgmManager are reused.')


def copy_current(source,target):
    if target.is_file()and target.read_bytes()==source.read_bytes():return
    target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-window-bgm';folder.mkdir(exist_ok=True);project=work/'movement-effects-unity'
    source=OfficialSource();compatibility=verify_source();runtime=[]
    for relative in ('Official/WorldWindowBgm','Official/BattleBgm'):
        for path in (ROOT/'unity/Assets/Game/Runtime'/relative).rglob('*'):
            if not path.is_file():continue
            target=project/path.relative_to(ROOT/'unity');copy_current(path,target);runtime.append(dict(source=identity(path),compiled=identity(target)))
    for name in ('WorldPopupWindow.cs','WorldPopupWindow.cs.meta'):
        path=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI'/name;target=project/path.relative_to(ROOT/'unity');copy_current(path,target)
        runtime.append(dict(source=identity(path),compiled=identity(target)))
    runner=ROOT/'scripts/fixtures/current_dungeon_window_bgm_validation.cs';target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonWindowBgmRunner.cs';copy_current(runner,target)
    for path in list((project/'Assets/CurrentDungeonImageConsumers').glob('*.asmdef'))+list((project/'Assets/Editor').glob('*.asmdef')):
        data=json.loads(path.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.WorldWindowBgm','Zjcs.Official.BattleBgm','AK.Wwise.Unity.API.WwiseTypes'})
        raw=(json.dumps(data,indent=2)+'\n').encode()
        if path.read_bytes()!=raw:path.write_bytes(raw)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeonWindowBgmValidation').replace('CurrentDungeonWindowFlowRunner','CurrentDungeonWindowBgmRunner')
    text=text.replace('CurrentDungeonWindowAssetsValidation.Check();','').replace('dungeon-window-flow','dungeon-window-bgm')
    wrapper_target=project/'Assets/Editor/CurrentDungeonWindowBgmValidation.cs';wrapper_target.write_bytes(text.encode())
    result=work/'dungeon-window-bgm-result.json';result.write_bytes(b'{"passed":false,"pending":true}\n')
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),compatibility=compatibility,
        runtime=runtime,runner=identity(runner),compiled_runner=identity(target),wrapper=identity(wrapper_target),initial_result=identity(result),
        scope='Current popup BGM controller and shared original BGM manager staged for lifecycle validation; native music-bank playback and result-window integration remain pending.')
    (folder/'validation-inputs.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Prepared full current popup music controller and original BGM manager lifecycle checks.',flush=True)


def finalize(work):
    work=work_directory(work);folder=work/'current-dungeon-window-bgm';path=folder/'validation-inputs.json';data=json.loads(path.read_bytes())
    result=work/'dungeon-window-bgm-result.json'
    if json.loads(result.read_bytes()).get('passed')is not True:raise ValueError('Pass the actual popup music lifecycle validation first')
    if data['compatibility']!=verify_source()or data['generator']!=identity(Path(__file__).resolve()):raise ValueError('Validate this exact current controller source')
    for row in data['runtime']:
        if identity(ROOT/row['source']['path'])!=row['source']or identity(ROOT/row['compiled']['path'])!=row['compiled']or row['source']['sha256']!=row['compiled']['sha256']:
            raise ValueError('Compiled popup music dependency changed')
    for row in (data['runner'],data['compiled_runner'],data['wrapper']):
        if identity(ROOT/row['path'])!=row:raise ValueError('Popup lifecycle verification input changed')
    installed=[]
    for name in ('WorldWindowBgm','WorldUI'):
        base=ROOT/'unity/Assets/Game/Runtime/Official'/name
        paths=list(base.rglob('*'))+[Path(str(base)+'.meta')]if name=='WorldWindowBgm'else[base/'WorldPopupWindow.cs',base/'WorldPopupWindow.cs.meta']
        installed.extend(identity(p)for p in paths if p.is_file())
    proof=dict(manifest=data['manifest'],apk_sha256=data['apk_sha256'],generator=data['generator'],compatibility=data['compatibility'],
        validation=identity(path),validation_result=identity(result),installed_outputs=installed,
        scope='Complete current popup-window BGM controller with explicit manager injection and original window-name key property. Actual popup events, original BGM manager stack, event-name conversion, pause/play/stop/resume and hide/destroy disposal passed. Native result music-bank payload and complete result-window integration remain pending.')
    receipt=ROOT/'assets/reference/dungeon-ui/current-window-bgm-controller-source-manifest.json'
    receipt.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    from prepare_current_dungeon_images import refresh_shared_runtime_consumers
    refresh_shared_runtime_consumers()
    print('Recorded current original popup BGM controller and validated shared runtime provider.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--finalize',action='store_true')
    args=parser.parse_args();(finalize if args.finalize else prepare)(args.work.resolve())
