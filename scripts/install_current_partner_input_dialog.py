"""Install the current input dialog only after native runtime and visual validation."""
import argparse
import json
import re
from pathlib import Path
import subprocess

from official_source import ROOT, OfficialSource
from inventory_resource_source_versions import sha
from stage_current_partner_input_dialog import TARGET

RECEIPT = 'assets/reference/current-partner-input-dialog-prefab-source-manifest.json'
FIXTURE = 'scripts/fixtures/current_partner_input_dialog_validation.cs'


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    def load(name):
        return json.loads((work / name).read_text('utf-8-sig'))
    marker = load('.zjcs-validation.json')
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    source = OfficialSource()
    plan = load('input-dialog-plan.json')
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert plan['format_changed'] and not plan['installed'] and not (ROOT / RECEIPT).exists()
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    raw = (work / 'input-dialog-candidate.prefab').read_bytes()
    assert sha(raw) == plan['output']['sha256']
    assert sha((ROOT / TARGET).read_bytes()) == plan['output']['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == plan['output']['meta_sha256']
    validation = load('input-dialog-validation-inputs.json')
    project = work / 'focused-unity'
    assert Path(validation['project']).resolve() == project
    assert validation['plan_sha256'] == sha((work / 'input-dialog-plan.json').read_bytes())
    assert validation['fixture_sha256'] == sha((ROOT / FIXTURE).read_bytes())
    assert (project / 'Assets/Editor/InputDialogValidation/CurrentPartnerInputDialogValidation.cs').read_bytes() == (ROOT / FIXTURE).read_bytes()
    dynamic_caches = {}
    for name, digest in validation['copied'].items():
        payload = (project / Path(name).relative_to('unity')).read_bytes()
        if sha(payload) == digest:
            continue
        assert name == 'unity/Assets/Official/Partners/UI/Card/Converted/ac573a40fda4c096.asset', name
        baseline = subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT)
        assert sha(baseline) == digest
        expected = {b'm_Name': b'FZY4K SDF - dynamic Atlas', b'm_Width': b'2048', b'm_Height': b'2048', b'm_TextureFormat': b'1', b'm_CompleteImageSize': b'4194304'}
        for field, value in expected.items():
            assert re.search(rb'(?m)^  ' + field + rb': (.*?)\r?$', payload)[1] == value
        dynamic_caches[name] = dict(source_sha256=digest, generated_sha256=sha(payload),
            scope='Isolated TMP glyph atlas generated from the copied official TTF during actual rendering; never installed over the user font cache.')
    exit_result = load('input-dialog-unity-exit.json')
    assert exit_result['exit_code'] == 0 and Path(exit_result['project']).resolve() == project
    log = (work / 'input-dialog-unity.log').read_text('utf-8', errors='replace')
    assert 'CURRENT_PARTNER_INPUT_DIALOG_OK' in log
    assert 'Verified current native input dialog: layout, separator, localization, input, submit, reset, cancel, reopen and disable cleanup.' in log
    assert 'error CS' not in log and 'Shader error' not in log
    visual = load('input-dialog-visual-inspection.json')
    assert visual['reviewed'] and set(visual['screenshots']) == {'input-dialog-current.png', 'input-dialog-tip.png'}
    for name, digest in visual['screenshots'].items():
        assert sha((work / name).read_bytes()) == digest, name
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert TARGET not in dirty and TARGET + '.meta' not in dirty
    tools = (FIXTURE, 'scripts/stage_current_partner_input_dialog.py', 'scripts/prepare_current_partner_input_dialog_validation.py',
             'scripts/test_current_partner_input_dialog_unity.ps1', 'scripts/run_on_validation_desktop.py', Path(__file__).relative_to(ROOT).as_posix())
    plan['installed'] = True
    plan['validation'] = dict(mode='Isolated Unity Play Mode on guarded non-input desktop', visual_inspected=True,
        fixture_sha256=validation['fixture_sha256'], inputs=validation['copied'], generated_glyph_caches=dynamic_caches, screenshots=visual['screenshots'],
        tools={name: sha((ROOT / name).read_bytes()) for name in tools},
        scope='Current native input dialog import and actual rendering, separator and layout, localization, input, submit/reset/cancel/reopen and disable cleanup. Existing input callbacks and local resource identities retained.',
        limits='Production home integration and persistent business transactions are separate; this prefab migration does not certify their rules.')
    (ROOT / TARGET).write_bytes(raw)
    (ROOT / RECEIPT).write_bytes((json.dumps(plan, ensure_ascii=False, indent=2) + '\n').encode())
    print('Installed validated current input dialog', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    install(parser.parse_args().work)
