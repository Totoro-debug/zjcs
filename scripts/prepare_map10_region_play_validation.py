"""Run one region's eight shared modules through the actual isolated island entry."""
from official_source import current_version
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from prepare_map10_native_windows_validation import prepare as prepare_windows
from prepare_opening_island_entry_validation import prepare as prepare_entry
from validation_assemblies import stage_runtime_modules


def prepare(work, region):
    if region not in range(5):
        raise ValueError('Initial island regions are 0..4')
    if not (work / 'world-unity/Assets/Editor/OpeningIslandEntryValidation').is_dir():
        prepare_entry(work)
    prepare_windows(work)
    project = work / 'world-unity'
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Presentation.World'])
    folder = project / 'Assets/Editor/OpeningIslandEntryValidation'
    for source, target in (
        ('map10_region_play_validation', 'Map10RegionPlayValidation'),
        ('map10_story_condition_validation', 'Map10StoryConditionValidation'),
        ('map10_region_catalog_validation', 'Map10RegionCatalogValidation'),
        ('map10_saving_chick_validation', 'Map10SavingChickValidation'),
        ('map10_chick_flight_validation', 'map10_chick_flight_validation'),
    ):
        shutil.copy2(ROOT / 'scripts/fixtures' / (source + '.cs'), folder / (target + '.cs'))
    # Catalog evidence is independently extracted from the selected official input.
    relative = 'Assets/Resources/StoryCameraValidation/map10-entity-rules.json'
    destination = project / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    import hashlib
    source = ROOT / 'unity/Assets/Official/World/Map/10/Source/entity-rules.json'
    receipt = json.loads((ROOT / 'assets/reference/official-map/current-map10-entity-rules-source-manifest.json').read_bytes())
    expected = next(row['sha256'] for row in receipt['outputs'] if row['path'] == source.relative_to(ROOT).as_posix())
    if receipt['manifest'] != current_version() or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
        raise ValueError('The regional source evidence differs from its official receipt')
    shutil.copy2(source, destination)
    assembly = folder / 'OpeningIslandEntryValidation.asmdef'
    definition = json.loads(assembly.read_bytes())
    definition['references'] = sorted(set(definition['references']) | {
        'Zjcs.Offline.HomeExperienceUI', 'Zjcs.Official.HomeExperienceRules',
        'Zjcs.Official.World.NativeEnvironment', 'spine-unity', 'spine-csharp',
        'Zjcs.Official.EntityLifecycle', 'Zjcs.Official.EntityContainers',
        'Zjcs.Official.EntityClientComponents', 'Zjcs.Official.EntityMapViews',
        'Zjcs.Official.EntityWorldInput', 'Zjcs.Official.EntityTransformViews',
        'Zjcs.Official.EntityViews', 'Zjcs.Official.World.Map13EntityEvents',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.StorySounds',
        'Zjcs.Official.StoryPlayables', 'Zjcs.Offline.World.NativeMap14SharedEntities'})
    assembly.write_text(json.dumps(definition), 'utf8', newline='\n')
    entry = folder / 'OpeningIslandEntryValidation.cs'
    text = entry.read_text('utf8')
    marker = 'yield return Map10NativeWindowsValidation.CheckAfterStory(runtime);'
    if text.count(marker) != 1:
        raise ValueError('Review the first-battle and camera-guide completion boundary')
    text = text.replace(marker, marker + f'\n                    yield return Map10RegionPlayValidation.Check(runtime, {region});')
    marker = 'StoryCameraDragRuntimeValidation.VerifyRestored(reopened);'
    if text.count(marker) != 1:
        raise ValueError('Review the cold island reopen boundary')
    text = text.replace(marker, marker + '\n            Map10RegionPlayValidation.VerifyRestored(reopened);')
    entry.write_text(text, 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--region', required=True, type=int, choices=range(5))
    args = parser.parse_args()
    prepare(args.workspace.resolve(), args.region)
