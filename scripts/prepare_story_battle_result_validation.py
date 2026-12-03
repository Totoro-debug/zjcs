"""Stage shared map story state and battle-result waits in an isolated Unity project."""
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
    if project.exists():
        raise ValueError('Preserve the existing validation project')
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Presentation.World'])
    for relative in ('Packages', 'Assets/Spine'):
        shutil.copytree(ROOT / 'unity' / relative, project / relative)
    settings = project / 'ProjectSettings'
    settings.mkdir(exist_ok=True)
    for name in ('ProjectVersion.txt', 'ProjectSettings.asset', 'TagManager.asset'):
        shutil.copy2(ROOT / 'unity/ProjectSettings' / name, settings / name)
    editor = project / 'Assets/Editor'
    editor.mkdir(exist_ok=True)
    (editor / 'Zjcs.Validation.StoryWaits.asmdef').write_text(json.dumps(dict(
        name='Zjcs.Validation.StoryWaits', includePlatforms=['Editor'], references=[
            'Zjcs.Presentation.World', 'Zjcs.Presentation.Combat', 'Zjcs.Offline.Story'])), 'utf8')
    shutil.copy2(ROOT / 'scripts/fixtures/story_battle_result_runtime_validation.cs',
                 editor / 'StoryBattleResultRuntimeValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/story_state_wait_runtime_validation.cs',
                 editor / 'StoryStateWaitRuntimeValidation.cs')
    print(project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
