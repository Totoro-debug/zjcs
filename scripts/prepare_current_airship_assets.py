"""Stage all selected Airship skins using the original component and resource bindings."""
import argparse
from functools import partial
from pathlib import Path

from current_home_furniture_stage import stage_furniture
import prepare_home_airship_native as airship


def stage(work):
    return stage_furniture(work, cache_name='home-airship-native',
        bundle=airship.BUNDLE, prefabs=airship.PREFABS,
        destination=airship.DEST, previous_receipt=airship.RECEIPT,
        guid_prefix='zjcs:home-airship-native:', receipt_name='current-airship-source-manifest.json',
        generator=Path(__file__),
        binding_factory=partial(airship.AirshipFurnitureBinding, extra_scripts=airship.EXTRA_SCRIPTS),
        binding_inputs=(Path(airship.__file__),))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
