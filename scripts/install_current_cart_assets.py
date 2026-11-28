"""Replace the selected Cart closure while preserving installed Unity identities."""
import argparse
from pathlib import Path

from current_home_furniture_install import prepare_replacement, install_replacement
from prepare_home_cart_native import DEST, RECEIPT


def prepare(work):
    return prepare_replacement(work, destination=DEST, receipt=RECEIPT,
        stage_name='current-cart-source-manifest.json', label='Cart')


def install(work):
    return install_replacement(prepare(work), generator=Path(__file__))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    if args.prepare_only:
        plan = prepare(args.work)
        print('Prepared stable Cart replacement:', len(plan['outputs']), 'files;', plan['mapped'], flush=True)
    else:
        install(args.work)
