"""Prepare native control imports, actual tab transitions and layout rendering."""
import argparse
import json
from pathlib import Path
import re
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-controls';project=work/'movement-effects-unity'
    receipt=folder/'source-manifest.json';proof=json.loads(receipt.read_bytes());rows={r['path']:r for r in proof['outputs']}
    canonical={};aliases={};isolated={};compiled=[]
    for name in ('window-validation-inputs.json','room-validation-inputs.json'):
        isolated.update(json.loads((work/'current-dungeon-route'/name).read_bytes()).get('aliases',{}))
    for name in ('current-room','current-window','current-fragments','current-leave','current-purchase'):
        document=json.loads((ROOT/'assets/reference/dungeon-ui'/(name+'-source-manifest.json')).read_bytes())
        for row in document['installed_outputs']:
            if row['path'].endswith('.meta') and (ROOT/row['path'][:-5]).is_file():
                tokens=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT/row['path']).read_text(),re.M)
                if tokens:canonical[tokens[0]]=row['path'][:-5]
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Current staged control changed')
        if row['path'].endswith('.meta'):continue
        meta=ROOT/rows[row['path']+'.meta']['staged']['path'];token,=re.findall(r'^guid: ([a-f0-9]{32})$',meta.read_text(),re.M)
        if token in canonical and canonical[token]!=row['path']:
            original=ROOT/canonical[token]
            if original.read_bytes()!=source.read_bytes():raise ValueError('Shared current control dependency differs')
            target=project/isolated.get(canonical[token],original.relative_to(ROOT/'unity').as_posix())
            if not target.is_file() or target.read_bytes()!=source.read_bytes():raise ValueError('Import current shared control dependency first')
            aliases[row['path']]=target.relative_to(project).as_posix()
        else:
            target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target);shutil.copyfile(meta,Path(str(target)+'.meta'))
        compiled.append(identity(target))
    source=ROOT/proof['language_font']['path'];target=project/Path(proof['language_font']['path']).relative_to('unity')
    if identity(source)!=proof['language_font']:raise ValueError('Current native language font changed')
    shutil.copyfile(source,target);compiled.append(identity(target));runtime=[]
    for name in ('WorldTabItem','WorldTabAnimatorTransition','WorldTabGroup','WorldTabTransition','WorldLayoutElementClamper'):
        source=ROOT/'unity/Assets/Game/Runtime/Official/WorldUI'/(name+'.cs');target=project/source.relative_to(ROOT/'unity')
        shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
        runtime.append(dict(source=identity(source),compiled=identity(target)))
    fixture=dict(prefabs=[dict(name=r['name'],transforms=r['transforms']) for r in proof['prefabs']])
    (work/'dungeon-controls-fixture.json').write_text(json.dumps(fixture,indent=2)+'\n',encoding='utf-8')
    editor=ROOT/'scripts/fixtures/current_dungeon_controls_assets_validation.cs';shutil.copyfile(editor,project/'Assets/Editor/CurrentDungeonControlsAssetsValidation.cs')
    runner=ROOT/'scripts/fixtures/current_dungeon_controls_validation.cs';target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonControlsRunner.cs';shutil.copyfile(runner,target)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeonControlsValidation').replace('CurrentDungeonWindowFlowRunner','CurrentDungeonControlsRunner')
    text=text.replace('CurrentDungeonWindowAssetsValidation','CurrentDungeonControlsAssetsValidation').replace('dungeon-window-flow','dungeon-controls')
    (project/'Assets/Editor/CurrentDungeonControlsValidation.cs').write_text(text,encoding='utf-8')
    (folder/'validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt),generator=identity(Path(__file__).resolve()),editor=identity(editor),runner=identity(runner),
        compiled_runner=identity(target),runtime=runtime,outputs=compiled,aliases=aliases),indent=2)+'\n',encoding='utf-8')
    print('Prepared current native controls:',len(fixture['prefabs']),'prefabs;',len(compiled),'dependencies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work.resolve())
