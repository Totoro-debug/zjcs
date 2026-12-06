"""Install the existing currency selection only after the affected UI passes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from prepare_current_884_home_currency_validation import CATALOG, FIXTURE, HUD

RECEIPT = 'assets/reference/home-currency-current-rules-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    plan_path, code_path = work / 'home-currency-plan.json', work / 'home-currency-code-overlay.json'
    plan, code = (json.loads(p.read_bytes()) for p in (plan_path, code_path))
    focused_path = work / 'focused-currency-overlay.json'
    focused = json.loads(focused_path.read_bytes())
    condition = json.loads((work / 'condition-result.json').read_bytes())
    hud = json.loads((work / 'hud-compile/result.json').read_bytes())
    exit_record = json.loads((work / 'focused-currency-unity-exit.json').read_text('utf-8-sig'))
    visual = json.loads((work / 'home-currency-visual-inspection.json').read_bytes())
    assert code['plan_sha256'] == focused['plan_sha256'] == condition['plan_sha256'] == sha(plan_path)
    assert focused['code_overlay_sha256'] == sha(code_path)
    assert plan['validation_required'] and plan['format_changed'] and not plan['installed']
    assert condition['output'] == focused['payload_sha256'] == plan['output']['sha256']
    assert condition['result'].startswith('CURRENT_HOME_CURRENCY_CONDITIONS_PASSED:')
    for path, digest in condition['sources'].items():
        assert sha(ROOT / path) == digest, ('Condition test source changed', path)
    project = work / 'focused-unity'
    assert Path(exit_record['project']).resolve() == project.resolve() and exit_record['exit_code'] == 0
    log = (work / 'focused-currency-unity.log').read_text('utf8', errors='replace')
    assert 'HOME_CURRENCY_WINDOWS_NATIVE_PASSED' in log and 'HOME_MONEY_QUICK_BUY_PASSED' in log
    assert 'HOME_CURRENCY_WINDOW_SERVICES_PASSED' in log
    assert hud['focused_overlay_sha256'] == sha(focused_path) and hud['candidate_sha256'] == code['outputs'][HUD]['sha256']
    assert hud['result'] == 'Unity Roslyn production HUD compilation passed'
    assert sha(work / 'hud-compile/Zjcs.Presentation.Home.dll') == hud['output_sha256']
    refs = list((project / 'Library/Bee/artifacts').glob('*.dag/Zjcs.Offline.HomeUI.ref.dll'))
    assert len(refs) == 1 and sha(refs[0]) == hud['home_ui_reference_sha256']
    assert sha(project / Path(CATALOG).relative_to('unity')) == code['outputs'][CATALOG]['sha256']
    assert sha(project / Path(plan['output']['path']).relative_to('unity')) == plan['output']['sha256']
    assert sha(project / 'Assets/HomeCurrencyWindowsNativeValidation/HomeCurrencyWindowsNativeValidation.cs') == focused['fixture_sha256']
    assert visual['reviewed'] is True and visual['screenshots']
    for path, digest in visual['screenshots'].items():
        assert Path(path).is_relative_to(work) and sha(Path(path)) == digest
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in {**plan['inputs'], **plan['code_inputs']}.items():
        assert path not in dirty and sha(ROOT / path) == digest, ('Changed source', path)
    for path, record in code['outputs'].items():
        assert path not in dirty and sha(ROOT / path) == record['before'], ('Changed code', path)
        assert sha(work / 'candidate-code' / path) == record['sha256']
    target = plan['output']['path']
    assert target not in dirty and target + '.meta' not in dirty
    assert sha(ROOT / target) == plan['output']['previous_sha256']
    assert sha(ROOT / (target + '.meta')) == plan['output']['meta_sha256']
    staged = ROOT / plan['staged']['path']
    assert sha(staged) == plan['output']['sha256']
    tools = ('scripts/stage_current_884_home_currency_rules.py', 'scripts/prepare_current_884_home_currency_validation.py',
        'scripts/prepare_focused_home_currency_unity.py', 'scripts/repair_focused_home_currency_asmrefs.py',
        'scripts/repair_focused_home_currency_shader_includes.py',
        'scripts/repair_focused_home_currency_runtime_resources.py',
        'scripts/update_focused_home_currency_fixture.py',
        'scripts/test_current_884_home_currency_conditions.py', 'scripts/test_focused_home_currency_unity.ps1',
        'scripts/test_current_884_home_currency_hud_compile.py', 'scripts/run_on_validation_desktop.py',
        'scripts/fixtures/current_884_home_currency_condition_validation.cs',
        'scripts/install_current_884_home_currency_rules.py')
    receipt = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'], inputs=plan['inputs'],
        code_inputs=plan['code_inputs'], native_tables=plan['native_tables'], native_colors=plan['native_colors'],
        schemas=plan['schemas'], selection=plan['selection'], required_conditions=plan['required_conditions'],
        changed_records=plan['changed_records'], output=plan['output'],
        code_outputs=code['outputs'], tools={path: sha(ROOT / path) for path in tools},
        validation=dict(required=True, completed=True, conditions='Five changed entries, level/map truth table',
            unity='Actual native windows, simulated pointer input, purchase and isolated profile restoration',
            production_hud='Unity Roslyn compilation with actual production source and candidate shared catalog',
            snapshot_commit=hud['snapshot_commit'], visual_reviewed=True),
        operation='Replace the already installed quick-buy selection and related current settings and colors. Reuse the shared home condition evaluator for the new composite purchase conditions; preserve the existing resource path, GUID and selection. Do not convert new unrelated quick-buy items.')
    (ROOT / target).write_bytes(staged.read_bytes())
    for path in (CATALOG, HUD, FIXTURE):
        (ROOT / path).write_bytes((work / 'candidate-code' / path).read_bytes())
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Installed validated current home currency rules and shared condition binding.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    install(parser.parse_args().work)
