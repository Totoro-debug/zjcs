"""Prepare the real current leave view with isolated local save/settlement flows."""
import argparse
import json
from pathlib import Path
import re
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-leave';project=work/'movement-effects-unity'
    picture=work/'current-dungeon-leave.png'
    if picture.is_file():picture.unlink()
    receipt=folder/'source-manifest.json';proof=json.loads(receipt.read_bytes());outputs={r['path']:r for r in proof['outputs']}
    canonical={}
    isolated_aliases={}
    for relative in ('current-dungeon-route/window-validation-inputs.json','current-dungeon-route/room-validation-inputs.json'):
        isolated_aliases.update(json.loads((work/relative).read_bytes()).get('aliases',{}))
    for name in ('current-room-source-manifest.json','current-window-source-manifest.json','current-fragments-source-manifest.json'):
        document=json.loads((ROOT/'assets/reference/dungeon-ui'/name).read_bytes())
        for row in document['installed_outputs']:
            if row['path'].endswith('.meta') and (ROOT/row['path'][:-5]).is_file():
                tokens=re.findall(r'^guid: ([a-f0-9]{32})$',(ROOT/row['path']).read_text(),re.M)
                if tokens:canonical[tokens[0]]=row['path'][:-5]
    compiled=[];aliases={}
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Current staged leave view changed')
        if row['path'].endswith('.meta'):continue
        meta=ROOT/outputs[row['path']+'.meta']['staged']['path'];token,=re.findall(r'^guid: ([a-f0-9]{32})$',meta.read_text(),re.M)
        if token in canonical and row['path']!=canonical[token]:
            original=ROOT/canonical[token]
            if source.read_bytes()!=original.read_bytes():raise ValueError('Shared current confirmation dependency differs')
            target=project/isolated_aliases.get(canonical[token],original.relative_to(ROOT/'unity').as_posix())
            if not target.is_file() or target.read_bytes()!=source.read_bytes():raise ValueError('Import current shared dependency first')
            aliases[row['path']]=target.relative_to(project).as_posix()
        else:
            target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(source,target);shutil.copyfile(meta,Path(str(target)+'.meta'))
        compiled.append(identity(target))
    source=ROOT/'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonLeaveView.cs'
    target=project/'Assets/CurrentDungeonImageConsumers/OfficialDungeonLeaveView.cs'
    shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
    runtime=[dict(source=identity(source),compiled=identity(target))]
    binding_path=folder/'bindings-source-manifest.json';binding=json.loads(binding_path.read_bytes());row=binding['output']
    source=ROOT/row['staged']['path']
    if identity(source)!=row['staged']:raise ValueError('Current leave view fields changed')
    target=project/Path(row['path']).relative_to('unity');shutil.copyfile(source,target);compiled.append(identity(target))
    fixture=dict(transforms=sum(next(iter(r)) in ('Transform','RectTransform') for r in json.loads((ROOT/proof['source']['path']).read_bytes())['documents'].values()))
    (work/'dungeon-leave-fixture.json').write_text(json.dumps(fixture),encoding='utf-8')
    editor=ROOT/'scripts/fixtures/current_dungeon_leave_assets_validation.cs';shutil.copyfile(editor,project/'Assets/Editor/CurrentDungeonLeaveAssetsValidation.cs')
    runner=ROOT/'scripts/fixtures/current_dungeon_leave_validation.cs';target=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonLeaveRunner.cs';shutil.copyfile(runner,target)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeonLeaveValidation').replace('CurrentDungeonWindowFlowRunner','CurrentDungeonLeaveRunner')
    text=text.replace('CurrentDungeonWindowAssetsValidation','CurrentDungeonLeaveAssetsValidation').replace('dungeon-window-flow','dungeon-leave')
    (project/'Assets/Editor/CurrentDungeonLeaveValidation.cs').write_text(text,encoding='utf-8')
    (folder/'validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt),bindings=identity(binding_path),generator=identity(Path(__file__).resolve()),
        editor=identity(editor),runner=identity(runner),compiled_runner=identity(target),runtime=runtime,outputs=compiled,aliases=aliases),indent=2)+'\n',encoding='utf-8')
    print('Prepared current native leave view:',len(compiled),'assets and actual local callback/save/settlement verification.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);prepare(parser.parse_args().work.resolve())
