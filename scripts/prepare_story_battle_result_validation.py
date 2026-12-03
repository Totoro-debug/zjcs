"""Stage the shared map story battle-result adapter in an isolated Unity project."""
import argparse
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
    shutil.copy2(ROOT / 'scripts/fixtures/story_battle_result_runtime_validation.cs',
                 editor / 'StoryBattleResultRuntimeValidation.cs')
    print(project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
