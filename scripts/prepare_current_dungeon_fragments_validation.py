"""Prepare isolated import and real room-port rendering of current leaf prefabs."""
import argparse
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-fragments';project=work/'movement-effects-unity'
    receipt=folder/'source-manifest.json';proof=json.loads(receipt.read_bytes());compiled=[]
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Current staged fragment changed')
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target);compiled.append(identity(target))
    bindings_path=folder/'bindings-source-manifest.json';bindings=json.loads(bindings_path.read_bytes())
    row=bindings['output'];source=ROOT/row['staged']['path']
    if identity(source)!=row['staged']:raise ValueError('Current fragment view fields changed')
    target=project/Path(row['path']).relative_to('unity');shutil.copyfile(source,target);compiled.append(identity(target))
    (work/'dungeon-fragments-fixture.json').write_text(json.dumps(dict(prefabs=[dict(name=r['name'],transforms=r['transforms']) for r in proof['prefabs']]),indent=2),encoding='utf-8')
    editor=ROOT/'scripts/fixtures/current_dungeon_fragments_assets_validation.cs'
    shutil.copyfile(editor,project/'Assets/Editor/CurrentDungeonFragmentsAssetsValidation.cs')
    runner=ROOT/'scripts/fixtures/current_dungeon_fragments_validation.cs'
    target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonFragmentsRunner.cs';shutil.copyfile(runner,target)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeonFragmentsValidation')
    text=text.replace('CurrentDungeonWindowFlowRunner','CurrentDungeonFragmentsRunner').replace('CurrentDungeonWindowAssetsValidation','CurrentDungeonFragmentsAssetsValidation').replace('dungeon-window-flow','dungeon-fragments')
    (project/'Assets/Editor/CurrentDungeonFragmentsValidation.cs').write_text(text,encoding='utf-8')
    (folder/'validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt),generator=identity(Path(__file__).resolve()),
        editor=identity(editor),runner=identity(runner),compiled_runner=identity(target),outputs=compiled,bindings=identity(bindings_path)),indent=2)+'\n',encoding='utf-8')
    print('Prepared five current native fragment imports and actual room-port rendering.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work.resolve())
