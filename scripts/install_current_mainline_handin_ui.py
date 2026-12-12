"""Install the current hand-in UI only after its isolated Unity replays pass."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from prepare_current_mainline_handin_ui import RECEIPT, checked


def sha(data):
    return hashlib.sha256(data).hexdigest()


def install(work, imported_result, replay_result):
    work = checked(work)
    imported_result, replay_result = imported_result.resolve(), replay_result.resolve()
    assert imported_result.is_relative_to(work) and replay_result.is_relative_to(work)
    marker = 'Official hand-in Play Mode passed: current 62 nodes and all four installed configurations'
    for result in (imported_result, replay_result):
        assert result.is_dir() and marker in (result / 'editor.log').read_text(encoding='utf-8', errors='replace')
    for number in (1, 2, 3, 4):
        for name in ('before-click', 'missing', 'ready', 'closed'):
            assert (replay_result / 'screens' / str(number) / (name + '.png')).is_file()
    folder = work / 'current-mainline-handin-ui-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    assert plan['manifest'] == current_version() and plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for path, expected in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    for row in plan['outputs']:
        path = row['path']
        staged = (folder / 'staged' / path).read_bytes()
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha(staged) == row['sha256']
        tested = (work / 'source' / path).read_bytes()
        assert tested.replace(b'\r\n', b'\n') == staged.replace(b'\r\n', b'\n'), ('Tested candidate differs', path)
    installer = 'scripts/install_current_mainline_handin_ui.py'
    plan['inputs'][installer] = sha((ROOT / installer).read_bytes())
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((folder / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Installed verified current mainline hand-in UI')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--import-result', required=True, type=Path)
    parser.add_argument('--replay-result', required=True, type=Path)
    args = parser.parse_args()
    install(args.work, args.import_result, args.replay_result)
