"""Stage shared story waits and the original map-click mask in an isolated Unity project."""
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
            'Zjcs.Presentation.World', 'Zjcs.Presentation.Combat', 'Zjcs.Offline.Story',
            'Zjcs.Official.StoryMasks', 'Zjcs.Official.StoryNodes', 'Zjcs.Official.ProfessionUI',
            'Zjcs.Offline.StoryUI', 'Unity.ugui'])), 'utf8')
    shutil.copy2(ROOT / 'scripts/fixtures/story_battle_result_runtime_validation.cs',
                 editor / 'StoryBattleResultRuntimeValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/story_state_wait_runtime_validation.cs',
                 editor / 'StoryStateWaitRuntimeValidation.cs')
    shutil.copy2(ROOT / 'scripts/fixtures/story_map_click_runtime_validation.cs',
                 editor / 'StoryMapClickRuntimeValidation.cs')
    masks = json.loads((ROOT / 'assets/reference/official-map/story-mask-native-source-manifest.json').read_bytes())
    for name in set(masks['installed']) | set(masks['shared_resources']):
        source = ROOT / name
        target = project / Path(name).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        meta = Path(str(source) + '.meta')
        if meta.is_file():
            shutil.copy2(meta, Path(str(target) + '.meta'))
    print(project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
