"""Overlay the selected current challenge data into a committed Unity snapshot."""
from official_source import current_version
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    snapshot_path = work / 'committed-source-snapshot.json'
    snapshot = json.loads(snapshot_path.read_bytes())
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    assert snapshot['commit'] == head, 'Update the committed snapshot to the current HEAD first.'
    project = work / 'source/unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    candidate = work / 'daily-challenge-data-stage'
    plan_path = candidate / 'plan.json'
    plan = json.loads(plan_path.read_bytes())
    assert plan['manifest'] == current_version() and plan['format_changed'] and not plan['installed']
    for relative, expected in plan['inputs'].items():
        assert sha((ROOT / relative).read_bytes()) == expected, ('Changed candidate input', relative)
    receipt_path = work / 'daily-challenge-data-overlay.json'
    assert not receipt_path.exists()
    changes = []
    for row in plan['outputs']:
        relative = Path(row['path']).relative_to('unity')
        target = project / relative
        before = target.read_bytes()
        assert row['previous_sha256'] in (sha(before), sha(before.replace(b'\n', b'\r\n')))
        meta = Path(str(target) + '.meta').read_bytes()
        assert row['meta_sha256'] in (sha(meta), sha(meta.replace(b'\n', b'\r\n')))
        replacement = (candidate / target.name).read_bytes()
        assert sha(replacement) == row['sha256']
        backup = candidate / (target.name + '.snapshot-before')
        assert not backup.exists()
        backup.write_bytes(before)
        target.write_bytes(replacement)
        changes.append(dict(path=row['path'], before=sha(before), after=sha(replacement),
                            snapshot_backup=backup.name))
    fixture = ROOT / 'scripts/fixtures/current_daily_challenge_data_validation.cs'
    destination = project / 'Assets/Game/Editor/CurrentDailyChallengeDataValidation.cs'
    assert not destination.exists()
    raw = fixture.read_bytes()
    destination.write_bytes(raw)
    receipt = dict(commit=head, snapshot_sha256=sha(snapshot_path.read_bytes()),
                   plan_sha256=sha(plan_path.read_bytes()), changes=changes,
                   fixture=dict(path=destination.relative_to(work).as_posix(), sha256=sha(raw)))
    receipt_path.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Prepared current daily challenge candidate in committed snapshot', head, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work)
