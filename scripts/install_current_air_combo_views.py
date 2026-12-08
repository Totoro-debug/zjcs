"""Install the two current airborne status views after an isolated battle replay."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT


RECEIPT = 'assets/reference/battle-animation/current-air-combo-status-views-source-manifest.json'
CATALOG = 'unity/Assets/Game/Resources/Combat/air-combo.json'
PLAYABLE = 'assets/reference/battle-animation/current-air-combo-playable-source-manifest.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def install(work, plan_path, result):
    work, plan_path, result = work.resolve(), plan_path.resolve(), result.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    assert plan_path.is_relative_to(work) and result.is_relative_to(work)
    plan = json.loads(plan_path.read_bytes())
    assert plan['manifest'] == '911_156995' and {x['id'] for x in plan['outputs']} == {24269, 24270}
    assert plan['validation_required'] and not plan['installed'] and not plan['pending']
    assert not (ROOT / RECEIPT).exists()
    assert json.loads((result / 'native-hit-result.json').read_bytes())['passed'] is True
    assert (result / 'active-cast-airborne.png').is_file()
    for path, expected in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    playable = json.loads((ROOT / PLAYABLE).read_bytes())
    assert playable['manifest'] == '911_156995'
    assert sha((ROOT / playable['output']['path']).read_bytes()) == playable['output']['sha256']
    for row in plan['outputs']:
        staged = (ROOT / row['staged']).resolve()
        assert staged.is_relative_to(work)
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha(staged.read_bytes()) == row['sha256']
        assert sha((work / 'source' / row['path']).read_bytes()) == row['sha256']
    catalog = (ROOT / CATALOG).read_bytes()
    assert catalog.count(b'884_156692') == 1
    updated_catalog = catalog.replace(b'884_156692', b'911_156995')
    assert (work / 'source' / CATALOG).read_bytes() == updated_catalog
    plan['inputs'][PLAYABLE] = sha((ROOT / PLAYABLE).read_bytes())
    plan['inputs'][CATALOG] = sha(catalog)
    plan['inputs']['scripts/install_current_air_combo_views.py'] = sha(Path(__file__).read_bytes())
    plan['catalog_sha256'] = sha(updated_catalog)
    plan['format_changed'] = True
    plan['installed'] = True
    plan['operation'] = ('Install the two existing airborne status views from the pinned current native '
                         'hierarchies after isolated battle, rendering and checkpoint-recovery validation.')
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((ROOT / row.pop('staged')).read_bytes())
    (ROOT / CATALOG).write_bytes(updated_catalog)
    (ROOT / RECEIPT).write_text(json.dumps(plan, ensure_ascii=False, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    print('Installed the verified current airborne status views')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--plan', required=True, type=Path)
    parser.add_argument('--result', required=True, type=Path)
    args = parser.parse_args()
    install(args.work, args.plan, args.result)
