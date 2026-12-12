"""Stage native island NPC effects and original removal in an owned Unity project."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_apk import ROOT
from validation_assemblies import stage_runtime_modules


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    if not (project / 'ProjectSettings').is_dir():
        raise ValueError('Prepare the existing world validation project first')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [
        'Zjcs.Offline.World.MainlineStoryPlayables', 'Zjcs.Official.StoryNpcRequests',
        'Zjcs.Official.StoryAttachment', 'Zjcs.Official.StoryAnimation',
        'Zjcs.Official.StoryFollowBone', 'Zjcs.Official.StorySounds'])
    receipt = json.loads((ROOT / 'assets/reference/official-map/current-island-npc-playables-source-manifest.json').read_bytes())
    if receipt['manifest'] != current_version(): raise ValueError('Pinned current island effects required')
    for relative, digest in receipt['outputs'].items():
        source = ROOT / relative
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('Installed original island effect changed: ' + relative)
        target = project / Path(relative).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True); shutil.copy2(source, target)
    folder = project / 'Assets/Editor/IslandNpcPlayablesValidation'; folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/island_npc_playables_validation.cs', folder / 'IslandNpcPlayablesValidation.cs')
    # Reuse the established boundary fixtures; the test exercises the actual
    # original container/client-NPC handlers and complete native effect assets.
    fixture = (ROOT / 'unity/Assets/Game/Editor/Map14/EntityContainers/OfficialMap14EntityContainerAcceptance.cs').read_text('utf8')
    fixture = '\n'.join(line for line in fixture.splitlines() if 'typeof(OfficialMap14EntityLoadingAcceptance)' not in line) + '\n'
    (folder / 'OfficialMap14EntityContainerAcceptance.cs').write_text(fixture, 'utf8', newline='\n')
    references = ['Zjcs.Offline.World.MainlineStoryPlayables', 'Zjcs.Official.StoryNpcRequests',
        'Zjcs.Official.EntityContainers', 'Zjcs.Official.EntityLoading', 'Zjcs.Official.EntityLifecycle',
        'Zjcs.Official.EntityViews', 'Zjcs.Official.EntityTipDotViews', 'Zjcs.Official.World.NativeTerrain',
        'Zjcs.Official.World.Map13EntityVisibilityViews', 'Zjcs.Official.World.Map13EntityEvents', 'Zjcs.Official.StoryPlayableManager',
        'Zjcs.Official.StoryPlayableRequests', 'Zjcs.Official.StoryPlayables',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Official.StoryAttachment', 'UniTask']
    (folder / 'Zjcs.Validation.IslandNpcPlayables.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.IslandNpcPlayables', includePlatforms=['Editor'], references=references), indent=2) + '\n', 'utf8', newline='\n')
    print('Staged native island NPC playback/removal validation', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
