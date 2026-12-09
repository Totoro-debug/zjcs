"""Stage current mask candidates and their existing dependency closure in an owned project."""
import argparse
from collections import deque
import json
from pathlib import Path
import re
import shutil
import subprocess

from inventory_resource_source_versions import sha
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules


def prepare(work, selection_work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    plan = json.loads((work / 'story-mask-prefabs-plan.json').read_bytes())
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    lookup = json.loads((selection_work / 'guid-paths.json').read_bytes())
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    candidates = {r['path']: (ROOT / r['staged']).read_bytes() for r in plan['outputs']}
    copied = {}
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', ['Zjcs.Official.StoryMasks'])

    def committed(name):
        assert name in tracked, ('Uncommitted dependency', name)
        return subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=ROOT) if name in dirty else (ROOT / name).read_bytes()

    queue = deque(list(candidates) + ['unity/Assets/Game/Resources/StoryUI/initial-mask-hints.json'])
    while queue:
        name = queue.popleft()
        if name in copied:
            continue
        raw = candidates[name] if name in candidates else committed(name)
        target = project / Path(name).relative_to('unity')
        if name.endswith('.cs'):
            assert target.exists(), ('Missing script dependency', name)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        copied[name] = sha(raw)
        meta = committed(name + '.meta')
        Path(str(target) + '.meta').write_bytes(meta)
        copied[name + '.meta'] = sha(meta)
        for guid in set(re.findall(rb'guid:\s*([a-f0-9]{32})', raw)):
            choices = lookup.get(guid.decode(), [])
            if not choices:
                assert guid.decode() in {'0000000000000000f000000000000000', '0000000000000000e000000000000000'} or guid.decode() in {r['pointer']['guid'] for r in json.loads((ROOT / 'assets/reference/official-map/story-mask-native-source-manifest.json').read_bytes())['scripts'].values()}
                continue
            dependency, = choices
            queue.append(dependency)
    # Restore concurrent runtime edits to the committed baseline in this owned cache.
    for path in (project / 'Assets/Game/Runtime').rglob('*'):
        if not path.is_file() or path.suffix not in {'.cs', '.asmdef', '.asmref', '.meta'}:
            continue
        name = 'unity/' + path.relative_to(project).as_posix()
        if name in tracked and name in dirty:
            path.write_bytes(committed(name))
    editor = project / 'Assets/Editor/CurrentStoryMaskValidation'
    editor.mkdir(parents=True, exist_ok=True)
    fixture = ROOT / 'scripts/fixtures/current_story_mask_validation.cs'
    shutil.copy2(fixture, editor / 'CurrentStoryMaskValidation.cs')
    refs = ['Zjcs.Official.StoryMasks', 'Zjcs.Official.StoryBubbles', 'Zjcs.Official.WorldUI',
            'Unity.Newtonsoft.Json', 'Unity.TextMeshPro', 'Unity.ugui',
            'Unity.RenderPipelines.Core.Runtime', 'Unity.RenderPipelines.Universal.Runtime']
    (editor / 'CurrentStoryMaskValidation.asmdef').write_text(json.dumps(dict(name='CurrentStoryMaskValidation', references=refs, includePlatforms=['Editor'])), 'utf-8')
    copied['scripts/fixtures/current_story_mask_validation.cs'] = sha(fixture.read_bytes())
    (work / 'story-mask-validation-inputs.json').write_text(json.dumps(copied, indent=2) + '\n', 'utf-8')
    print('Prepared current masks and', len(copied), 'existing dependency files.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection-work', type=Path, required=True)
    args = parser.parse_args()
    prepare(args.work.resolve(), args.selection_work.resolve())
