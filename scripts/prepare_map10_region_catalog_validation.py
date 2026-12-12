"""Add checks of every island region to the real isolated opening flow."""
from official_source import current_version
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from official_apk import ROOT


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    if not (folder / 'OpeningIslandEntryValidation.asmdef').is_file():
        raise ValueError('Stage the actual opening island entry first')
    receipt = json.loads((ROOT / 'assets/reference/official-map/current-map10-entity-rules-source-manifest.json').read_bytes())
    source = ROOT / 'unity/Assets/Official/World/Map/10/Source/entity-rules.json'
    expected = next(row['sha256'] for row in receipt['outputs'] if row['path'] == source.relative_to(ROOT).as_posix())
    if receipt['manifest'] != current_version() or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError('Current island region evidence differs from its receipt')
    destination = project / 'Assets/Resources/StoryCameraValidation/map10-entity-rules.json'
    shutil.copy2(source, destination)
    fixture = ROOT / 'scripts/fixtures/map10_region_catalog_validation.cs'
    shutil.copy2(fixture, folder / 'Map10RegionCatalogValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/map10_region_entry_validation.cs', folder / 'Map10RegionEntryValidation.cs')
    entry = (ROOT / 'scripts/fixtures/opening_island_entry_validation.cs').read_text('utf-8-sig')
    marker = '                VerifyFirstBattleRegionGate(runtime);'
    if entry.count(marker) != 1:
        raise ValueError('Review the changed opening validation insertion point')
    (folder / 'OpeningIslandEntryValidation.cs').write_text(entry.replace(marker,
        marker + '\n                Map10RegionCatalogValidation.Check(runtime);'
        + '\n                Map10RegionEntryValidation.Check(runtime);'), encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
