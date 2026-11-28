"""Stage the actual current Boss bar and unchanged original UI as a differential oracle."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import work_directory, identity
from prepare_current_boss_health import RECEIPT


def fingerprint(proof):
    return hashlib.sha256(json.dumps(proof,sort_keys=True).encode()).hexdigest()


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity'
    proof=json.loads((work/RECEIPT.name).read_bytes())
    from current_boss_health_integration import stage as integrate
    proof=integrate(work,proof)
    proof['validation_inputs']=[identity(ROOT/path) for path in (
        'scripts/fixtures/current_boss_health_validation.cs',
        'scripts/prepare_current_boss_health_validation.py',
        'scripts/fixtures/current_native_speed_integration_validation.cs',
        'scripts/templates/SystemMessageFontBinding.cs',
        'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleNativeBossHealth.cs')]
    resources=[ROOT/'unity/Assets/Game/Resources/Combat'/name for name in (
        'unit-bars-runtime.json','unit-bars-runtime-source-manifest.json','battle-status-icons.json')]
    proof['integration']['resources']=[identity(path)for path in resources]
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    for row in proof['outputs']:
        source=ROOT/row['staged'];raw=source.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Changed staged Boss output: '+row['path'])
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    for path in resources:
        target=project/path.relative_to(ROOT/'unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        shutil.copyfile(Path(str(path)+'.meta'),Path(str(target)+'.meta'))
    projection='Assets/Game/Runtime/Presentation/Combat/OfficialBattleNativeBossHealth.cs'
    shutil.copyfile(ROOT/'unity'/projection,project/projection)
    for name in ('OfficialBattleHudView.cs','OfficialBattleHudRenderer.cs'):
        shutil.copyfile(ROOT/'unity/Assets/Game/Runtime/Presentation/Combat'/name,project/'Assets/Game/Runtime/Presentation/Combat'/name)
    font_binding=Path('Assets/Game/Runtime/Official/SystemMessages/SystemMessageFontBinding.cs')
    shutil.copyfile(ROOT/'unity'/font_binding,project/font_binding)
    target=project/'Assets/Game/Validation/CurrentBossHealth';target.mkdir(parents=True,exist_ok=True)
    source=OfficialSource().prepared_path/'official-code/client-source/FightBossHpAndShieldBar.cs'
    original=source.read_text('utf-8-sig')
    original=re.sub(r'^using (?:Common|Framework.DependencyInjection);\n','',original,flags=re.M)
    original=re.sub(r'^\s*\[Inject\]\n','\n',original,flags=re.M)
    aliases='''using Object=UnityEngine.Object;
using UIBase=Zjcs.Official.ProfessionUI.UIBase;
using MultiLanguageText=Zjcs.Official.WorldUI.WorldMultiLanguageText;
using BattleHpAndShieldHandle=Zjcs.Official.BattleBossUI.BattleHpAndShieldHandle;
using DoubleUtils=Zjcs.Official.BattleBossUI.DoubleUtils;
'''
    (target/'OriginalBossHealthReference.cs').write_text('namespace OriginalBossHealthReference\n{\n'+aliases+original+'\n}\n',encoding='utf-8')
    shutil.copyfile(ROOT/'scripts/fixtures/current_boss_health_validation.cs',target/'CurrentBossHealthValidationRunner.cs')
    (target/'CurrentBossHealthValidation.asmdef').write_text(json.dumps(dict(name='CurrentBossHealthValidation',references=[
        'Zjcs.Presentation.Combat','Zjcs.Combat.Official','Zjcs.Official.BattleBossUI','Zjcs.Official.ProfessionUI',
        'Zjcs.Official.WorldUI','Zjcs.Official.SystemMessages','Zjcs.Offline.Progression','Unity.ugui','Unity.TextMeshPro']),indent=2)+'\n',encoding='utf-8')
    editor=project/'Assets/Editor'
    text=(ROOT/'scripts/fixtures/current_native_speed_integration_editor.cs').read_text('utf-8-sig').replace(
        'CurrentNativeSpeedIntegrationValidation','CurrentBossHealthValidation').replace('native-speed-integration','boss-health')
    text=text.replace('runner.Completed=Finish;', '''runner.Completed=failure=>{
                    UnityEngine.Object.Destroy(runner.gameObject);
                    if(failure!=null){Finish(failure);return;}
                    var regression=new GameObject("Actual speed/controller/profile regression").AddComponent<CurrentNativeSpeedIntegrationValidationRunner>();
                    regression.Completed=Finish;
                };''')
    (editor/'CurrentBossHealthValidation.cs').write_text(text,encoding='utf-8')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes())
    data['references']=sorted(set(data['references'])|{'CurrentBossHealthValidation','Zjcs.Official.BattleBossUI'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    (work/'boss-health-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    (work/'boss-health-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting native Boss health differential/lifecycle/raster checks.'))+'\n',encoding='utf-8')
    print('Prepared actual current Boss health prefab and original source differential checks.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work.resolve())
