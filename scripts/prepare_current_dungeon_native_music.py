"""Stage native settlement music with current package bytes and the shared engine."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from official_apk import ROOT
from official_source import OfficialSource
from official_wwise_reader import inspect
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity';folder=work/'current-dungeon-native-music';folder.mkdir(exist_ok=True)
    source=OfficialSource();base=source.prepared_path/'native-conversion'
    converted_path=base/'windows-wwise/source-manifest.json';converted=json.loads(converted_path.read_bytes())
    inputs=json.loads((base/'source-manifest.json').read_bytes())
    if not converted['completed']or converted['manifest']!=source.version or converted['apk_sha256']!=source.apk_sha256:
        raise ValueError('Verify the selected Windows package conversion first')
    selected={name:next(row for row in converted['packages']if row['path']==name.lower()+'.pck')
        for name in ('Minimum','Battle_ME_00','Battle_BGM_Switch','Battle_BGM_Public','Battle_BGM_00','Battle_BGM_01')}
    originals={row['name']:row for row in inputs['inputs']if 'name'in row}
    packages=[];events={}
    for name,row in selected.items():
        raw=(base/'windows-wwise'/row['path']).read_bytes()
        if len(raw)!=row['bytes']or hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Changed converted package: '+name)
        original=originals[row['name']];original_raw=(base/original['output']).read_bytes()
        if hashlib.sha256(original_raw).hexdigest()!=row['original_sha256']:raise ValueError('Changed original package: '+name)
        native=inspect(original_raw)
        for token in ('414602257','1666017479'):
            if token in native['objects']:events[token]=dict(package=name,**native['objects'][token])
        target=project/'Assets/Official/Combat/NativeSound/Packages'/(name+'.pck');target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        packages.append(dict(name=name,source=row,compiled=identity(target)))
    if set(events)!={'414602257','1666017479'}:raise ValueError('Resolve both original settlement music events')
    runtime=[]
    def assemblies(directory):
        return [Path(line)for line in subprocess.check_output(['rg','--files','--glob','*.asmdef',str(directory)],encoding='utf-8').splitlines()]
    available={json.loads(p.read_bytes())['name']:p for p in assemblies(ROOT/'unity/Assets')}
    existing={json.loads(p.read_bytes())['name']for p in assemblies(project/'Assets')}
    existing.update(('Unity.ugui','Unity.TextMeshPro','UniTask','Cinemachine','Unity.Timeline','Unity.RenderPipelines.Core.Runtime'))
    roots={'Zjcs.Offline.BattleNativePlayables','Zjcs.Official.WorldWindowBgm','Zjcs.Official.BattleBgm','AK.Wwise.Unity.MonoBehaviour'}
    pending=list(roots);visited=set()
    while pending:
        name=pending.pop()
        if name in visited:continue
        visited.add(name)
        if name in existing and name not in roots:continue
        assembly=available[name];pending.extend(json.loads(assembly.read_bytes()).get('references',[]));existing.add(name)
        for path in assembly.parent.rglob('*'):
            if not path.is_file():continue
            target=project/path.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
            runtime.append(dict(source=identity(path),compiled=identity(target)))
    art=ROOT/'unity/Assets/Official/Combat/NativeSound';assets=[]
    for subtree in ('Resources','Plugins'):
        for path in (art/subtree).rglob('*'):
            if not path.is_file():continue
            target=project/path.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
            assets.append(dict(source=identity(path),compiled=identity(target)))
    # This test's catalog contains only the verified selected banks. Production
    # package installation is a separate step after real engine playback passes.
    catalog=project/'Assets/Official/Combat/NativeSound/Resources/Combat/Wwise/catalog.json'
    catalog.write_bytes((json.dumps(dict(manifest=source.version,sdk_version='2022.1.18.8567',packages=[dict(file=n+'.pck',bank=n,language='')for n in selected]),indent=2)+'\n').encode())
    assets=[r for r in assets if r['compiled']['path']!=identity(catalog)['path']]
    for assembly in list((project/'Assets/CurrentDungeonImageConsumers').glob('*.asmdef'))+list((project/'Assets/Editor').glob('*.asmdef')):
        data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|roots|{'AK.Wwise.Unity.API'})
        assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode())
    runner=ROOT/'scripts/fixtures/current_dungeon_native_music_validation.cs';target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonNativeMusicRunner.cs';shutil.copyfile(runner,target)
    editor=ROOT/'scripts/fixtures/current_dungeon_shared_confirm_editor.cs'
    text=editor.read_text('utf-8-sig').replace('SharedConfirm','NativeMusic').replace('shared-confirm','native-music')
    text=text.replace('CurrentDungeonNativeMusicAssetsValidation.Check();','').replace('Native confirmation lifecycle timed out','Native music lifecycle timed out')
    driver=project/'Assets/Editor/CurrentDungeonNativeMusicValidation.cs';driver.write_bytes(text.encode())
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,generator=identity(Path(__file__).resolve()),conversion=identity(converted_path),packages=packages,
        events=events,runtime=runtime,assets=assets,catalog=identity(catalog),runner=identity(runner),compiled_runner=identity(target),editor_template=identity(editor),driver=identity(driver),
        production_catalog=identity(art/'Resources/Combat/Wwise/catalog.json'),native_window=identity(work/'current-dungeon-result-window/source-manifest.json'))
    (folder/'validation-inputs.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    (work/'dungeon-native-music-result.json').write_bytes(b'{"passed":false,"pending":true}\n')
    print('Prepared current settlement bank and actual shared native music stack.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);prepare(parser.parse_args().work.resolve())
