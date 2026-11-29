"""Prepare current chest import, original SDK comparison and rendered sequence checks."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity, work_directory


def prepare(work):
    work=work_directory(work);folder=work/'current-dungeon-chests';project=work/'movement-effects-unity'
    proof_path=folder/'source-manifest.json';proof=json.loads(proof_path.read_bytes())
    (work/'dungeon-chests-result.json').write_text('{"passed":false,"pending":true}\n',encoding='utf-8')
    rows={row['path']:row for row in proof['outputs']};compiled=[]
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Current chest input changed')
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target);compiled.append(identity(target))
    runtime=[]
    for row in proof['runtime']:
        source=ROOT/row['path']
        if source.name=='DailyDungeonResultPlayerRowAdapter.cs':continue
        target=project/('Assets/CurrentDungeonImageConsumers/'+source.name) if source.name=='DailyDungeonChestCatalog.cs' else project/source.relative_to(ROOT/'unity')
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
        runtime.append(dict(source=identity(source),compiled=identity(target)))
    source=ROOT/'unity/Assets/Game/Runtime/Official/PartnersUI/Detail/AppearanceAnimData.cs';target=project/source.relative_to(ROOT/'unity')
    shutil.copyfile(source,target);shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'));runtime.append(dict(source=identity(source),compiled=identity(target)))
    for assembly in (project/'Assets/CurrentDungeonImageConsumers').glob('*.asmdef'):
        data=json.loads(assembly.read_bytes());data['references']=sorted(set(data['references'])|{'Zjcs.Offline.PartnersUI','Zjcs.Offline.ProfessionUI','Zjcs.Official.PartnersUI','Zjcs.Official.PartnerDetailUI'})
        assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode());compiled.append(identity(assembly))
    reference=[];fixture_rows=[]
    for row in proof['chests']:
        refs={}
        for key in ('reference_binary','reference_atlas'):
            source=ROOT/row[key]['path']
            if identity(source)!=row[key]:raise ValueError('Current original chest reference changed')
            target=project/'Assets/CurrentDungeonChestReference'/source.name;target.parent.mkdir(exist_ok=True);shutil.copyfile(source,target)
            reference.append(dict(source=identity(source),compiled=identity(target)));refs[key]=target.relative_to(project).as_posix()
        tex,=[value for value in proof['textures'] if value['chestId']==row['chestId']]
        fixture_rows.append(dict(row,**{key:refs[key] for key in refs},texture=tex['output'].removeprefix('unity/'),
                                 width=tex['width'],height=tex['height'],mips=tex['mips']))
    sequence={key:proof['sequence'][key] for key in ('mAnimDataList','mPlayOnEnable')}
    sequence['mPlayOnEnable']=bool(sequence['mPlayOnEnable'])
    fixture=dict(manifest=proof['manifest'],chests=fixture_rows,sequence=sequence)
    fixture_path=work/'dungeon-chests-fixture.json';fixture_path.write_text(json.dumps(fixture,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    editor=ROOT/'scripts/fixtures/current_dungeon_chests_assets_validation.cs';target=project/'Assets/Editor/CurrentDungeonChestsAssetsValidation.cs';shutil.copyfile(editor,target)
    runner=ROOT/'scripts/fixtures/current_dungeon_chests_validation.cs';compiled_runner=project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonChestsRunner.cs';shutil.copyfile(runner,compiled_runner)
    wrapper=project/'Assets/Editor/CurrentDungeonWindowFlowValidation.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonWindowFlowValidation','CurrentDungeonChestsValidation').replace('CurrentDungeonWindowFlowRunner','CurrentDungeonChestsRunner')
    text=text.replace('CurrentDungeonWindowAssetsValidation','CurrentDungeonChestsAssetsValidation').replace('dungeon-window-flow','dungeon-chests')
    target=project/'Assets/Editor/CurrentDungeonChestsValidation.cs';target.write_text(text,encoding='utf-8')
    document=dict(source=identity(proof_path),generator=identity(Path(__file__).resolve()),editor=identity(editor),runner=identity(runner),compiled_runner=identity(compiled_runner),
                  wrapper=identity(target),runtime=runtime,reference=reference,outputs=compiled,fixture=identity(fixture_path),
                  consumers=[identity(ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultPlayerRowAdapter.cs')])
    (folder/'validation-inputs.json').write_text(json.dumps(document,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Prepared current chest validation:',len(fixture_rows),'chests;',len(compiled),'runtime asset files.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    prepare(parser.parse_args().work.resolve())
