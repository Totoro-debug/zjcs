"""Stage camera target calculations with the current official island curves."""
import argparse
import json
import shutil
from pathlib import Path

from official_apk import ROOT
from prepare_story_battle_result_validation import prepare as prepare_waits


def prepare(work):
    prepare_waits(work)
    project = work.resolve() / 'world-unity'
    shutil.copy2(ROOT / 'scripts/fixtures/story_world_camera_motion_validation.cs',
                 project / 'Assets/Editor/StoryWorldCameraMotionValidation.cs')
    target = project / 'Assets/Resources/StoryCameraValidation/island-stories.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'unity/Assets/Official/World/Map/10/Source/island-stories.json', target)
    definition = project / 'Assets/Editor/Zjcs.Validation.StoryWaits.asmdef'
    data = json.loads(definition.read_bytes())
    data['references'].append('Unity.Newtonsoft.Json')
    definition.write_bytes(json.dumps(data).encode('utf8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
