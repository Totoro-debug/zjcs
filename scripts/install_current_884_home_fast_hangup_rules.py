"""Install the verified current projection of the existing acceleration rules."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from prepare_current_884_fast_hangup_validation import CATALOG, FIXTURE
from stage_current_884_home_fast_hangup_rules import TARGET

RECEIPT = 'assets/reference/home-fast-hangup-current-rules-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    plan_path, overlay_path = work / 'home-fast-hangup-plan.json', work / 'fast-hangup-unity-overlay.json'
    plan, overlay = (json.loads(path.read_bytes()) for path in (plan_path, overlay_path))
    bindings = json.loads((work / 'fast-hangup-bindings-result.json').read_bytes())
    exit_record = json.loads((work / 'fast-hangup-unity-exit.json').read_text('utf-8-sig'))
    visual = json.loads((work / 'fast-hangup-visual-inspection.json').read_bytes())
    assert plan['validation_required'] and plan['format_changed'] and not plan['installed']
    assert overlay['plan_sha256'] == bindings['plan_sha256'] == sha(plan_path)
    assert overlay['payload_sha256'] == bindings['candidate_sha256'] == plan['output']['sha256']
    project = work / 'focused-unity'
    assert Path(exit_record['project']).resolve() == project.resolve() and exit_record['exit_code'] == 0
    log = (work / 'fast-hangup-unity.log').read_text('utf8', errors='replace')
    assert 'HOME_FAST_HANGUP_NATIVE_PASSED' in log and 'Shader error' not in log
    assert sha(project / Path(TARGET).relative_to('unity')) == plan['output']['sha256']
    assert sha(project / 'Assets/HomeFastHangUpNativeValidation/HomeFastHangUpNativeValidation.cs') == overlay['fixture_copy_sha256']
    assert overlay['fixture_sha256'] == overlay['fixture_copy_sha256']
    assert sha(ROOT / FIXTURE) == overlay['fixture_source_sha256']
    candidate_fixture = work / 'home-fast-hangup-native-validation.cs'
    assert sha(candidate_fixture) == overlay['fixture_sha256']
    assert visual['reviewed'] is True and visual['screenshots']
    for path, digest in visual['screenshots'].items():
        assert Path(path).is_relative_to(work) and sha(Path(path)) == digest
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in {**plan['inputs'], **plan['code_inputs'], **bindings['inputs']}.items():
        assert path not in dirty and sha(ROOT / path) == digest, ('Changed source', path)
    assert FIXTURE not in dirty and TARGET not in dirty and TARGET + '.meta' not in dirty
    assert sha(ROOT / TARGET) == plan['output']['previous_sha256']
    assert sha(ROOT / (TARGET + '.meta')) == plan['output']['meta_sha256']
    staged = ROOT / plan['staged']['path']
    assert sha(staged) == plan['output']['sha256']
    tools = ('scripts/stage_current_884_home_fast_hangup_rules.py',
        'scripts/prepare_current_884_fast_hangup_validation.py', 'scripts/test_current_884_fast_hangup_bindings.py',
        'scripts/test_current_884_home_fast_hangup_unity.ps1', 'scripts/run_on_validation_desktop.py',
        'scripts/install_current_884_home_fast_hangup_rules.py')
    receipt = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'], inputs=plan['inputs'],
        code_inputs=plan['code_inputs'], native_tables=plan['native_tables'], native_home_settings=plan['native_home_settings'],
        schemas=plan['schemas'], current_currency_receipt=plan['current_currency_receipt'],
        current_text_receipt=plan['current_text_receipt'], selection=plan['selection'],
        selected_reward_rows=plan['selected_reward_rows'], omitted_new_reward_rows=plan['omitted_new_reward_rows'],
        changed_records=plan['changed_records'], output=plan['output'],
        fixture=dict(path=FIXTURE, previous_sha256=overlay['fixture_source_sha256'], sha256=overlay['fixture_sha256']),
        tools={path: sha(ROOT / path) for path in tools},
        validation=dict(required=True, completed=True, unity='Original acceleration window, pointer controls, previews and controlled request branches',
            bindings='Existing item images, names, experience definition and shared reward text',
            snapshot_commit=overlay['snapshot_commit'], visual_reviewed=True,
            limitations='Native window exercise uses controlled request, progress and reward services; production profile flow retains its separate existing validation.'),
        operation=plan['operation'])
    (ROOT / TARGET).write_bytes(staged.read_bytes())
    (ROOT / FIXTURE).write_bytes(candidate_fixture.read_bytes())
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Installed validated current fast-hang-up selection:', plan['selected_reward_rows'], 'existing reward rows.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
