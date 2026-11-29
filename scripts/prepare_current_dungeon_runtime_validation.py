"""Stage current dungeon data with the existing complete rules/save acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_hud_images_validation import copy_asset_closure


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity';folder=work/'current-dungeon-data'
    proof=json.loads((folder/'runtime-source-manifest.json').read_bytes())
    for row in proof['outputs']:
        source=ROOT/row['staged']['path']
        if identity(source)!=row['staged']:raise ValueError('Current staged dungeon validation bytes changed')
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,target)
        meta=Path(str(ROOT/row['path'])+'.meta')
        if meta.exists():shutil.copyfile(meta,Path(str(target)+'.meta'))
    editor=project/'Assets/CurrentDungeonRuntimeRules/Editor';editor.mkdir(parents=True,exist_ok=True);inputs=[]
    for source in (ROOT/'unity/Assets/Game/Editor').glob('DailyDungeonModuleRuleAcceptance*.cs'):
        text=source.read_text('utf-8-sig')
        if source.name=='DailyDungeonModuleRuleAcceptance.cs':
            anchor='                ProjectTools.Validate();'
            if text.count(anchor)!=1:raise ValueError('Review the original dungeon rule fixture setup')
            text=text.replace(anchor,'                // The isolated project compiles its actual runtime dependencies before this entry.\n                CurrentDungeonRuntimeDataValidation.Check();')
        (editor/source.name).write_text(text,encoding='utf-8');inputs.append(identity(source))
    refs=['Zjcs.Combat.Official','Zjcs.Offline.World','Zjcs.Offline.State','Zjcs.Offline.Progression','Zjcs.Offline.Equipment','Zjcs.Offline.Skills']
    (editor/'CurrentDungeonRuntimeRules.asmdef').write_text(json.dumps(dict(name='CurrentDungeonRuntimeRulesValidation',references=refs,includePlatforms=['Editor']),indent=2)+'\n',encoding='utf-8')
    shutil.copyfile(ROOT/'scripts/fixtures/current_dungeon_runtime_data_validation.cs',editor/'CurrentDungeonRuntimeDataValidation.cs')
    from official_source import OfficialSource
    original=OfficialSource().prepared_path/'official-code/common-source/Common/AchievementInfo.cs'
    OfficialSource().verify_code_files([original]);text=original.read_text('utf-8-sig')
    start=text.index('public static long GetGenerateCycleValue(int index, long[] values)');begin=text.index('{',start);end=begin+1;depth=1
    while depth:
        depth+=(text[end]=='{')-(text[end]=='}');end+=1
    (editor/'CurrentDungeonAchievementOriginalFormula.cs').write_text('public static class CurrentDungeonAchievementOriginalFormula\n{\n'+text[start:end]+'\n}\n',encoding='utf-8')
    inputs.append(identity(original))
    seeds=[ROOT/'unity/Assets/Game/Resources/Character/OfficialCharacterAssetCatalog.asset',ROOT/'unity/Assets/Game/Resources/Equipment/OfficialEquipmentAssetCatalog.asset']
    seeds.extend(ROOT/'unity/Assets/Game/Resources/Equipment'/name for name in ('gem-forge-rules.json','gem-forge-source-manifest.json'))
    # The production character loader resolves these rule packs by Resources
    # address, so serialized asset pointers alone do not describe this closure.
    packs=ROOT/'unity/Assets/Game/Resources/Combat/passive-property-packs.json';seeds.append(packs)
    for key in json.loads(packs.read_bytes())['resources']:
        if '..'in key or key.startswith(('/','\\')):raise ValueError('Invalid production passive pack resource address')
        for suffix in ('.json','-source-manifest.json'):
            seeds.append(ROOT/'unity/Assets/Game/Resources'/(key+suffix))
    copied=copy_asset_closure(project,seeds)
    inputs.extend(identity(path)for path in sorted(copied)if path.is_file())
    runner=ROOT/'scripts/fixtures/current_dungeon_runtime_flow_validation.cs'
    shutil.copyfile(runner,project/'Assets/CurrentDungeonImageConsumers/CurrentDungeonRuntimeFlowRunner.cs')
    wrapper=ROOT/'scripts/fixtures/current_dungeon_ui_images_editor.cs'
    text=wrapper.read_text('utf-8-sig').replace('CurrentDungeonUiImagesValidation','CurrentDungeonRuntimeFlowValidation')
    text=text.replace('CurrentDungeonUiImagesRunner','CurrentDungeonRuntimeFlowRunner').replace('dungeon-ui-images','dungeon-runtime-flow')
    text=text.replace('CurrentDungeonImagesValidation.Check();','').replace('current native dungeon images','current dungeon runtime data')
    (project/'Assets/Editor/CurrentDungeonRuntimeFlowValidation.cs').write_text(text,encoding='utf-8')
    inputs.extend([identity(runner),identity(wrapper)])
    (folder/'validation-inputs.json').write_text(json.dumps(dict(generator=identity(Path(__file__).resolve()),
        fixture=identity(ROOT/'scripts/fixtures/current_dungeon_runtime_data_validation.cs'),sources=inputs,
        configuration=identity(folder/'runtime-source-manifest.json')),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Prepared complete existing dungeon rules/save acceptance and',len(copied),'actual character/equipment dependencies.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
