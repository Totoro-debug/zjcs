"""Install all selected house themes while retaining the default house's Unity identity."""
import argparse
from pathlib import Path

from current_home_furniture_install import prepare_replacement, install_replacement
from prepare_home_house_native import DEST, RECEIPT
from official_apk import ROOT


def prepare(work):
    return prepare_replacement(work, destination=DEST, receipt=RECEIPT,
        stage_name='current-house-staged.json', label='House')


def install(work):
    plan = prepare(work)
    for row in plan['staged']['prefabs']:
        row['prefab'] = (DEST / (row['name'] + '.prefab')).relative_to(ROOT).as_posix()
    result = install_replacement(plan, generator=Path(__file__))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    if args.prepare_only:
        plan = prepare(args.work)
        print('Prepared stable house replacement:', len(plan['outputs']), 'files;', plan['mapped'], flush=True)
    else:
        install(args.work)
