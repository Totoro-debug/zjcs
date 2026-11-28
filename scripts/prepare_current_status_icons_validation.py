"""Stage current status icons and run real status, unit, Boss and speed flows."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_hud_images_validation import copy_asset_closure
from prepare_current_status_icons import RECEIPT


def fingerprint(proof):return hashlib.sha256(json.dumps(proof,sort_keys=True).encode()).hexdigest()


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity'
    proof=json.loads((work/RECEIPT.name).read_bytes())
    seeds=[ROOT/'unity/Assets/Official/Combat/Status/Resources/Combat/Status/BattleStatusItem.prefab',
        ROOT/'unity/Assets/Game/Resources/Combat/BattleReport/report-texts.json']
    staged={row['path']:ROOT/row['staged']for row in proof['outputs']}
    closure=copy_asset_closure(project,seeds,staged)
    sources=[ROOT/name for name in (
        'scripts/fixtures/current_status_icons_validation.cs','scripts/prepare_current_status_icons_validation.py',
        'scripts/fixtures/current_unit_bars_validation.cs','scripts/fixtures/current_boss_health_validation.cs',
        'scripts/fixtures/current_native_speed_integration_validation.cs','scripts/fixtures/current_native_speed_integration_editor.cs',
        'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleHudCatalog.cs',
        'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleUnitWorldHudView.cs',
        'unity/Assets/Game/Editor/Combat/OfficialBattleHudAssetTools.cs')]
    proof['validation_inputs']=[identity(path)for path in sources+sorted(path for path in closure if path.relative_to(ROOT).as_posix()not in staged)]
    for row in proof['outputs']:
        path=ROOT/row['staged'];target=project/Path(row['path']).relative_to('unity')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Changed staged current status catalog')
        shutil.copyfile(path,target)
    for source in sources:
        if source.is_relative_to(ROOT/'unity/Assets/Game/Runtime'):
            target=project/source.relative_to(ROOT/'unity');shutil.copyfile(source,target)
            shutil.copyfile(Path(str(source)+'.meta'),Path(str(target)+'.meta'))
    target=project/'Assets/Game/Validation/CurrentStatusIcons';target.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(sources[0],target/'CurrentStatusIconsValidationRunner.cs')
    (target/'CurrentStatusIconsValidation.asmdef').write_text(json.dumps(dict(name='CurrentStatusIconsValidation',references=[
        'Zjcs.Presentation.Combat','Zjcs.Combat.Official','Zjcs.Official.WorldUI','Unity.TextMeshPro']),indent=2)+'\n',encoding='utf-8')
    editor=project/'Assets/Editor'
    text=(ROOT/'scripts/fixtures/current_native_speed_integration_editor.cs').read_text('utf-8-sig').replace(
        'CurrentNativeSpeedIntegrationValidation','CurrentStatusIconsValidation').replace('native-speed-integration','status-icons')
    text=text.replace('runner.Completed=Finish;', '''runner.Completed=failure=>{
        UnityEngine.Object.Destroy(runner.gameObject);
        if(failure!=null){Finish(failure);return;}
        var unit=new GameObject("Production unit health regression").AddComponent<CurrentUnitBarsValidationRunner>();
        unit.Completed=unitFailure=>{
            UnityEngine.Object.Destroy(unit.gameObject);
            if(unitFailure!=null){Finish(unitFailure);return;}
            var boss=new GameObject("Production native Boss regression").AddComponent<CurrentBossHealthValidationRunner>();
            boss.Completed=bossFailure=>{
                UnityEngine.Object.Destroy(boss.gameObject);
                if(bossFailure!=null){Finish(bossFailure);return;}
                var speed=new GameObject("Production speed/profile regression").AddComponent<CurrentNativeSpeedIntegrationValidationRunner>();
                speed.Completed=Finish;
            };
        };
    };''')
    (editor/'CurrentStatusIconsValidation.cs').write_text(text,encoding='utf-8')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    data['references']=sorted(set(data['references'])|{'CurrentStatusIconsValidation','CurrentUnitBarsValidation','CurrentBossHealthValidation'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (work/'status-icons-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    (work/'status-icons-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting current status and production unit/Boss/speed regressions.'))+'\n',encoding='utf-8')
    print('Prepared 787 current status entries and full unit/Boss/speed regressions.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
