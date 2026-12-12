"""Install the staged current player attachment hierarchy after isolated play."""
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

RECEIPT = 'assets/reference/battle-animation/current-player-attachments-source-manifest.json'


def install(work, output, status):
    work, output, status = work.resolve(), output.resolve(), status.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert output.parent == work and output.name.startswith('current-player-attachments-editor-')
    assert status.parent == work and status.name.startswith('unity-desktop-') and status.name.endswith('-status.json')
    stage = work / 'player-attachments-current-stage'
    plan = json.loads((stage / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert plan['format_changed'] and not (ROOT / RECEIPT).exists()
    state = json.loads(status.read_bytes())
    assert state['Phase'] == 'completed' and state['ExitCode'] == 0
    assert state['CurrentDesktop'] == state['Desktop'] and state['CurrentDesktop'] != state['InputDesktop']
    log = (output / 'editor.log').read_text('utf8', errors='replace')
    assert '[Current player attachments] Native StatusContent sorting group attached in real battle.' in log
    assert 'Public movement battle passed:' in log
    assert (output / 'public-movement-checkpoint.json').is_file()
    for name in ('public-movement-preparing.png',):
        assert (output / name).is_file() and (output / name).stat().st_size > 1000
    ledger = json.loads((work / 'current-daily-and-attachments-overlay.json').read_bytes())
    tested_head = ledger['synchronized_head']
    current_head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    if tested_head != current_head:
        changes = subprocess.check_output(['git', 'diff', '--name-only', tested_head, current_head, '--',
            'unity/Assets/Game/Runtime', 'unity/Assets/Game/Resources/Combat', 'unity/Assets/Official/Combat',
            'unity/Assets/Official/Character', 'unity/ProjectSettings'], cwd=ROOT).decode().splitlines()
        assert not changes, ('Battle inputs changed after the isolated run', changes)
    for row in ledger['files']:
        path = work / 'source' / row['path']
        assert sha(path.read_bytes()) == row['sha256'], row['path']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    generator = plan['generator']
    assert sha((ROOT / generator['path']).read_bytes()) == generator['sha256']
    for row in plan['outputs']:
        assert row['path'] not in dirty
        payload = (stage / Path(row['path']).name).read_bytes()
        assert sha(payload) == row['sha256'] == sha((work / 'source' / row['path']).read_bytes())
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((stage / Path(row['path']).name).read_bytes())
    plan['installed'] = True
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed the validated current player attachment hierarchy.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--status', type=Path, required=True)
    args = parser.parse_args()
    install(args.work, args.output, args.status)
