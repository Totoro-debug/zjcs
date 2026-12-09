"""Check authored island entity-state gates in the real isolated map entry."""
import argparse
import shutil
from pathlib import Path

from official_apk import ROOT
from prepare_map10_region_catalog_validation import prepare as prepare_regions


def prepare(work):
    prepare_regions(work)
    folder = work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation'
    shutil.copy2(ROOT / 'scripts/fixtures/map10_entity_state_condition_validation.cs',
                 folder / 'Map10EntityStateConditionValidation.cs')
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = '                Map10RegionEntryValidation.Check(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review the island entry validation insertion point')
    entry.write_text(text.replace(marker, marker + '\n                Map10EntityStateConditionValidation.Check(runtime);'), 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace.resolve())
