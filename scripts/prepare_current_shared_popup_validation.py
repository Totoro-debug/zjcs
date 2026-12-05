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
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Official.WindowContainers', 'Zjcs.Offline.StoryUI'])
    for suffix in ('', '.meta'):
        (project / ('Assets/Game/Runtime/Offline/StoryUI/StoryWindowOperationPump.cs' + suffix)).unlink(missing_ok=True)
    proof = json.loads((ROOT / 'assets/reference/official-map/current-window-queue-source-manifest.json').read_bytes())
    for row in proof['outputs']:
        if '/WindowQueueCurrent/' not in row['path']:
            continue
        source = ROOT / row['path']
        target = project / Path(row['path']).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    host = project / 'Assets/Validation/NativeStoryMaskHost'
    host.mkdir(parents=True, exist_ok=True)
    for name in ('NativeStoryMaskHost.cs', 'NativeStoryWindowMetadata.cs'):
        source = ROOT / 'unity/Assets/Game/Runtime/Presentation/World' / name
        for suffix in ('', '.meta'):
            shutil.copy2(Path(str(source) + suffix), host / (name + suffix))
    (host / 'NativeStoryMaskHost.asmdef').write_bytes(json.dumps(dict(
        name='Zjcs.Validation.NativeStoryMaskHost', references=['Zjcs.Offline.StoryUI',
        'Zjcs.Official.StoryMasks', 'Zjcs.Official.WorldUI', 'Unity.ugui', 'Unity.TextMeshPro'])).encode())
    folder = project / 'Assets/Editor/CurrentSharedPopup'
    folder.mkdir(parents=True, exist_ok=True)
    for name in ('current_shared_popup_checks.cs', 'current_shared_popup_validation.cs',
                 'current_window_container_checks.cs', 'current_window_factory_checks.cs', 'current_window_manager_checks.cs',
                 'story_window_operation_pump.cs'):
        shutil.copy2(ROOT / 'scripts/fixtures' / name, folder / name)
    (folder / 'CurrentSharedPopupValidation.asmdef').write_bytes(json.dumps(dict(
        name='CurrentSharedPopupValidation', references=['UniTask', 'Zjcs.Official.StoryPlayables',
        'Zjcs.Official.World.Map13MiniMapWindows', 'Zjcs.Official.WindowOperations',
        'Zjcs.Official.WindowContainers', 'Zjcs.Offline.StoryUI', 'Zjcs.Validation.NativeStoryMaskHost',
        'Unity.ugui'], includePlatforms=['Editor'])).encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    prepare(parser.parse_args().workspace)
