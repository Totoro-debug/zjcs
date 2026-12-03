"""Replace the selected Airship closure while preserving installed Unity identities."""
import argparse
from pathlib import Path

from current_home_furniture_install import prepare_replacement, install_replacement
from prepare_home_airship_native import DEST, RECEIPT
from official_apk import ROOT


def prepare(work):
    return prepare_replacement(work, destination=DEST, receipt=RECEIPT,
        stage_name='current-airship-source-manifest.json', label='Airship',
        dependency_receipts=tuple(ROOT / 'assets/reference' / (name + '-source-manifest.json') for name in (
            'current-existing-sprites', 'current-existing-sdf-fonts',
            'current-existing-native-textures', 'current-retained-shader-programs')))


def install(work):
    return install_replacement(prepare(work), generator=Path(__file__))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    if args.prepare_only:
        plan = prepare(args.work)
        print('Prepared stable Airship replacement:', len(plan['outputs']), 'files;', len(plan['mapping']), 'identities', flush=True)
    else:
        install(args.work)
