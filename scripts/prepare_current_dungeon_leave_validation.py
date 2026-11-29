"""Prepare the real current leave view with isolated local save/settlement flows."""
import argparse
import json
from pathlib import Path
import re
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory


def prepare(work,kind='leave'):
    if kind not in ('leave','purchase'):raise ValueError('Select a reviewed native dungeon validation')
    title=kind.title();prefab='DailyDungeonConfirmEnterPanel' if kind=='leave' else 'DailyDungeonBuyCountDialog'
    work=work_directory(work);folder=work/('current-dungeon-'+kind);project=work/'movement-effects-unity'
    (work/('dungeon-'+kind+'-result.json')).write_text('{"passed":false,"pending":true}\n',encoding='utf-8')
    picture=work/('current-dungeon-'+kind+'.png')
    if picture.is_file():picture.unlink()
    receipt=folder/'source-manifest.json';proof=json.loads(receipt.read_bytes());outputs={r['path']:r for r in proof['outputs']}
    canonical={}
    isolated_aliases={}
    for relative in ('current-dungeon-route/window-validation-inputs.json','current-dungeon-route/room-validation-inputs.json'):
        isolated_aliases.update(json.loads((work/relative).read_bytes()).get('aliases',{}))
    for name in ('current-room-source-manifest.json','current-window-source-manifest.json','current-fragments-source-manifest.json','current-leave-source-manifest.json'):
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
    area='World' if kind=='leave' else 'Home'
    source=ROOT/('unity/Assets/Game/Runtime/Presentation/'+area+'/OfficialDungeon'+title+'View.cs')
    target=project/('Assets/CurrentDungeonImageConsumers/OfficialDungeon'+title+'View.cs')
    shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
    runtime=[dict(source=identity(source),compiled=identity(target))]
    if kind=='purchase':
        for name in ('HomeCountControlsUI','HomeCurrencyWindowsUI'):
            original=ROOT/'unity/Assets/Game/Runtime/Official'/name;destination=project/'Assets/CurrentDungeonPurchaseSources'/name
            for item in original.rglob('*'):
                if not item.is_file():continue
                target=destination/item.relative_to(original);target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(item,target)
                runtime.append(dict(source=identity(item),compiled=identity(target)))
        assembly=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonImageConsumers.asmdef'
        data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|{'UniTask','Zjcs.Official.HomeCountControlsUI','Zjcs.Official.HomeCurrencyWindowsUI'})
        assembly.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8');compiled.append(identity(assembly))
        for assembly in (project/'Assets/Editor').glob('*.asmdef'):
            data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Official.HomeCountControlsUI','Zjcs.Official.HomeCurrencyWindowsUI'})
            assembly.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8');compiled.append(identity(assembly))
        original=ROOT/proof['language_font']['path'];target=project/Path(proof['language_font']['path']).relative_to('unity')
        if identity(original)!=proof['language_font']:raise ValueError('Current native language font changed')
        shutil.copyfile(original,target);compiled.append(identity(target))
    binding_path=folder/'bindings-source-manifest.json';binding=json.loads(binding_path.read_bytes());row=binding['output']
    source=ROOT/row['staged']['path']
    if identity(source)!=row['staged']:raise ValueError('Current leave view fields changed')
    target=project/Path(row['path']).relative_to('unity');shutil.copyfile(source,target);compiled.append(identity(target))
    fixture=dict(transforms=sum(next(iter(r)) in ('Transform','RectTransform') for r in json.loads((ROOT/proof['source']['path']).read_bytes())['documents'].values()))
    (work/('dungeon-'+kind+'-fixture.json')).write_text(json.dumps(fixture),encoding='utf-8')
    editor=ROOT/('scripts/fixtures/current_dungeon_'+kind+'_assets_validation.cs');shutil.copyfile(editor,project/('Assets/Editor/CurrentDungeon'+title+'AssetsValidation.cs'))
    runner=ROOT/('scripts/fixtures/current_dungeon_'+kind+'_validation.cs');target=project/('Assets/CurrentDungeonImageConsumers/CurrentDungeon'+title+'Runner.cs');shutil.copyfile(runner,target)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeon'+title+'Validation').replace('CurrentDungeonWindowFlowRunner','CurrentDungeon'+title+'Runner')
    text=text.replace('CurrentDungeonWindowAssetsValidation','CurrentDungeon'+title+'AssetsValidation').replace('dungeon-window-flow','dungeon-'+kind)
    (project/('Assets/Editor/CurrentDungeon'+title+'Validation.cs')).write_text(text,encoding='utf-8')
    consumers=[]
    if kind=='leave':
        consumers=[identity(ROOT/'unity/Assets/Game/Runtime/Presentation/Home'/name) for name in ('HomeHudView.Dungeons.cs','HomeHudView.Travel.cs')]
    (folder/'validation-inputs.json').write_text(json.dumps(dict(source=identity(receipt),bindings=identity(binding_path),generator=identity(Path(__file__).resolve()),
        editor=identity(editor),runner=identity(runner),compiled_runner=identity(target),runtime=runtime,outputs=compiled,aliases=aliases,consumers=consumers),indent=2)+'\n',encoding='utf-8')
    print('Prepared current native',kind,'view:',len(compiled),'assets and actual local runtime verification.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--kind',choices=('leave','purchase'),default='leave');args=parser.parse_args();prepare(args.work.resolve(),args.kind)
