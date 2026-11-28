"""Exercise current world-tip images through the production renderer and binding."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_hud_images_validation import prepare as prepare_hud, copy_asset_closure


def stage_runtime_rendering(project):
    editor=project/'Assets/Editor';runtime=project/'Assets/Game/Runtime/Presentation/Combat'
    for name in ('OfficialBattleHudCatalog','OfficialBattleHudGraphicBindings','OfficialBattleHudRenderer',
                 'OfficialBattleHudAnimationPlayer','OfficialBattleHudMaterialAssets','ActualBattleTimelineMaterialData',
                 'OfficialBattleWorldTips','OfficialBattleElementFeedback','OfficialBattleElementFeedbackCatalog','OfficialBattleNpcPortraitCatalog'):
        for suffix in ('.cs','.cs.meta'):
            source=editor/(name+suffix)
            if source.exists():shutil.move(source,runtime/source.name)
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    target=runtime/'Zjcs.Presentation.Combat.asmdef';assembly=json.loads(target.read_bytes())
    assembly['references']=sorted((set(assembly['references'])|set(data['references']))-{'Zjcs.Presentation.Combat'})
    target.write_text(json.dumps(assembly,indent=2)+'\n',encoding='utf-8')
    data['references']=sorted(set(data['references'])|{'Zjcs.Presentation.Combat'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')


def prepare(work):
    proof=json.loads((work/'current-world-tip-images-source-manifest.json').read_bytes())
    project=prepare_hud(work)
    staged={row['path']:ROOT/row['staged'] for row in proof['outputs']}
    config=json.loads(staged['unity/Assets/Game/Resources/Combat/world-tips.json'].read_bytes())
    base=ROOT/'unity/Assets/Official/Combat/ElementFeedback/Resources/Combat/ElementFeedback'
    pending=[ROOT/name for name in staged]
    for binding in config['bindings']:
        for row in binding['sprites']:
            pending.extend([base/(row['sprite']+'.asset'),base/(row['material']+'.mat')])
        for row in binding['texts']:
            pending.extend([base/(row['font']+'.asset'),base/(row['material']+'.mat')])
    copy_asset_closure(project,pending,staged)
    receipt=work/'assets/reference/battle-hud/current-world-tip-images-source-manifest.json'
    receipt.parent.mkdir(parents=True,exist_ok=True);receipt.write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
    editor=project/'Assets/Editor'
    for path in (ROOT/'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleWorldTips.cs',
                 ROOT/'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleElementFeedback.cs',
                 ROOT/'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleElementFeedbackCatalog.cs',
                 ROOT/'unity/Assets/Game/Editor/Combat/OfficialCurrentNativeImageValidation.cs'):
        shutil.copyfile(path,editor/path.name);shutil.copyfile(Path(str(path)+'.meta'),editor/(path.name+'.meta'))
    shutil.copyfile(ROOT/'scripts/fixtures/current_world_tip_images_validation.cs',editor/'CurrentWorldTipImagesValidation.cs')
    fixture=editor/'CurrentRoundUiValidation.cs';text=fixture.read_text('utf-8-sig')
    text=text.replace('CurrentHudImagesValidation.Check();','CurrentWorldTipImagesValidation.Check();')
    fixture.write_text(text,encoding='utf-8')
    stage_runtime_rendering(project)
    print('Prepared current native world-tip renderer/resource/animation validation:',project,flush=True)
    return project


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
