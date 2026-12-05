"""Record actual format-change checks and install the exact tested property JSON."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_source import ROOT
from refresh_current_home_property_chunks import install


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record_and_install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    plan_path = work / 'home-property-chunks-plan.json'
    plan = json.loads(plan_path.read_bytes())
    inputs = json.loads((work / 'home-property-chunks-validation-inputs.json').read_bytes())
    assert inputs['plan_sha256'] == sha(plan_path.read_bytes())
    result_raw = (work / 'home-property-chunks-result.json').read_bytes()
    assert json.loads(result_raw)['passed'] is True
    assert int((work / 'unity-property-chunks-exit-code.txt').read_text().strip()) == 0
    log = (work / 'unity-property-chunks.log').read_text('utf-8-sig')
    for marker in ('CURRENT_HOME_PROPERTY_CHUNKS_PASSED:', 'HOME_NO_BLESS_RULES_CHECKED:', 'HOME_NO_BLESS_CHUNKS_CHECKED:'):
        assert marker in log, marker
    project = ROOT / inputs['project']
    for path, expected in inputs['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, path
    for row in plan['outputs']:
        assert inputs['copied'][row['path']] == row['sha256']
        assert sha((project / Path(row['path']).relative_to('unity')).read_bytes()) == row['sha256']
    for path, expected in inputs['committed_runtime'].items():
        assert sha((project / Path(path).relative_to('unity')).read_bytes()) == expected, path
    changed = subprocess.check_output(['git', 'diff', '--name-only', inputs['runtime_head'], 'HEAD', '--',
        'unity/Assets/Game/Runtime/Offline/Progression', 'unity/Assets/Game/Runtime/Offline/State',
        'unity/Assets/Game/Runtime/Offline/HomePlayerHealthUI', 'unity/Assets/Game/Runtime/Offline/Equipment',
        'unity/Assets/Game/Runtime/Official/HomeNoBlessRules', 'unity/Assets/Game/Runtime/Official/HomeExperienceRules',
        'unity/Assets/Game/Runtime/Offline/CharacterCreation'], cwd=ROOT).decode().strip()
    assert not changed, ('Relevant committed consumer changed during validation', changed)
    fixture_path = 'scripts/fixtures/current_home_property_chunks_validation.cs'
    folder = project / 'Assets/CurrentHomePropertyChunksValidation'
    assert (folder / 'CurrentHomePropertyChunksValidation.cs').read_bytes() == (ROOT / fixture_path).read_bytes()
    text = (ROOT / 'scripts/fixtures/home_no_bless_profile_checks.cs').read_text('utf-8-sig')
    text = text.replace('var previous=OfficialCharacterAssetCatalog.LoadDefault().Load();',
        'var previous=CurrentHomePropertyChunksValidation.Baseline;')
    assert (folder / 'HomeNoBlessProfileChecks.cs').read_text('utf8') == text
    proof = dict(passed=True, unity_exit_code=0, plan_sha256=sha(plan_path.read_bytes()),
        result_sha256=sha(result_raw), inputs=inputs['inputs'], runtime_head=inputs['runtime_head'],
        runtime_metadata_normalizations=inputs['runtime_metadata_normalizations'],
        scope=inputs['scope'], validator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    (work / 'home-property-chunks-validation.json').write_text(json.dumps(proof, indent=2) + '\n', encoding='utf8')
    install(work)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    record_and_install(parser.parse_args().work.resolve())
