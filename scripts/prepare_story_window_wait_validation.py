"""Stage source window waits against the real native story mask in an owned project."""
import argparse
import json
import shutil
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    if not (project / 'Assets/Resources/StoryCameraValidation/island-stories.json').is_file():
        raise ValueError('Stage the full isolated island entry project first')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Presentation.World', 'Zjcs.Offline.StoryUI'])
    for suffix in ('', '.meta'):
        (project / ('Assets/Game/Runtime/Offline/StoryUI/StoryWindowOperationPump.cs' + suffix)).unlink(missing_ok=True)
    folder = project / 'Assets/Editor/StoryWindowWaitValidation'
    folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/story_window_wait_validation.cs', folder / 'StoryWindowWaitValidation.cs')
    (folder / 'StoryWindowWaitValidation.asmdef').write_bytes(json.dumps(dict(
        name='Zjcs.Validation.StoryWindowWait', includePlatforms=['Editor'], references=[
            'Zjcs.Presentation.World', 'Zjcs.Offline.StoryUI', 'Zjcs.Official.StoryMasks', 'Zjcs.Official.WorldUI', 'Unity.ugui', 'UniTask'])).encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
