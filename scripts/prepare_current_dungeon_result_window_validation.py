"""Import the complete current result-window graph into the isolated Unity project."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity


def copy_runtime(project):
    existing={json.loads(p.read_bytes())['name'] for p in (project/'Assets').rglob('*.asmdef')}
    existing.update(('Unity.ugui','Unity.TextMeshPro','UniTask','Cinemachine','Unity.Timeline'))
    for folder in ('Packages','Library/PackageCache'):
        existing.update(json.loads(p.read_bytes())['name'] for p in (project/folder).rglob('*.asmdef'))
    available={json.loads(p.read_bytes())['name']:p for p in (ROOT/'unity/Assets').rglob('*.asmdef')}
    roots={'Zjcs.Official.StoryNodes'}
    pending=list(roots);copied=[];visited=set()
    while pending:
        name=pending.pop()
        if name in visited:continue
        visited.add(name)
        if name in existing:
            if name in roots:pending.extend(json.loads(available[name].read_bytes()).get('references',[]))
            continue
        if name not in available:raise ValueError('Resolve the production assembly: '+name)
        assembly=available[name];data=json.loads(assembly.read_bytes());existing.add(name)
        pending.extend(data.get('references',[]))
        for source in assembly.parent.rglob('*'):
            if not source.is_file():continue
            target=project/source.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target);copied.append(dict(source=identity(source),compiled=identity(target)))
    source=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultPanelAdapter.Native.cs'
    target=project/'Assets/CurrentDungeonImageConsumers/DailyDungeonResultPanelAdapter.cs'
    # The production type inherits MonoBehaviour in its other partial declaration.
    # Import exactly the serialized native fields, with that same base type.
    text=source.read_text('utf-8-sig').replace('public sealed partial class DailyDungeonResultPanelAdapter\n',
        'public sealed partial class DailyDungeonResultPanelAdapter : MonoBehaviour\n')
    target.write_bytes(text.encode())
    shutil.copyfile(ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultPanelAdapter.cs.meta',Path(str(target)+'.meta'))
    copied.append(dict(source=identity(source),compiled=identity(target),operation='Original serialized fields with the production partial declaration base type.'))
    for source in (ROOT/'unity/Assets/Game/Runtime/Official/DungeonSettlementUI').rglob('*'):
        if not source.is_file():continue
        target=project/source.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target);copied.append(dict(source=identity(source),compiled=identity(target)))
    for folder in ('Assets/CurrentDungeonImageConsumers','Assets/Editor'):
        for assembly in (project/folder).glob('*.asmdef'):
            data=json.loads(assembly.read_bytes());data['references']=sorted((set(data['references'])-{'Zjcs.Official.HomeCartWindowsUI'})|{
                'Zjcs.Official.StoryNodes','Zjcs.Official.WorldWindowBgm','Zjcs.Official.DungeonSettlementUI'})
            assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode())
    return copied


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    args=parser.parse_args()
    from prepare_current_dungeon_controls_validation import prepare
    prepare(args.work.resolve(),'result-window')
