"""Stage actual dungeon image consumers and prefab dependencies for UI validation."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess

from official_apk import ROOT
from prepare_current_dungeon_images import STAGED_PROOF,BASE
from prepare_current_hud_images_validation import copy_asset_closure
from validation_assemblies import stage_runtime_modules


def prepare(work):
    project=work/'movement-effects-unity';runtime=ROOT/'unity/Assets/Game/Runtime'
    proof=json.loads((work/STAGED_PROOF).read_bytes());staged={r['path']:ROOT/r['staged']for r in proof['outputs']}
    for row in proof['outputs']:
        path=ROOT/row['path']
        if path.suffix=='.prefab':
            target=project/path.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/row['staged'],target)
    modules=stage_runtime_modules(project,runtime,['Zjcs.Offline.World','Zjcs.Official.WorldUI',
        'Zjcs.Offline.World.NativeLabelResources','Zjcs.Offline.BattleNativePlayables','Zjcs.Offline.State','Zjcs.Offline.Progression'])
    destination=project/'Assets/CurrentDungeonImageConsumers';destination.mkdir(parents=True,exist_ok=True)
    sources=[runtime/'Presentation/Home'/name for name in ('DailyDungeonUiBindingModule.cs','HomeSettingsProfile.cs')]
    sources.extend((runtime/'Presentation/World').glob('*Dungeon*.cs'))
    for source in sources:
        path=source.relative_to(ROOT).as_posix();shutil.copyfile(staged.get(path,source),destination/source.name)
        meta=Path(str(source)+'.meta')
        if meta.exists():shutil.copyfile(meta,destination/(source.name+'.meta'))
    (destination/'CurrentDungeonImageConsumers.asmdef').write_text(json.dumps(dict(name='CurrentDungeonImageConsumers',references=sorted(modules|{'Zjcs.Official.DungeonImages','Unity.TextMeshPro','Unity.ugui'})),indent=2)+'\n',encoding='utf-8')
    for name in ('official-bindings.json','leaderboard-bindings.json','result-bindings.json','npc-adventure-bindings.json'):
        target=project/'Assets/StreamingAssets/Dungeons/UI'/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(staged[(BASE/name).relative_to(ROOT).as_posix()],target)
    for name in ('launch-zh_CN.bytes','game-zh_CN.bytes'):
        relative=Path('Assets/StreamingAssets/Map13/NativeText')/name;target=project/relative;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/'unity'/relative,target)
    prefabs=[ROOT/'unity/Assets/Game/Resources/Travel/884_156692/TravelNotesPanel.prefab']
    folder=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692'
    prefabs.extend(folder/(name+'.prefab')for name in ('DailyDungeonEntryPanel','DailyDungeonDialog','DailyDungeonBigMapDialog','GameEndPanelNpcAdventure','DailyDungeonTopPanel'))
    pending=prefabs+[ROOT/'unity/Assets/Game/Resources/Dungeons/matching-panel-bindings.json']
    paths=subprocess.check_output(['rg','--files','unity/Assets','-g','!*.meta'],cwd=ROOT,text=True,encoding='utf-8').splitlines()
    resources={}
    for name in paths:
        normalized=name.replace('\\','/')
        if '/Resources/'in normalized:
            key=normalized.split('/Resources/',1)[1].rsplit('.',1)[0]
            resources.setdefault(key,[]).append(ROOT/name)
    def resource_values(value):
        if isinstance(value,dict):
            for key,child in value.items():
                if isinstance(child,str)and'resource'in key.lower()and child in resources:
                    yield from resources[child]
                yield from resource_values(child)
        elif isinstance(value,list):
            for child in value:yield from resource_values(child)
    for name in ('official-bindings.json','leaderboard-bindings.json','result-bindings.json','npc-adventure-bindings.json'):
        document=json.loads(staged[(BASE/name).relative_to(ROOT).as_posix()].read_bytes())
        for binding in document['prefabs']:
            if binding['name']in {p.stem for p in prefabs}:pending.extend(resource_values(binding))
    copied=copy_asset_closure(project,pending,staged)
    definition=project/'Assets/Editor/RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    data['references']=sorted(set(data['references'])|{'CurrentDungeonImageConsumers'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    shutil.copyfile(ROOT/'scripts/fixtures/current_dungeon_ui_images_validation.cs',destination/'CurrentDungeonUiImagesRunner.cs')
    shutil.copyfile(ROOT/'scripts/fixtures/current_dungeon_ui_images_editor.cs',project/'Assets/Editor/CurrentDungeonUiImagesValidation.cs')
    (work/'dungeon-ui-images-fixture.json').write_text(json.dumps(dict(prefabs=[dict(name=p.stem,path=p.relative_to(ROOT/'unity').as_posix())for p in prefabs]),indent=2)+'\n',encoding='utf-8')
    print('Staged actual dungeon image consumers and',len(copied),'prefab dependencies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
