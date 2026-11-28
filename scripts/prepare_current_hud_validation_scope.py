"""Stage native HUD preview ownership checks alongside the actual controller regression."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_current_battle_hud import work_directory, identity
from validation_assemblies import stage_runtime_modules


def prepare(work):
    work = work_directory(work)
    project = work / 'movement-effects-unity'
    editor = project / 'Assets/Editor'
    if not (editor / 'CurrentNativeSpeedIntegrationValidation.cs').is_file():
        raise ValueError('Prepare the current native speed integration project first')
    modules = stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Presentation.Combat'])
    inputs = [
        ROOT / 'unity/Assets/Game/Editor/Combat/OfficialBattleHudValidationScope.cs',
        ROOT / 'scripts/fixtures/current_hud_validation_scope.cs',
        ROOT / 'scripts/fixtures/current_native_speed_integration_editor.cs',
        ROOT / 'scripts/fixtures/current_native_speed_integration_validation.cs',
        Path(__file__).resolve(),
        ROOT / 'unity/Assets/Game/Editor/Combat/Zjcs.Editor.Combat.asmdef',
    ]
    helper = project / 'Assets/Game/Editor/NativeHudScope'
    helper.mkdir(parents=True, exist_ok=True)
    for path in (editor / 'OfficialBattleHudValidationScope.cs', editor / 'OfficialBattleHudValidationScope.cs.meta'):
        if path.is_file():
            path.unlink()
    shutil.copyfile(inputs[0], helper / 'OfficialBattleHudValidationScope.cs')
    shutil.copyfile(inputs[5], helper / 'Zjcs.Editor.Combat.asmdef')
    shutil.copyfile(inputs[1], editor / 'CurrentHudValidationScopeRunner.cs')
    shutil.copyfile(inputs[3], project / 'Assets/Game/Validation/CurrentNativeSpeedIntegration/CurrentNativeSpeedIntegrationValidationRunner.cs')
    text = inputs[2].read_text('utf-8-sig').replace(
        'CurrentNativeSpeedIntegrationValidation', 'CurrentHudValidationScopeValidation').replace(
        'native-speed-integration', 'hud-validation-scope').replace(
        'CurrentHudValidationScopeValidationRunner', 'CurrentNativeSpeedIntegrationValidationRunner')
    old = ('var runner=new GameObject("Current speed controller and actual widget").AddComponent<CurrentNativeSpeedIntegrationValidationRunner>();\n'
           '                runner.Completed=Finish;')
    assert old in text
    text = text.replace(old, '''scopeCheck=CurrentHudValidationScopeRunner.Check();
                EditorApplication.update+=CheckScope;''')
    text = text.replace('    static void Finish(string failure)', '''    static System.Collections.IEnumerator scopeCheck;
    static void CheckScope()
    {
        try { if(scopeCheck.MoveNext()) return; }
        catch(Exception error) {
            EditorApplication.update-=CheckScope;
            (scopeCheck as IDisposable)?.Dispose();scopeCheck=null;
            Finish(error.ToString());return;
        }
        EditorApplication.update-=CheckScope;scopeCheck=null;
        var runner=new GameObject("Production speed integration regression").AddComponent<CurrentNativeSpeedIntegrationValidationRunner>();
        runner.Completed=Finish;
    }
    static void Finish(string failure)''')
    text = text.replace('ConfigureView();', '''try { CurrentHudValidationScopeRunner.CheckEditMode(); }
        catch(Exception error) { Finish(error.ToString()); return; }
        ConfigureView();''')
    (editor / 'CurrentHudValidationScopeValidation.cs').write_text(text, encoding='utf-8')
    definition = editor / 'RoundUiValidation.asmdef'
    data = json.loads(definition.read_bytes())
    data['references'] = sorted(set(data['references']) | {'Zjcs.Offline.Progression', 'Zjcs.Editor.Combat'})
    definition.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    sources = [identity(path) for path in inputs]
    for name in ('OfficialBattleNativeSpeed.cs', 'OfficialBattleSpeedFightHost.cs', 'OfficialBattleHudView.cs', 'OfficialBattleRuntimeController.cs'):
        sources.append(identity(ROOT / 'unity/Assets/Game/Runtime/Presentation/Combat' / name))
    sources.append(identity(ROOT / 'unity/Assets/Game/Runtime/Official/SystemMessages/SystemMessageFontBinding.cs'))
    fingerprint = hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()
    (work / 'hud-validation-scope-inputs.json').write_text(json.dumps(sources, indent=2) + '\n', encoding='utf-8')
    (work / 'hud-validation-scope-input-sha256.txt').write_text(fingerprint, encoding='utf-8')
    (work / 'hud-validation-scope-result.json').write_text(json.dumps(dict(passed=False, error='Awaiting native scene ownership and production regression.')) + '\n', encoding='utf-8')
    print('Prepared native HUD scene ownership checks with', len(modules), 'production assemblies.', flush=True)


def verify(work):
    work = work_directory(work)
    sources = json.loads((work / 'hud-validation-scope-inputs.json').read_bytes())
    for row in sources:
        if identity(ROOT / row['path']) != row:
            raise ValueError('Restage changed native HUD validation input: ' + row['path'])
    fingerprint = hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()
    result = json.loads((work / 'hud-validation-scope-result.json').read_bytes())
    if not result.get('passed') or result.get('inputs') != fingerprint:
        raise ValueError('Complete the exact native scene ownership and production controller regression first')
    return sources


def activate(work):
    sources = verify(work)
    base = ROOT / 'assets/reference/battle-hud'
    integration = base / 'current-native-speed-integration-source-manifest.json'
    messages = base / 'current-system-message-source-manifest.json'
    fonts = base / 'current-number-fonts-source-manifest.json'

    def write(path, data):
        path.write_bytes((json.dumps(data, ensure_ascii=False, indent=2) + '\n').replace('\n', '\r\n').encode())

    proof = json.loads(integration.read_bytes())
    selected = {row['path'] for row in sources}
    for row in proof['runtime']:
        current = identity(ROOT / row['path'])
        if row['path'] in selected:
            row.update(current)
        elif current != row:
            raise ValueError('Preserve an independently changed integration dependency: ' + row['path'])
    proof['scene_lifetime'] = dict(inputs=sources,
        scope='Preview scenes use the current native speed controls with an isolated in-memory player; actual controller/profile integration is checked separately in the same run.')
    write(integration, proof)
    proof = json.loads(messages.read_bytes())
    hud_receipt = ROOT / 'assets/reference/battle-hud/current-images-source-manifest.json'
    hud = json.loads(hud_receipt.read_bytes())
    if hud['manifest'] != proof['manifest'] or hud['apk_sha256'] != proof['apk_sha256']:
        raise ValueError('The shared HUD and native messages use different official inputs')
    for path, digest in proof['binding']['shared_resources'].items():
        if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != digest:
            raise ValueError('Preserve a changed native message dependency: ' + path)
    for row in proof['outputs']:
        if row['path'].endswith('/SystemMessageFontBinding.cs'):
            row.update(identity(ROOT / row['path']))
    for row in proof['inputs'] + proof['binding']['inputs']:
        if row['path'] in ('scripts/templates/SystemMessageFontBinding.cs', hud_receipt.relative_to(ROOT).as_posix()):
            row.update(identity(ROOT / row['path']))
    write(messages, proof)
    proof = json.loads(fonts.read_bytes())
    for row in proof['consumer_receipts']:
        if row['path'] == integration.relative_to(ROOT).as_posix():
            row.update(identity(integration))
    write(fonts, proof)
    from prepare_current_native_speed_integration import verify as verify_integration
    from prepare_current_battle_system_messages import verify as verify_messages
    from prepare_current_number_fonts import verify as verify_fonts
    verify_integration(); verify_messages(); verify_fonts()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--verify', action='store_true')
    parser.add_argument('--activate', action='store_true')
    args = parser.parse_args()
    (activate if args.activate else verify if args.verify else prepare)(args.work.resolve())
