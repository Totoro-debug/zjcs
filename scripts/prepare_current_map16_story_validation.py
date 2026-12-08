"""Stage selected Map16 story candidates and unchanged production DTOs for Unity import."""
import argparse
import json
import re
import shutil
from pathlib import Path

from official_source import ROOT
from validation_assemblies import stage_runtime_modules
from prepare_unity_map16_story_runtime import sha, write_json


def prepare(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    project = work / 'story-unity'
    project.mkdir(exist_ok=True)
    for folder in ('Packages', 'ProjectSettings'):
        (project / folder).mkdir(exist_ok=True)
    manifest = json.loads((ROOT / 'unity/Packages/manifest.json').read_bytes())
    manifest['dependencies'] = {name: value for name, value in manifest['dependencies'].items()
                                if not value.startswith('file:') and name not in ('com.unity.textmeshpro', 'com.unity.ugui')}
    write_json(project / 'Packages/manifest.json', manifest)
    shutil.copyfile(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    selected = stage_runtime_modules(project, runtime, ['Zjcs.Combat.Official', 'Zjcs.Offline.World'],
                                     allowed_external={'Unity.Newtonsoft.Json'})
    dto = project / 'Assets/Map16StoryRuntime'
    dto.mkdir(exist_ok=True)
    path = runtime / 'Presentation/World/OfficialMap10RuntimeData.cs'
    shutil.copyfile(path, dto / path.name)
    write_json(dto / 'Map16StoryRuntime.asmdef', dict(name='Map16StoryRuntime',
               references=sorted(selected | {'Unity.Newtonsoft.Json'})))
    files = []
    for name in ('story-source.json', 'stories.json'):
        source = work / 'map16-story-current' / name
        destination = project / 'Assets/Resources/Map16' / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        shutil.copyfile(Path(str(source) + '.meta'), Path(str(destination) + '.meta'))
        files.append(dict(path=destination.relative_to(project).as_posix(), sha256=sha(source.read_bytes())))
    editor = project / 'Assets/Map16StoryValidation'
    editor.mkdir(exist_ok=True)
    fixture = ROOT / 'scripts/fixtures/current_map16_story_validation.cs'
    shutil.copyfile(fixture, editor / 'CurrentMap16StoryValidation.cs')
    write_json(editor / 'Map16StoryValidation.asmdef', dict(name='Map16StoryValidation',
               includePlatforms=['Editor'], references=['Map16StoryRuntime', 'Unity.Newtonsoft.Json']))
    inputs = {path.relative_to(ROOT).as_posix(): sha(path.read_bytes()),
              fixture.relative_to(ROOT).as_posix(): sha(fixture.read_bytes())}
    for name in ('OfficialMainlineInteractionCatalog.cs', 'OfficialMainlineMapProfile.cs'):
        source = runtime / 'Presentation/World/Mainline' / name
        shutil.copyfile(source, dto / name)
        inputs[source.relative_to(ROOT).as_posix()] = sha(source.read_bytes())
    source = runtime / 'Presentation/World/Mainline/IMainlineMapModule.cs'
    raw = source.read_bytes()
    declaration = re.search(rb'    \[Flags\]\r?\n    public enum MainlineMapFeatures\s*\{[^}]+\}', raw)[0]
    (dto / 'MainlineMapFeatures.cs').write_bytes(b'using System;\nnamespace Zjcs.Presentation.World {\n' + declaration + b'\n}\n')
    inputs[source.relative_to(ROOT).as_posix()] = sha(raw)
    for staged in (project / 'Assets/Game/Runtime').rglob('*.cs'):
        source = runtime / staged.relative_to(project / 'Assets/Game/Runtime')
        assert source.read_bytes() == staged.read_bytes()
        inputs[source.relative_to(ROOT).as_posix()] = sha(staged.read_bytes())
    for name in ('scripts/prepare_current_map16_story_validation.py', 'scripts/validation_assemblies.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    write_json(work / 'map16-story-validation-fixture.json', dict(files=files))
    write_json(work / 'map16-story-validation-overlay.json', dict(project=str(project), inputs=inputs, files=files))
    print(project, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work.resolve())
