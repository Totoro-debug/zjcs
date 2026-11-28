"""Stage the actual complete combat presentation assembly for focused speed UI checks."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import work_directory
from validation_assemblies import stage_runtime_modules


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity'
    if not (project/'Assets/Editor/RoundUiValidation.asmdef').exists():
        from prepare_current_hud_images_validation import prepare as prepare_hud
        from prepare_current_world_tip_images_validation import stage_runtime_rendering
        prepare_hud(work);stage_runtime_rendering(project)
    # Remove only this fixture's earlier declaration-only timeline extraction.
    # The complete production assembly now owns these same serializable classes.
    for suffix in ('.cs','.cs.meta'):
        path=project/'Assets/Game/Runtime/Presentation/Combat'/('ActualBattleTimelineMaterialData'+suffix)
        if path.is_file():path.unlink()
    selected=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',['Zjcs.Presentation.Combat'])
    target=project/'Assets/Game/Validation/CurrentSpeed';target.mkdir(parents=True,exist_ok=True)
    for name in ('OfficialSpeedReference.cs','SourceCurrentSpeedData.cs'):shutil.copyfile(work/name,target/name)
    shutil.copyfile(ROOT/'scripts/fixtures/current_battle_speed_unity_validation.cs',target/'CurrentBattleSpeedUnityValidationRunner.cs')
    (target/'CurrentSpeedValidation.asmdef').write_text(json.dumps(dict(name='CurrentSpeedValidation',references=[
        'Zjcs.Presentation.Combat','Zjcs.Combat.Official','Unity.ugui','Unity.TextMeshPro']),indent=2)+'\n',encoding='utf-8')
    editor=project/'Assets/Editor';shutil.copyfile(ROOT/'scripts/fixtures/current_battle_speed_unity_validation_editor.cs',editor/'CurrentBattleSpeedUnityValidation.cs')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    data['references']=sorted(set(data['references'])|{'CurrentSpeedValidation','Zjcs.Presentation.Combat'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    (work/'speed-ui-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting the staged actual speed widget/controller flow.'))+'\n',encoding='utf-8')
    print('Prepared actual speed widget/controller validation with',len(selected),'production runtime assemblies:',project,flush=True)
    return project


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
