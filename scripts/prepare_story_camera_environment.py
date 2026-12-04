"""Migrate the original story camera environment and input-block environment."""
import argparse
import hashlib
import json
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from validation_workspace import validation_directory
import prepare_unity_map13_camera_controllers as camera

NAMES = ('IStoryPlayEnv', 'IStoryPlayEnvSetter', 'StoryPlayEnvSetter', 'StoryPlayEnvBase',
         'StoryPlayEnvStoryCameraParam', 'StoryPlayEnvStoryCamera', 'StoryPlayEnvClickBlock')
CALLERS = ('CameraDragNode', 'EnterStoryWorldCameraNode', 'ExitStoryWorldCameraNode', 'StartStoryNode',
           'WorldCameraNode', 'CameraMoveAndUnlockAreaNode', 'StoryUtils')


def sha(raw): return hashlib.sha256(raw).hexdigest()


def prepare(install=False):
    source = OfficialSource()
    work = validation_directory()
    if work == ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    code = source.prepared_path / 'official-code/client-source'
    inputs = source.verify_code_files([code / (name + '.cs') for name in (*NAMES, *CALLERS)])
    original = source.prepared_path / 'official-code'
    inputs.update(source.verify_code_files([original / 'common-source/Common/GridGroundComponent.cs',
        original / 'common-source/MapUtils.cs', original / 'common-source/Common/AreaAgentComponent.cs',
        original / 'common-source/Common/AreaAgentComponentInfo.cs', original / 'common-source/Common/Pos2d.cs',
        original / 'framework-firstpass-source/IWindowManagerExtensions.cs']))
    retained = ROOT / 'unity/Assets/Official/World/Map/14/SharedRuntime/Console.bytes'
    shared_receipt = ROOT / 'assets/reference/official-map/map14-shared-ec-runtime-source-manifest.json'
    shared_source = next(row for row in json.loads(shared_receipt.read_bytes())['assemblies']
                         if row['path'].endswith('/Console.dll'))
    current_receipt = ROOT / 'assets/reference/official-map/current-shared-map-resources-source-manifest.json'
    if current_receipt.exists():
        current = json.loads(current_receipt.read_bytes())
        entry, = [row for row in current['outputs'] if row['path'] == retained.relative_to(ROOT).as_posix()]
        if current['manifest'] == source.version and sha(retained.read_bytes()) == entry['sha256']:
            shared_receipt, shared_source = current_receipt, entry
    if sha(retained.read_bytes()) != shared_source['sha256']:
        raise ValueError('Retained shared area runtime differs from its original receipt')
    probe = ROOT / 'scripts/inspect_world_camera_subject_methods.ps1'
    methods = []
    for label, assembly in (('retained', retained), ('current', original / 'managed/decoded/Console.dll')):
        result = work / ('story-unlock-' + label + '.json')
        subprocess.run(['pwsh', '-NoProfile', '-File', str(probe), '-AssemblyPath', str(assembly),
                        '-OutputPath', str(result), '-Selection', 'Unlock'], check=True, cwd=ROOT)
        methods.append(json.loads(result.read_bytes()))
    if methods[0] != methods[1]:
        raise ValueError('Migrate changed shared area query methods before borrowing them')
    target = ROOT / 'unity/Assets/Game/Runtime/Official/World/NativeCamera'
    output = work / 'story-camera-environment'; output.mkdir(exist_ok=True)
    receipt_path = ROOT / 'assets/reference/official-map/story-camera-environment-source-manifest.json'
    previous = json.loads(receipt_path.read_bytes()) if receipt_path.exists() else {}
    outputs = {}
    for name in NAMES:
        raw = (code / (name + '.cs')).read_text('utf8')
        raw = re.sub(r'(?ms)^\s*ILogger logger =.*?^\s*GZLoggerExtensions\.[^\n]*\n', '\n', raw)
        raw = re.sub(r'(?m)^using (?:GFrameCore\.Extensions\.ZLogger|Microsoft\.Extensions\.Logging|ZLogger);\s*\n', '', raw)
        if name == 'StoryPlayEnvBase':
            raw = re.sub(r'\s*\[Inject\]\s*protected ILogger<StoryPlayEnvManager> Logger \{ get; set; \}', '', raw)
        if name == 'StoryPlayEnvStoryCamera':
            raw = raw.replace('private IStoryHandleProxy StoryHandleProxy', 'public IStoryCameraHandle StoryHandleProxy')
        if name == 'StoryPlayEnvClickBlock':
            raw = raw.replace('private IInputOperationModule InputOperationModule', 'public Zjcs.Official.HomeCamera.InputOperationModule InputOperationModule')
            raw = raw.replace('protected IInputOperationModule InputOperationModule', 'public Zjcs.Official.HomeCamera.InputOperationModule InputOperationModule')
            raw = 'using InputOperationLayer = Zjcs.Official.HomeCamera.InputOperationLayer;\n' + raw
        text = camera.port(raw, name)
        if 'ILogger' in text or 'GZLogger' in text or 'StoryPlayEnvManager' in text:
            raise ValueError('Unresolved environment dependency: ' + name)
        files = {name + '.cs': text.encode(), name + '.cs.meta': (
            'fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:story-camera-environment:' + name).encode()).hexdigest()
            + '\nMonoImporter:\n  externalObjects: {}\n').encode()}
        for filename, raw in files.items():
            (output / filename).write_bytes(raw)
            installed = target / filename
            if installed.exists() and installed.read_bytes() != raw:
                if sha(installed.read_bytes()) != previous.get('outputs', {}).get(installed.relative_to(ROOT).as_posix()):
                    raise ValueError('Preserve existing camera environment: ' + str(installed))
            outputs[installed.relative_to(ROOT).as_posix()] = sha(raw)
            if install: installed.write_bytes(raw)
    for path in (ROOT / 'scripts/prepare_unity_map13_camera_controllers.py', ROOT / 'scripts/official_source.py',
                 ROOT / 'official-source.json', ROOT / 'scripts/prepare_story_camera_environment.py',
                 target / 'StoryCameraEnvironmentBindings.cs',
                 target / 'Zjcs.Official.World.NativeCamera.asmdef',
                 retained, shared_receipt, probe,
                 ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeCamera/OfflineWorldCameraSession.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeCamera/OfflineWorldCameraRig.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryAdapter.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeCamera.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.StoryCameraUnlock.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/World/Mainline/StoryWorldCameraMotion.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    proof = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        sharedAreaMethods=[dict(signature=row['Signature'], sha256=sha(
            json.dumps(row, sort_keys=True, separators=(',', ':')).encode())) for row in methods[1]['Methods']],
        scope='Original environment parameters, generic setters, camera reference/force/reset decisions '
              'and GameObject input-layer blocking. Logging and dependency injection have local bindings. '
              'Current island camera-unlock node uses the original motion, wait, area query and cloud-reveal '
              'order with its null shape provider. Shared area methods match current resolved IL. '
              'Durable visibility uses the existing local map save in place of the server update. '
              'Other story environments and environment-manager ordering remain separate migration work.')
    raw = (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode()
    (work / 'story-camera-environment-source-manifest.json').write_bytes(raw)
    if install:
        receipt_path.write_bytes(raw)
    print('Prepared original story camera environments:', len(NAMES))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--install', action='store_true')
    prepare(parser.parse_args().install)
