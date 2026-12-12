"""Stage the full current world-camera hierarchy in an owned isolated Unity project."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from official_apk import ROOT
from validation_assemblies import stage_runtime_modules
from prepare_story_battle_result_validation import prepare as prepare_waits


def stage_current_shared_resources(project):
    receipt = ROOT / 'assets/reference/official-map/current-shared-map-resources-source-manifest.json'
    if not receipt.exists(): return
    proof = json.loads(receipt.read_bytes())
    for row in (*proof['outputs'], *proof['bindings']):
        relative = row.get('path', row.get('installed_path'))
        if not isinstance(relative, str) or not relative:
            continue
        if not relative.startswith(('unity/Assets/Official/World/', 'unity/Assets/Game/Resources/Map',
                                    'unity/Assets/Game/Resources/World/')):
            continue
        source = ROOT / relative
        if hashlib.sha256(source.read_bytes()).hexdigest() != row.get('sha256', row.get('installed_sha256')):
            raise ValueError('Current shared validation resource changed: ' + relative)
        destination = project / Path(relative).relative_to('unity')
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        metadata = Path(str(source) + '.meta')
        if metadata.exists(): shutil.copy2(metadata, str(destination) + '.meta')


    # Shared player state evaluates the original tag condition with the full
    # current table in every shared-world validation, including cold restore.
    completion = json.loads((ROOT / 'assets/reference/official-map/current-map-logic-completion-source-manifest.json').read_bytes())
    for relative, digest in completion['outputs'].items():
        source = ROOT / relative
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('Current logic-tag validation resource changed: ' + relative)
        target = project / Path(relative).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    project = work / 'world-unity'
    if not project.exists(): prepare_waits(work)
    stage_runtime_modules(project, ROOT / 'unity/Assets/Game/Runtime', [
        'Zjcs.Offline.World.NativeCamera', 'Zjcs.Official.World.NativeMap13Labels',
        'AK.Wwise.Unity.API', 'AK.Wwise.Unity.MonoBehaviour', 'Zjcs.Offline.HomeCamera', 'Zjcs.Official.HomeCameraInput'])
    stage_current_shared_resources(project)
    staged_proof = work / 'current-world-camera-source-manifest.json'
    proof_path = staged_proof if staged_proof.is_file() else ROOT / 'assets/reference/official-map/current-world-camera-source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    for relative, digest in proof['outputs'].items():
        if relative.startswith('unity/Assets/Game/Runtime/'):
            continue  # Stage current code from its actual assembly closure above.
        source = work / 'world-camera-current' / relative if proof_path == staged_proof else ROOT / relative
        if hashlib.sha256(source.read_bytes()).hexdigest() != digest:
            raise ValueError('Current world-camera validation asset changed: ' + relative)
        target = project / Path(relative).relative_to('unity'); target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    for relative in ('Assets/Official/Combat/NativeSound/Plugins',
                     'Assets/Official/Combat/NativeSound/Resources/Combat/Wwise',
                     'Assets/Official/World/Map/10/Resources/Map10/Textures'):
        shutil.copytree(ROOT / 'unity' / relative, project / relative, dirs_exist_ok=True)
    relative = Path('Assets/Official/World/Map/10/map10.geom.bytes')
    for suffix in ('', '.meta'):
        target = Path(str(project / relative) + suffix); target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(str(ROOT / 'unity' / relative) + suffix, target)
    target = project / 'Assets/Resources/WorldCameraValidation/map10.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'unity/Assets/Official/World/Map/10/map10.json', target)
    folder = project / 'Assets/Editor/CurrentWorldCameraValidation'; folder.mkdir(exist_ok=True)
    shutil.copy2(ROOT / 'scripts/fixtures/current_world_camera_validation.cs', folder / 'CurrentWorldCameraValidation.cs')
    (folder / 'Zjcs.Validation.CurrentWorldCamera.asmdef').write_bytes(json.dumps(dict(
        name='Zjcs.Validation.CurrentWorldCamera', includePlatforms=['Editor'], references=[
            'Zjcs.Offline.World.NativeCamera', 'Zjcs.Official.World.NativeCamera',
            'Zjcs.Official.HomeCamera', 'Zjcs.Official.StoryNodes', 'Zjcs.Official.ProfessionUI',
            'Zjcs.Presentation.World', 'Cinemachine', 'AK.Wwise.Unity.API', 'AK.Wwise.Unity.MonoBehaviour',
            'Zjcs.Official.HomeCameraInput', 'Unity.ugui', 'Zjcs.Offline.Progression',
            'Zjcs.Offline.World.MainlinePlayerState', 'Zjcs.Offline.World.NativeMap14SharedEntities'])).encode())
    # Compile the existing shared Home camera caller against the updated public
    # window-event surface as well; its full unrelated fixture is not rerun here.
    folder = project / 'Assets/Editor/SharedHomeCameraCompile'; folder.mkdir(exist_ok=True)
    source = (ROOT / 'scripts/fixtures/home_camera_native_validation.cs').read_text('utf8')
    home_path = ROOT / 'assets/reference/home-camera-native-source-manifest.json'
    if home_path.is_file():
        home_payload = home_path.read_bytes()
    else:
        relative = home_path.relative_to(ROOT).as_posix()
        removed = subprocess.run(['git', 'log', '-1', '--diff-filter=D', '--format=%H', '--', relative],
            cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf8').stdout.strip()
        if not removed:
            raise FileNotFoundError(home_path)
        parent = subprocess.run(['git', 'rev-parse', removed + '^'], cwd=ROOT, check=True,
            capture_output=True, text=True, encoding='utf8').stdout.strip()
        home_payload = subprocess.run(['git', 'show', parent + ':' + relative], cwd=ROOT,
            check=True, capture_output=True).stdout
        if hashlib.sha256(home_payload).hexdigest() != '5ae3a7a0ed85969c774ecd0933b7e0748097bcf5750d2ad12b07fe05ad344191':
            raise ValueError('Retired home camera validation receipt differs from its verified historical payload.')
    home = json.loads(home_payload)
    for name, guid in home['free_camera']['staged_guids'].items():
        source = source.replace('__' + name.upper() + '_GUID__', guid)
    for name, guid in home['main_camera']['ui_camera']['staged_guids'].items():
        source = source.replace('__UI_' + name.upper() + '_GUID__', guid)
    source = source.replace('__MAIN_PREFAB_GUID__', home['main_camera']['staged_main']['prefab_guid'])
    position = home['main_camera']['ui_camera']['ancestor_transforms'][0]['fields']['m_LocalPosition']
    for axis in ('x', 'y', 'z'):
        source = source.replace('__UI_PARENT_' + axis.upper() + '__', repr(position[axis]))
    (folder / 'HomeCameraNativeValidation.cs').write_bytes(source.encode('utf8'))
    (folder / 'SharedHomeCameraCompile.asmdef').write_bytes(json.dumps(dict(
        name='Zjcs.Validation.SharedHomeCameraCompile', includePlatforms=['Editor'], references=[
            'Zjcs.Official.HomeCamera', 'Cinemachine', 'Unity.RenderPipelines.Core.Runtime',
            'Unity.RenderPipelines.Universal.Runtime', 'AK.Wwise.Unity.API', 'AK.Wwise.Unity.MonoBehaviour',
            'Zjcs.Offline.HomeCamera', 'Zjcs.Offline.State', 'Zjcs.Official.HomeCameraInput'])).encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    prepare(parser.parse_args().workspace)
