"""Stage the current complete status prefab and a real Play Mode lifecycle check."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_round_ui_validation import stage
from prepare_current_hud_images_validation import copy_asset_closure


def prepare(work):
    proof=json.loads((work/'current-status-item-source-manifest.json').read_bytes())
    project=stage(work)
    outputs={row['path']:ROOT/row['staged'] for row in proof['outputs']}
    images=json.loads((ROOT/'assets/reference/battle-hud/current-images-source-manifest.json').read_bytes())
    icon,=[row for row in images['bindings'] if row['file'].startswith('P_Attack-')]
    icon_sprite,=[row for row in images['sprites'] if row['identity']==icon['original']]
    prefab=ROOT/'unity/Assets/Official/Combat/Status/Resources/Combat/Status/BattleStatusItem.prefab'
    seeds=[prefab,ROOT/icon_sprite['path'],ROOT/'unity/Assets/Game/Resources/Combat/BattleReport/report-texts.json']
    copy_asset_closure(project,seeds,outputs)
    for name,source in outputs.items():
        target=project/Path(name).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
        meta=ROOT/(name+'.meta')
        if not name.endswith('.meta') and name+'.meta' not in outputs and meta.exists():shutil.copyfile(meta,Path(str(target)+'.meta'))
    editor=project/'Assets/Editor'
    shutil.copyfile(ROOT/'scripts/fixtures/current_world_status_item_validation.cs',editor/'CurrentWorldStatusItemValidation.cs')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    definition_path=next((ROOT/'unity/Assets/Game/Runtime/Official/Combat').glob('*.asmdef'))
    combat=json.loads(definition_path.read_bytes())['name']
    data['references']=sorted(set(data['references'])|{'Unity.TextMeshPro',combat})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    fixture=editor/'CurrentRoundUiValidation.cs';text=fixture.read_text('utf-8-sig')
    anchor='var assets = Resources.Load<BattleRoundPortraitAssets>("Combat/RoundUI/PortraitAssets");'
    if text.count(anchor)!=1:raise ValueError('Review the current round flow entry')
    fixture.write_text(text.replace(anchor,'CurrentWorldStatusItemValidation.Check();\n        '+anchor),encoding='utf-8')
    (work/'status-item-fixture.json').write_text(json.dumps(dict(icon=icon_sprite['path'].removeprefix('unity/'),objects=len(proof['objects'])),indent=2)+'\n',encoding='utf-8')
    print('Prepared current status icon and real Play Mode count/resource/restore flow:',project,flush=True)
    return project


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
