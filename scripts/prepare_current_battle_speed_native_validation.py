"""Stage complete native speed payloads and real Play Mode source-flow checks."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
from official_apk import ROOT
from prepare_current_battle_hud import work_directory


def fingerprint(proof):
    fixture=ROOT/'scripts/fixtures/current_battle_speed_native_validation.cs'
    template=ROOT/'scripts/fixtures/current_battle_speed_unity_validation_editor.cs'
    data=dict(outputs=[dict(path=r['path'],sha256=r['sha256']) for r in proof['outputs']+proof['scripts']['outputs']],
        shared=proof['shared_resources'],fixture=hashlib.sha256(fixture.read_bytes()).hexdigest(),
        editor=hashlib.sha256(template.read_bytes()).hexdigest())
    context=proof.get('context')
    if context is not None:
        data['context']=dict(outputs=[dict(path=r['path'],sha256=r['sha256'])for r in context['outputs']],
            reference=context['reference'],fixture=hashlib.sha256((ROOT/'scripts/fixtures/current_battle_speed_context_checks.cs').read_bytes()).hexdigest())
    data['history']=dict(fixture=hashlib.sha256((ROOT/'scripts/fixtures/current_battle_speed_history_checks.cs').read_bytes()).hexdigest(),
        sources={path:hashlib.sha256((ROOT/path).read_bytes()).hexdigest()for path in (
            'unity/Assets/Game/Runtime/Offline/Progression/OfflineBattleSpeedProgress.cs',
            'unity/Assets/Game/Runtime/Offline/Progression/OfflineMainlineProgressSession.cs')})
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()


def prepare(work):
    work=work_directory(work);project=work/'movement-effects-unity'
    proof=json.loads((work/'current-speed-ui-native-source-manifest.json').read_bytes())
    context=json.loads((work/'current-speed-context-source-manifest.json').read_bytes());proof['context']=context
    from validation_assemblies import stage_runtime_modules
    stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',['Zjcs.Offline.Progression'])
    for row in proof['outputs']+proof['scripts']['outputs']+context['outputs']:
        source=ROOT/row['staged'];target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    target=project/'Assets/Game/Validation/CurrentNativeSpeed';target.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ROOT/'scripts/fixtures/current_battle_speed_native_validation.cs',target/'CurrentBattleSpeedNativeValidationRunner.cs')
    shutil.copyfile(ROOT/'scripts/fixtures/current_battle_speed_context_checks.cs',target/'CurrentBattleSpeedContextChecks.cs')
    shutil.copyfile(ROOT/'scripts/fixtures/current_battle_speed_history_checks.cs',target/'CurrentBattleSpeedHistoryChecks.cs')
    shutil.copyfile(ROOT/context['reference']['path'],target/'OriginalSpeedContextReference.cs')
    (target/'CurrentNativeSpeedValidation.asmdef').write_text(json.dumps(dict(name='CurrentNativeSpeedValidation',references=[
        'Zjcs.Official.BattleSpeedUI','Zjcs.Official.BattleHudUI','Zjcs.Official.WorldUI','Zjcs.Official.ProfessionUI',
        'Zjcs.Official.World.NativeLabelUI','Zjcs.Offline.BattleSpeedUI','Zjcs.Offline.Progression','Zjcs.Offline.State','CurrentSpeedValidation','Unity.ugui','Unity.TextMeshPro']),indent=2)+'\n',encoding='utf-8')
    template=(ROOT/'scripts/fixtures/current_battle_speed_unity_validation_editor.cs').read_text('utf-8-sig')
    template=template.replace('CurrentBattleSpeedUnityValidation','CurrentBattleSpeedNativeValidation').replace('speed-ui-','native-speed-ui-')
    template=template.replace('new Result{passed=failure==null,error=failure}',
        'new Result{passed=failure==null,error=failure,inputs=File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"native-speed-ui-input-sha256.txt")).Trim()}')
    template=template.replace('public bool passed;public string error;','public bool passed;public string error;public string inputs;')
    editor=project/'Assets/Editor';(editor/'CurrentBattleSpeedNativeValidation.cs').write_text(template,encoding='utf-8')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes());data['references']=sorted(set(data['references'])|{'CurrentNativeSpeedValidation'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    (work/'native-speed-ui-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting native speed Play Mode validation.'))+'\n',encoding='utf-8')
    (work/'native-speed-ui-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    print('Prepared current native speed Play Mode validation:',project,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);prepare(parser.parse_args().work.resolve())
