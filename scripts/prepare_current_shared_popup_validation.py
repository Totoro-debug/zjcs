"""Stage the current full popup and native lifecycle checks in an owned Unity project."""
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
    project = work / 'popup-unity'
    project.mkdir(exist_ok=True)
    shutil.copytree(ROOT / 'unity/Packages', project / 'Packages', dirs_exist_ok=True)
    settings = project / 'ProjectSettings'
    settings.mkdir(exist_ok=True)
    for name in ('ProjectVersion.txt', 'ProjectSettings.asset', 'EditorSettings.asset', 'TagManager.asset', 'TimeManager.asset'):
        shutil.copy2(ROOT / 'unity/ProjectSettings' / name, settings / name)
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Official.WindowContainers'])
    folder = project / 'Assets/Editor/CurrentSharedPopup'
    folder.mkdir(parents=True, exist_ok=True)
    for name in ('current_shared_popup_checks.cs', 'current_shared_popup_validation.cs',
                 'current_window_container_checks.cs', 'current_window_factory_checks.cs'):
        shutil.copy2(ROOT / 'scripts/fixtures' / name, folder / name)
    (folder / 'CurrentSharedPopupValidation.asmdef').write_bytes(json.dumps(dict(
        name='CurrentSharedPopupValidation', references=['UniTask', 'Zjcs.Official.StoryPlayables',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.WindowOperations',
        'Zjcs.Official.WindowContainers', 'Unity.ugui'], includePlatforms=['Editor'])).encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
