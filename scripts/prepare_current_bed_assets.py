"""Stage the complete selected Bed building closure before replacing installed assets."""
import argparse
from pathlib import Path

from current_home_furniture_stage import stage_furniture
from prepare_home_bed_native import DEST, PREFABS, RECEIPT


def stage(work):
    return stage_furniture(work, cache_name='home-bed-native',
        bundle='defaultpackage_assets_prefabs_home_dynamic_furniture_bed.bundle',
        prefabs=PREFABS, destination=DEST, previous_receipt=RECEIPT,
        guid_prefix='zjcs:home-bed-native:', receipt_name='current-bed-source-manifest.json',
        generator=Path(__file__))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    stage(parser.parse_args().work)
