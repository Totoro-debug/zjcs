"""Stage shared story waits and the original map-click mask in an isolated Unity project."""
import argparse
import json
import shutil
import subprocess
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
    mask_receipt = ROOT / 'assets/reference/official-map/story-mask-native-source-manifest.json'
    if mask_receipt.is_file():
        mask_payload = mask_receipt.read_bytes()
    else:
        # This isolated verifier still needs the input inventory after its
        # historical receipt was retired from the working source catalog.
        relative = mask_receipt.relative_to(ROOT).as_posix()
        removed = subprocess.run(['git', 'log', '-1', '--diff-filter=D', '--format=%H', '--', relative],
            cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf8').stdout.strip()
        parent = subprocess.run(['git', 'rev-parse', removed + '^'], cwd=ROOT, check=True,
            capture_output=True, text=True, encoding='utf8').stdout.strip()
        mask_payload = subprocess.run(['git', 'show', parent + ':' + relative], cwd=ROOT,
            check=True, capture_output=True).stdout
        import hashlib
        if hashlib.sha256(mask_payload).hexdigest() != 'c0f747bfef232823980b725102af961e24c547286d9163609d87ed0737021b72':
            raise ValueError('Retired native story mask receipt differs from its verified historical payload.')
    masks = json.loads(mask_payload)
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
