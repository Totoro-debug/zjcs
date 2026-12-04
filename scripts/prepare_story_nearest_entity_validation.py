"""Stage the nearest-entity adapter with the original shared island container."""
import argparse
import json
import shutil
from pathlib import Path

from official_apk import ROOT
from prepare_story_battle_result_validation import prepare as prepare_waits


def prepare(work):
    prepare_waits(work)
    project = work.resolve() / 'world-unity'
    for relative in (
        'Assets/Official/World/Map/14/SharedConfig',
        'Assets/Official/World/Map/14/SharedRoot',
        'Assets/Official/World/Map/14/SharedRuntime',
        'Assets/Official/World/Map/14/SharedSerialization',
        'Assets/Official/World/Shared/SharedWorldDataCurrent',
        'Assets/Official/World/Shared/SharedWorldConfiguration',
        'Assets/Official/World/Shared/SharedClientConfiguration',
        'Assets/Official/World/Shared/SharedMapConfiguration',
    ):
        shutil.copytree(ROOT / 'unity' / relative, project / relative, dirs_exist_ok=True)
    for relative in ('Assets/Game/Resources/Map14/Native/shared-assembly-catalog.asset',
                     'Assets/StreamingAssets/PartnerNpcShared/Config/Binary/level_prop.g.bytes'):
        for suffix in ('', '.meta'):
            target = project / (relative + suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / 'unity' / (relative + suffix), target)
    editor = project / 'Assets/Editor'
    shutil.copy2(ROOT / 'scripts/fixtures/story_nearest_entity_runtime_validation.cs',
                 editor / 'StoryNearestEntityRuntimeValidation.cs')
    definition = editor / 'Zjcs.Validation.StoryWaits.asmdef'
    data = json.loads(definition.read_bytes())
    data['references'] += ['Zjcs.Offline.World.NativeMap14SharedEntities', 'Config', 'Zjcs.Offline.World']
    definition.write_text(json.dumps(data), 'utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
