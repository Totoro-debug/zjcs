"""Validate current unit layouts in the production runtime and run Boss/speed regressions."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_unit_bars import RECEIPT


def fingerprint(proof):
    return hashlib.sha256(json.dumps(proof,sort_keys=True).encode()).hexdigest()


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity'
    proof=json.loads((work/RECEIPT.name).read_bytes())
    sources=[ROOT/name for name in (
        'scripts/fixtures/current_unit_bars_validation.cs','scripts/prepare_current_unit_bars_validation.py',
        'scripts/fixtures/current_boss_health_validation.cs','scripts/fixtures/current_native_speed_integration_validation.cs',
        'scripts/fixtures/current_native_speed_integration_editor.cs',
        'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleHudCatalog.cs',
        'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleUnitWorldHudView.cs',
        'unity/Assets/Game/Resources/Combat/UnitBar.shader')]
    proof['validation_inputs']=[identity(path)for path in sources]
    for row in proof['outputs']:
        path=ROOT/row['staged']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:raise ValueError('Restage changed unit output')
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
    for source in sources:
        if source.is_relative_to(ROOT/'unity'):
            destination=project/source.relative_to(ROOT/'unity');shutil.copyfile(source,destination)
            shutil.copyfile(Path(str(source)+'.meta'),Path(str(destination)+'.meta'))
    target=project/'Assets/Game/Validation/CurrentUnitBars';target.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(sources[0],target/'CurrentUnitBarsValidationRunner.cs')
    (target/'CurrentUnitBarsValidation.asmdef').write_text(json.dumps(dict(name='CurrentUnitBarsValidation',references=[
        'Zjcs.Presentation.Combat','Zjcs.Combat.Official','Unity.ugui']),indent=2)+'\n',encoding='utf-8')
    editor=project/'Assets/Editor'
    text=(ROOT/'scripts/fixtures/current_native_speed_integration_editor.cs').read_text('utf-8-sig').replace(
        'CurrentNativeSpeedIntegrationValidation','CurrentUnitBarsValidation').replace('native-speed-integration','unit-bars')
    text=text.replace('runner.Completed=Finish;', '''runner.Completed=failure=>{
        UnityEngine.Object.Destroy(runner.gameObject);
        if(failure!=null){Finish(failure);return;}
        var boss=new GameObject("Production native Boss regression").AddComponent<CurrentBossHealthValidationRunner>();
        boss.Completed=bossFailure=>{
            UnityEngine.Object.Destroy(boss.gameObject);
            if(bossFailure!=null){Finish(bossFailure);return;}
            var speed=new GameObject("Production speed/profile regression").AddComponent<CurrentNativeSpeedIntegrationValidationRunner>();
            speed.Completed=Finish;
        };
    };''')
    (editor/'CurrentUnitBarsValidation.cs').write_text(text,encoding='utf-8')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    data['references']=sorted(set(data['references'])|{'CurrentUnitBarsValidation','CurrentBossHealthValidation'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (work/'unit-bars-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    (work/'unit-bars-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting current unit health and production Boss/speed regressions.'))+'\n',encoding='utf-8')
    print('Prepared all 593 current unit layouts with production Boss/speed regressions.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
