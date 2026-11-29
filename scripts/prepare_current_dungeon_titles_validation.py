"""Validate every current result title against the actual shared language reader."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity';folder=work/'current-dungeon-titles'
    proof=json.loads((folder/'source-manifest.json').read_bytes());mapping=[]
    for row in proof['retired_language_files']:
        target=project/Path(row['path']).relative_to('unity')
        if not target.resolve().is_relative_to(project.resolve()):raise ValueError('Invalid isolated language file target')
        if target.exists():target.unlink()
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Staged current title validation bytes changed')
        target=project/Path(row['path']).relative_to('unity')
        if source.name=='DailyDungeonUiBindingModule.cs':target=project/'Assets/CurrentDungeonImageConsumers'/source.name
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target);mapping.append(dict(path=row['path'],validation=identity(target)))
    runner=ROOT/'scripts/fixtures/current_dungeon_titles_validation.cs'
    shutil.copyfile(runner,project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonTitlesRunner.cs')
    wrapper=ROOT/'scripts/fixtures/current_dungeon_ui_images_editor.cs';text=wrapper.read_text('utf-8-sig')
    text=text.replace('CurrentDungeonUiImagesValidation','CurrentDungeonTitlesValidation').replace('CurrentDungeonUiImagesRunner','CurrentDungeonTitlesRunner')
    text=text.replace('dungeon-ui-images','dungeon-titles').replace('CurrentDungeonImagesValidation.Check();','').replace('current native dungeon images','current dungeon titles and shared localization')
    (project/'Assets/Editor/CurrentDungeonTitlesValidation.cs').write_text(text,encoding='utf-8')
    (folder/'validation-inputs.json').write_text(json.dumps(dict(generator=identity(Path(__file__).resolve()),fixture=identity(runner),wrapper=identity(wrapper),
        configuration=identity(folder/'source-manifest.json'),outputs=mapping),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Prepared current dungeon titles and actual shared localization reader validation.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work.resolve())
