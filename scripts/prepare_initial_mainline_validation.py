"""Stage shared guide execution and original audio checks in an owned Unity project."""
import argparse
import json
from pathlib import Path
import shutil
import wave
import uuid

from validation_workspace import require_temporary_unity_project
from validation_assemblies import stage_runtime_modules, resolve_runtime_modules

ROOT = Path(__file__).resolve().parents[1]


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    project = work / 'initial-unity'
    (project / 'ProjectSettings').mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    project = require_temporary_unity_project(project)
    editor = project / 'Assets/Editor'
    editor.mkdir(parents=True, exist_ok=True)
    audio = project / 'Assets/Resources/Home/FurnitureStoryAudio'
    audio.mkdir(parents=True, exist_ok=True)
    proof = json.loads((ROOT / 'assets/reference/character-creation/initial-mainline-runtime-source-manifest.json').read_bytes())
    clips = []
    for row in proof['voices']:
        source = ROOT / row['path']
        shutil.copyfile(source, audio / source.name)
        shutil.copyfile(Path(str(source) + '.meta'), audio / (source.name + '.meta'))
        with wave.open(str(source), 'rb') as wav:
            clips.append(dict(eventKey=row['event'], clip='Home/FurnitureStoryAudio/' + source.stem,
                channels=wav.getnchannels(), sampleRate=wav.getframerate(), frames=wav.getnframes()))
    (audio.parent / 'FurnitureStoryAudioValidation.json').write_text(json.dumps(dict(clips=clips)), 'utf8')
    fixture = (ROOT / 'scripts/fixtures/home_furniture_story_audio_validation.cs').read_text('utf8')
    fixture = fixture.replace('records.clips.Length == 13', 'records.clips.Length == ' + str(len(clips)))
    fixture = fixture.replace('Thirteen original dialogue voices', 'Complete original initial mainline voices')
    (editor / 'HomeFurnitureStoryAudioValidation.cs').write_text(fixture, 'utf8', newline='\n')
    runtime = project / 'Assets/Runtime'
    runtime.mkdir(exist_ok=True)
    for source in ['Offline/Home/HomeTutorialCatalog.cs', 'Presentation/Home/HomeTutorialRunner.cs']:
        shutil.copyfile(ROOT / 'unity/Assets/Game/Runtime' / source, runtime / Path(source).name)
    shutil.copyfile(ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/HomeForcedStoryActionPlayer.cs', runtime / 'HomeForcedStoryActionPlayer.cs')
    actor_data = project / 'Assets/Resources/Home/forced-story-actions.json'
    shutil.copyfile(ROOT / 'unity/Assets/Game/Resources/Home/forced-story-actions.json', actor_data)
    shutil.copyfile(ROOT / 'scripts/fixtures/home_forced_story_actions_validation.cs', editor / 'HomeForcedStoryActionsValidation.cs')
    shutil.copytree(ROOT / 'unity/Assets/Official/Home/NativeAnimators', project / 'Assets/Official/Home/NativeAnimators', dirs_exist_ok=True)
    shutil.copyfile(ROOT / 'assets/reference/character-creation/home-animators-source-manifest.json',
        project / 'Assets/Resources/Home/HomeAnimatorValidation.json')
    shutil.copyfile(ROOT / 'scripts/fixtures/home_animators_validation.cs', editor / 'HomeAnimatorsValidation.cs')
    resources = project / 'Assets/StreamingAssets/Home'
    resources.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / 'unity/Assets/StreamingAssets/Home/initial-tutorials.json', resources / 'initial-tutorials.json')
    shutil.copyfile(ROOT / 'scripts/fixtures/initial_mainline_graph_validation.cs', editor / 'InitialMainlineGraphValidation.cs')
    for directory in ('Packages', 'ProjectSettings'):
        (project / directory).mkdir(exist_ok=True)
    shutil.copyfile(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', project / 'ProjectSettings/ProjectVersion.txt')
    (project / 'Packages/manifest.json').write_text(json.dumps(dict(dependencies={
        'com.unity.modules.audio': '1.0.0', 'com.unity.modules.jsonserialize': '1.0.0',
        'com.unity.modules.animation': '1.0.0',
        'com.unity.nuget.newtonsoft-json': '3.2.1'})), 'utf8')
    print(project)


def prepare_compile(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('An owned validation workspace is required')
    project = work / ('compile-unity-' + uuid.uuid4().hex[:8])
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    modules, selected, _ = resolve_runtime_modules(runtime, ['Zjcs.Presentation.Home'])
    roots = [modules[name].parent for name in sorted(selected)] + [ROOT / 'unity/Packages', ROOT / 'unity/Assets/Spine']
    # Snapshot only the shared module closure, bundled packages and its SDK.
    # Runtime assets are validated separately and are not needed for compilation.
    import hashlib
    hashes = {}
    for folder in roots:
        for path in folder.rglob('*'):
            if path.is_symlink() or path.is_junction():
                raise ValueError('Linked compilation input: ' + str(path))
            if path.is_file():
                if folder.is_relative_to(runtime):
                    suffix = Path(str(path)[:-5]).suffix if path.suffix == '.meta' else path.suffix
                    if suffix not in ('.cs', '.asmdef', '.asmref'):
                        continue
                if path in hashes:
                    continue
                hashes[path] = hashlib.sha256(path.read_bytes()).hexdigest()
    stage_runtime_modules(project, runtime, ['Zjcs.Presentation.Home'])
    shutil.copytree(ROOT / 'unity/Packages', project / 'Packages')
    shutil.copytree(ROOT / 'unity/Assets/Spine', project / 'Assets/Spine')
    latest = set()
    for folder in roots:
        for path in folder.rglob('*'):
            if path.is_symlink() or path.is_junction():
                raise ValueError('Linked compilation input: ' + str(path))
            if not path.is_file():
                continue
            if folder.is_relative_to(runtime):
                suffix = Path(str(path)[:-5]).suffix if path.suffix == '.meta' else path.suffix
                if suffix not in ('.cs', '.asmdef', '.asmref'):
                    continue
            latest.add(path)
    if latest != set(hashes):
        raise RuntimeError('Compilation input file list changed during preparation')
    observed = {}
    for target in project.rglob('*'):
        if not target.is_file():
            continue
        source = ROOT / 'unity' / target.relative_to(project)
        expected = hashes.get(source, hashlib.sha256(source.read_bytes()).hexdigest())
        if hashlib.sha256(target.read_bytes()).hexdigest() != expected or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise RuntimeError('Compilation input changed: ' + str(source))
        observed[source.relative_to(ROOT / 'unity').as_posix()] = expected
    settings = project / 'ProjectSettings'
    settings.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / 'unity/ProjectSettings/ProjectVersion.txt', settings / 'ProjectVersion.txt')
    editor = project / 'Assets/Editor'
    editor.mkdir(exist_ok=True)
    shutil.copyfile(ROOT / 'scripts/fixtures/initial_character_profile_validation.cs', editor / 'InitialCharacterProfileValidation.cs')
    (editor / 'InitialMainlineCompileCheck.cs').write_text(
        'public static class InitialMainlineCompileCheck { public static void Run() { '
        'UnityEngine.Debug.Log("INITIAL_MAINLINE_COMPILE_PASSED"); UnityEditor.EditorApplication.Exit(0); } }', 'utf8')
    (project / 'compilation-inputs.json').write_text(json.dumps(observed, indent=2), 'utf8')
    print(project)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--compile', action='store_true')
    args = parser.parse_args()
    prepare_compile(args.workspace) if args.compile else prepare(args.workspace)
