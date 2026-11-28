"""Stage the selected Cart and all weather/skin dependencies before installation."""
import argparse
from pathlib import Path

from current_home_furniture_stage import stage_furniture
from prepare_home_cart_native import DEST, PREFABS, RECEIPT


def stage(work):
    return stage_furniture(work, cache_name='home-cart-native',
        bundle='defaultpackage_assets_prefabs_home_dynamic_furniture_cart.bundle',
        prefabs=PREFABS, destination=DEST, previous_receipt=RECEIPT,
        guid_prefix='zjcs:home-cart-native:', receipt_name='current-cart-source-manifest.json',
        generator=Path(__file__))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
