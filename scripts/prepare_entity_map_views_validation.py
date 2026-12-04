"""Stage current map view bodies against the actual original island world."""
import argparse
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from validation_assemblies import stage_runtime_modules
from prepare_current_world_camera_validation import stage_current_shared_resources


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    if not (project / 'ProjectSettings').is_dir(): raise ValueError('Prepare the existing world validation project first')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [
        'Zjcs.Official.EntityMapViews', 'Zjcs.Offline.World.NativeMap14SharedViews',
        'Zjcs.Offline.World.NativeMap14ClientEntities', 'Zjcs.Offline.World.NativeMap14ClientViewBindings'])
    stage_current_shared_resources(project)
    folder = project / 'Assets/Editor/EntityMapViewsValidation'; folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/entity_map_views_validation.cs', folder / 'EntityMapViewsValidation.cs')
    references = ['Zjcs.Official.EntityMapViews', 'Zjcs.Official.EntityContainers', 'Zjcs.Official.EntityLifecycle',
        'Zjcs.Official.EntityLoading', 'Zjcs.Official.EntityTransformViews',
        'Zjcs.Official.EntityViews', 'Zjcs.Official.StoryPlayables', 'Zjcs.Official.StorySourceFade',
        'Zjcs.Official.World.NativeTerrain', 'Zjcs.Official.World.Map13GridVisibility',
        'Zjcs.Offline.World.NativeMap14ClientEntities', 'Zjcs.Offline.World.NativeMap14SharedEntities',
        'Zjcs.Offline.World.NativeMap14SharedViews']
    (folder / 'Zjcs.Validation.EntityMapViews.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.EntityMapViews', includePlatforms=['Editor'], references=references), indent=2) + '\n', 'utf8', newline='\n')
    print('Staged current entity map view validation', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
