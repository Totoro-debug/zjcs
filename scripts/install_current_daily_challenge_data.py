"""Install current daily challenge data after its isolated battle replay."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
from official_apk import ROOT

RECEIPT = 'assets/reference/daily-challenges/current-activity-data-source-manifest.json'

def sha(raw): return hashlib.sha256(raw).hexdigest()

def install(stage_work, test_work, result):
    stage_work, test_work, result = stage_work.resolve(), test_work.resolve(), result.resolve()
    validation = (ROOT / 'output/validation').resolve()
    assert stage_work.parent == validation and test_work.parent == validation and result.is_relative_to(test_work)
    for work in (stage_work, test_work):
        marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
        assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    stage = stage_work / 'daily-challenge-data-stage'
    plan = json.loads((stage / 'plan.json').read_bytes())
    assert plan['manifest'] == current_version() and plan['format_changed'] and not plan['installed']
    assert not (ROOT / RECEIPT).exists()
    assert json.loads((result / 'native-hit-result.json').read_bytes())['passed'] is True
    assert (result / 'daily-challenge-battle.png').is_file()
    assert 'Current daily activity production correction, four battle checkpoints and rendering passed.' in (result / 'editor.log').read_text(encoding='utf8', errors='replace')
    saved = json.loads((result / 'daily-challenge-save.json').read_bytes())
    assert {row['activityId'] for row in saved['activities'] if row['participationCount'] > 0} >= {209,212,226,217}
    for path, digest in plan['inputs'].items(): assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        path = row['path']; staged = stage / Path(path).name
        assert sha(staged.read_bytes()) == row['sha256']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((test_work / 'source' / path).read_bytes()) == row['sha256']
    plan['inputs']['scripts/install_current_daily_challenge_data.py'] = sha(Path(__file__).read_bytes())
    plan['installed'] = True
    plan['operation'] = 'Install existing current daily challenge rows after actual battle correction, checkpoint and rendering checks. Activity page entry is separately maintained.'
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((stage / Path(row['path']).name).read_bytes())
    (ROOT / RECEIPT).write_bytes((json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Installed current daily challenge data after isolated battle validation.')

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage-work',required=True,type=Path)
    parser.add_argument('--test-work',required=True,type=Path)
    parser.add_argument('--result',required=True,type=Path)
    args=parser.parse_args();install(args.stage_work,args.test_work,args.result)
