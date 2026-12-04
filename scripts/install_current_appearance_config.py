"""Install staged appearance configurations after their changed-layout checks."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from prepare_current_appearance_config import NAMES, RECEIPT, SCRIPT
from refresh_current_battle_bgm_assets import sha, encode


def install(work):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and not (ROOT / RECEIPT).exists()
    plan_path = work / 'appearance-config-plan.json'
    plan = json.loads(plan_path.read_bytes())
    digest = sha(plan_path.read_bytes())
    result_path, exit_path = work / 'appearance-config-result.json', work / 'unity-exit.json'
    result, terminal = json.loads(result_path.read_bytes()), json.loads(exit_path.read_bytes())
    project = work / 'config-unity'
    assert terminal['exit_code'] == 0 and Path(terminal['project']).resolve() == project.resolve()
    assert result['completed'] and result['plan_sha256'] == digest
    assert result['complete_serialized_field_comparison'] and result['original_public_lookups']
    required = [r for r in plan['outputs'] if r['format_changed']]
    assert result['typed_assets'] == sum(not r['path'].endswith('.json') for r in required)
    assert result['raw_carriers'] == sum(r['path'].endswith('.json') for r in required)
    assert result['cold_import_passes'] == result['typed_assets'] * 2
    assert result['presets'] == len(plan['native']['fields']['mAppearancePresets'])
    assert sha((project / 'Assets/Editor/CurrentAppearanceConfigValidation.cs').read_bytes()) == plan['inputs']['scripts/fixtures/current_appearance_config_validation.cs']
    for name in NAMES:
        source = Path(SCRIPT).with_name(name + '.cs').as_posix()
        assert sha((project / 'Assets/Code' / (name + '.cs')).read_bytes()) == plan['inputs'][source]
    input_path = work / 'appearance-config-input.json'
    validation = json.loads(input_path.read_bytes())
    assert validation['plan_sha256'] == digest and validation['fields'] == plan['native']['fields']
    targets = {r['path']: r for r in validation['targets']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    for path, expected in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Appearance input changed', path)
    for row in plan['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty, ('Concurrent configuration edit', path)
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256'], path
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256'], path
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256'], path
        if row['format_changed']:
            target = project / ('Assets/Resources/' + targets[path]['resource'] + Path(path).suffix)
            assert sha(target.read_bytes()) == row['sha256'], ('Validated configuration changed', path)
            expected_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (path + '.meta')).read_bytes())[1]
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', Path(str(target) + '.meta').read_bytes())[1] == expected_guid
    changed = [r for r in plan['outputs'] if r['sha256'] != r['previous_sha256']]
    backup = work / 'preimages'
    assert not (backup / 'completed.json').exists()
    for row in changed:
        target = backup / row['path']
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / row['path']).read_bytes())
        assert sha(target.read_bytes()) == row['previous_sha256']
    backup.mkdir(parents=True, exist_ok=True)
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD']).decode().strip()
    (backup / 'completed.json').write_bytes(encode(dict(head=head, outputs=changed)))
    for row in changed:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    receipt = copy.deepcopy(plan)
    receipt['inputs']['scripts/install_current_appearance_config.py'] = sha(Path(__file__).read_bytes())
    receipt['validation'] = dict(completed=True, required_paths=[r['path'] for r in required],
        result=result, tests=[dict(path=p.relative_to(ROOT).as_posix(), sha256=sha(p.read_bytes()))
            for p in (result_path, exit_path, input_path)],
        scope='Only changed field layouts: actual Unity TextAsset/ScriptableObject import, complete current serialized values and original preset/skin/hash/path/animation queries over two import cycles. Identical-layout configuration copies use direct replacement without runtime checks.')
    for row in receipt['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    (ROOT / RECEIPT).write_bytes(encode(receipt))
    print('Installed current appearance configurations:', len(plan['outputs']), 'changed:', len(changed), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
