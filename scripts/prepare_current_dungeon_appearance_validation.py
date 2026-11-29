"""Exercise current artwork through the actual shared dungeon UI binding module."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_hud_images_validation import copy_asset_closure


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity';folder=work/'current-dungeon-route'
    proof=json.loads((folder/'appearance-source-manifest.json').read_bytes());inputs=[];mapping=[]
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Staged dungeon appearance bytes changed')
        target=project/Path(row['path']).relative_to('unity')if source.suffix!='.cs'else project/'Assets/CurrentDungeonImageConsumers'/source.name
        shutil.copyfile(source,target);mapping.append(dict(path=row['path'],validation=identity(target)))
    seeds=[ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692'/(name+'.prefab')
        for name in ('DailyDungeonEntryPanelItem','DailyDungeonDialog')]
    copied=copy_asset_closure(project,seeds);inputs.extend(identity(path)for path in sorted(copied)if path.is_file())
    runner=ROOT/'scripts/fixtures/current_dungeon_appearance_validation.cs'
    shutil.copyfile(runner,project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonAppearanceRunner.cs')
    wrapper=ROOT/'scripts/fixtures/current_dungeon_ui_images_editor.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonUiImagesValidation','CurrentDungeonAppearanceValidation')
    text=text.replace('CurrentDungeonUiImagesRunner','CurrentDungeonAppearanceRunner').replace('dungeon-ui-images','dungeon-appearance')
    text=text.replace('CurrentDungeonImagesValidation.Check();','').replace('current native dungeon images','current dungeon appearance bindings')
    (project/'Assets/Editor/CurrentDungeonAppearanceValidation.cs').write_text(text,encoding='utf-8')
    (folder/'appearance-validation-inputs.json').write_text(json.dumps(dict(generator=identity(Path(__file__).resolve()),
        fixture=identity(runner),wrapper=identity(wrapper),configuration=identity(folder/'appearance-source-manifest.json'),
        sources=inputs,outputs=mapping),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Prepared actual list/detail artwork flow with',len(copied),'native dependencies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
