"""Bind the current original HomeFreeCamera and verify reused controller bodies."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
import prepare_home_camera_native as native
import prepare_unity_map13_camera_controllers as camera

RECEIPT = ROOT / 'assets/reference/home-camera-current-source-manifest.json'
RUNTIME = ROOT / 'unity/Assets/Game/Runtime/Official/HomeCamera'
CLIENT = ('CameraBaseController', 'CameraMonoProxy', 'ICameraController', 'ICameraControllerDriven',
    'CameraControlBrain', 'OrthographicCameraResolutionAdaptor', 'CameraControlUtils',
    'IgnoreUIDragController', 'DragControllerBase', 'DragControllerData', 'DragControlUtils',
    'MovementType', 'DragControllerManager', 'GmCameraControlData', 'ICameraControlManager',
    'IDragControllerManager', 'HomeCameraController', 'HomeCameraIniter', 'OrthographicCameraExtendAdaptor',
    'CameraStoryController')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalized(text):
    # Ignore mechanical imports/formatting while preserving identifier boundaries,
    # literal whitespace and multi-character operators in the actual class body.
    text = text[text.index('namespace Zjcs.Official.HomeCamera'):]
    tokens = re.findall(r'(?:\$@|@\$|@)"(?:""|[^"])*"|\$?"(?:\\.|[^"\\])*"|'
                        r"'(?:\\.|[^'\\])*'|//[^\n]*|/\*[\s\S]*?\*/|\w+|"
                        r'>>=|<<=|\?\?=|=>|==|!=|<=|>=|\+\+|--|&&|\|\||\?\?|\?\.|'
                        r'\+=|-=|\*=|/=|%=|&=|\|=|\^=|<<|>>|::|->|[^\s]', text)
    return [token for token in tokens if not token.startswith(('//', '/*'))]


def stage_manager(work, source, inputs, outputs):
    code = source.prepared_path / 'official-code/client-source'
    names = ('CameraControlManager', 'ActiveCameraControlManagerInfo', 'InactiveCameraControlManagerInfo')
    inputs.update(source.verify_code_files([code / (name + '.cs') for name in names]))
    raw = camera.clean((code / 'CameraControlManager.cs').read_text('utf-8-sig'))
    raw = raw.replace('using GameFramework;\n', '').replace('using MessagePipe;\n', '')
    raw = raw.replace(': SceneScopeBackgroundServiceBase, ICameraControlManager, IMapScopeBackgroundService, IFightScopeBackgroundService, IHomeScopeBackgroundService',
                      ': ICameraControlManager, IDisposable')
    for phase in ('Active', 'Inactive'):
        raw = raw.replace('private IPublisher<' + phase + 'CameraControlManagerInfo> m' + phase + 'CameraControlManagerPublisher',
                          'public Action<' + phase + 'CameraControlManagerInfo> ' + phase + 'Publisher')
        raw = raw.replace('m' + phase + 'CameraControlManagerPublisher.Publish(', phase + 'Publisher?.Invoke(')
    raw = raw.replace('protected override void OnActivate()', 'public void Activate()')
    raw = raw.replace('protected override void OnDeactivate()', 'public void Deactivate()')
    raw = raw.replace('protected override void Dispose()', 'public void Dispose()')
    body = raw[raw.index('public class CameraControlManager'):]
    for name in names[1:]:
        body += '\n' + camera.clean((code / (name + '.cs')).read_text('utf-8-sig'))
    text = 'using System;\nusing UnityEngine;\nusing Object = UnityEngine.Object;\nnamespace Zjcs.Official.HomeCamera\n{\n' + body + '\n}\n'
    if any(token in text for token in ('IPublisher', '[Inject]', 'override void', 'SceneScopeBackground')):
        raise ValueError('Review the current native camera manager service boundary')
    path = work / 'home-camera-native-assets/CameraControlManager.cs'
    path.write_text(text, 'utf8', newline='\n')
    relative = (RUNTIME / path.name).relative_to(ROOT).as_posix()
    token = hashlib.md5(('zjcs:current-home-camera:' + relative).encode()).hexdigest()
    meta = Path(str(path) + '.meta')
    meta.write_text('fileFormatVersion: 2\nguid: ' + token + '\nMonoImporter:\n  externalObjects: {}\n', 'utf8', newline='\n')
    outputs[relative] = sha(path)
    outputs[relative + '.meta'] = sha(meta)


def verify_shared_sources(source, inputs):
    code = source.prepared_path / 'official-code'
    historical = json.loads((ROOT / 'assets/reference/home-camera-runtime-source-manifest.json').read_bytes())
    for name in camera.COMMON:
        original = code / 'common-source' / (name + '.cs')
        old = '.tools/source-packages/current/884_156692/official-code/common-source/' + name + '.cs'
        installed = RUNTIME / (name + '.cs')
        if sha(original) != historical['inputs'][old] or sha(installed) != historical['installed_output_sha256'][installed.relative_to(ROOT).as_posix()]:
            raise ValueError('Review changed camera configuration code: ' + name)
        inputs.update(source.verify_code_files([original]))
        inputs[installed.relative_to(ROOT).as_posix()] = sha(installed)
    performance = code / 'framework-firstpass-source/Framework.Device/PerformanceLevel.cs'
    declaration = performance.read_text('utf8').replace('namespace Framework.Device;', 'namespace Zjcs.Official.HomeCamera\n{') + '\n}\n'
    if normalized(declaration) != normalized((RUNTIME / 'PerformanceLevel.cs').read_text('utf8')) or not re.search(r'Default,\s*Low,\s*Medium,\s*High,\s*Ultra', declaration):
        raise ValueError('Review the original desktop performance enum and its Medium=2 value')
    inputs.update(source.verify_code_files([performance]))
    inputs[(RUNTIME / 'PerformanceLevel.cs').relative_to(ROOT).as_posix()] = sha(RUNTIME / 'PerformanceLevel.cs')
    for name in ('BloomIntensityService', 'BloomIntensityVolumeRefreshTrigger'):
        original = code / 'launch-source' / (name + '.cs')
        inputs.update(source.verify_code_files([original]))
        raw = camera.clean(original.read_text('utf8'))
        raw = re.sub(r'^\s*GLogger\w+InterpolatedStringHandler \w+;\s*$', '', raw, flags=re.M)
        raw = re.sub(r'^\s*bool (?:flag|enabled)\d*(?: = default)?;\s*$', '', raw, flags=re.M)
        pattern = re.compile(r'(?m)^(\s*)(?:GLogger\w+InterpolatedStringHandler\s+)?(?:val|message)\d* = new GLogger\w+InterpolatedStringHandler\(')
        while match := pattern.search(raw):
            branch = re.search(r'if \((?:flag|enabled)\d*\)', raw[match.end():])
            start = match.end() + branch.start()
            _, end = camera.span(raw[start:], branch[0]); end += start
            log_start = raw.index('Log.', end); log_end = raw.index('\n', log_start)
            line = raw[log_start:log_end]
            if name == 'BloomIntensityVolumeRefreshTrigger':
                replacement = 'Debug.LogError("BloomIntensityVolumeRefreshTrigger: Volume missing on " + name);'
            elif re.search(r'Log.Error\((?:ex|exception),', line):
                replacement = 'Debug.LogException(exception);'
            else:
                severity = 'LogError' if line.startswith('Log.Error(') else 'Log'
                replacement = 'Debug.' + severity + '("BloomIntensityService: " + nameof(BloomIntensityService));'
            raw = raw[:match.start()] + '\n' + match[1] + replacement + raw[log_end:]
        raw = re.sub(r'\bex\b', 'exception', raw)
        raw = raw.replace(': BackgroundServiceBase, IBloomIntensityService', ': IBloomIntensityService')
        raw = raw.replace('protected override void Initialize()', 'public void Initialize()')
        raw = raw.replace('private IBloomIntensityService BloomIntensityService', 'public IBloomIntensityService BloomIntensityService')
        raw = raw.replace('profile.TryGet<Bloom>(ref mBloom)', 'profile.TryGet<Bloom>(out mBloom)')
        raw = re.sub(r'\(\(IStorage<[^>]+>\)\(object\)(\w+)\)\.State', r'\1.State', raw)
        raw = re.sub(r'\(\(IStorage\)(\w+)\)\.WriteStateAsync\(\)', r'\1.WriteStateAsync()', raw)
        raw = raw.replace('UniTaskExtensions.Forget(', 'CameraAsync.Observe(')
        raw = raw.replace('return (int)mPerformanceLevel >= 2;', 'return mPerformanceLevel >= PerformanceLevel.Medium;')
        first = re.search(r'(?m)^(?:\[|public |internal )', raw).start()
        converted = 'namespace Zjcs.Official.HomeCamera\n{\n' + raw[first:] + '\n}\n'
        installed = RUNTIME / (name + '.cs')
        if normalized(converted) != normalized(installed.read_text('utf8')):
            raise ValueError('Port changed current Bloom behaviour before binding: ' + name)
        inputs[installed.relative_to(ROOT).as_posix()] = sha(installed)
    safe = code / 'framework-firstpass-source/Framework/SafeAction.cs'
    inputs.update(source.verify_code_files([safe]))
    raw = safe.read_text('utf8'); start, end = camera.span(raw, 'public class SafeAction<T1>')
    raw = raw[start:end]
    start = raw.index('\t\t\t\tGLoggerErrorInterpolatedStringHandler message')
    end = raw.index('\n', raw.index('\t\t\t\tLog.Error(', start))
    raw = raw[:start] + '\t\t\t\tUnityEngine.Debug.LogException(exception);' + raw[end:]
    installed = RUNTIME / 'SafeAction.cs'
    if normalized('namespace Zjcs.Official.HomeCamera\n{\n' + raw + '\n}') != normalized(installed.read_text('utf8')):
        raise ValueError('Review the current shared camera event dispatch')
    inputs[installed.relative_to(ROOT).as_posix()] = sha(installed)
    inputs['assets/reference/home-camera-runtime-source-manifest.json'] = sha(ROOT / 'assets/reference/home-camera-runtime-source-manifest.json')


def prepare(work):
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    camera.NAMESPACE = 'Zjcs.Official.HomeCamera'
    inputs = source.verify_code_files([code / (name + '.cs') for name in CLIENT])
    verify_shared_sources(source, inputs)
    for name in CLIENT:
        original = re.sub(r'\t\[Rename\([^\n]+\n', '', (code / (name + '.cs')).read_text('utf-8-sig'))
        converted = camera.port(original, name)
        installed = RUNTIME / (name + '.cs')
        if normalized(converted) != normalized(installed.read_text('utf8')):
            raise ValueError('Port changed current camera behaviour before binding: ' + name)
        inputs[installed.relative_to(ROOT).as_posix()] = sha(installed)
    stage = work / 'home-camera-runtime'
    stage.mkdir(parents=True, exist_ok=True)
    for path in RUNTIME.glob('*.meta'):
        destination = stage / path.name
        if destination.exists() and destination.read_bytes() != path.read_bytes():
            raise ValueError('Preserve unrelated staged camera script identity: ' + path.name)
        shutil.copy2(path, destination)
    native.main(work)
    recovered = json.loads((work / 'home-camera-native-source-manifest.json').read_bytes())
    if recovered['manifest'] != source.version:
        raise ValueError('Current camera recovery selected a different official input')
    from prepare_current_partner_native import documents
    prefab = work / 'home-camera-native-assets/HomeFreeCamera.prefab'
    docs = documents(prefab.read_text('utf8'))
    root_id, = [key for key, document in docs.items()
                if document.get('GameObject', {}).get('m_Name') == 'HomeFreeCamera']
    transform = docs[root_id]['GameObject']['m_Component'][0]['component']['fileID']
    if docs[transform]['Transform']['m_Father']['fileID'] != 0:
        raise ValueError('Bind the detached current original HomeFreeCamera scene root')
    catalog = ROOT / 'unity/Assets/Game/Resources/Home/HomeCameraAssets.asset'
    before = catalog.read_bytes()
    after, count = re.subn(rb'(  FreeCamera: \{fileID: )\d+', lambda match: match[1] + str(root_id).encode(), before)
    if count != 1:
        raise ValueError('Review the single local HomeFreeCamera catalog reference')
    outputs = {}
    for name, digest in recovered['outputs'].items():
        path = work / 'home-camera-native-assets' / name
        if sha(path) != digest:
            raise ValueError('Staged current camera changed: ' + name)
        outputs['unity/Assets/Official/Home/CameraNative/Free/' + name] = digest
    stage_manager(work, source, inputs, outputs)
    payload = work / 'current-home-camera-catalog.asset'
    payload.write_bytes(after)
    outputs[catalog.relative_to(ROOT).as_posix()] = sha(payload)
    historical = ROOT / 'assets/reference/home-camera-native-source-manifest.json'
    previous = json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else json.loads(historical.read_bytes())
    # The catalog is an input until its explicitly owned root reference is replaced.
    replacements = {}
    for relative, digest in outputs.items():
        path = ROOT / relative
        if not path.exists():
            if not relative.startswith(RUNTIME.relative_to(ROOT).as_posix() + '/CameraControlManager.cs'):
                raise ValueError('Expected the existing native camera output: ' + relative)
            replacements[relative] = None
            continue
        actual = sha(path)
        expected = previous.get('outputs', previous.get('installed_output_sha256', {})).get(relative)
        if actual != digest and actual != expected:
            raise ValueError('Preserve concurrent camera work: ' + relative)
        replacements[relative] = actual
    for path in (Path(__file__), ROOT / 'scripts/prepare_home_camera_native.py',
                 ROOT / 'scripts/prepare_unity_map13_camera_controllers.py', historical):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    bindings = ROOT / 'unity/Assets/Game/Runtime/Offline/HomeCamera'
    for name in ('OfflineHomeCameraRig.cs', 'OfflineHomeCameraRigLifetime.cs', 'Zjcs.Offline.HomeCamera.asmdef'):
        for path in (bindings / name, bindings / (name + '.meta')):
            inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    for relative in ('unity/Assets/Game/Editor/HomeDecoration/HomeDecorationWindowValidation.cs',
                     'unity/Assets/Game/Editor/HomeDecoration/Zjcs.Editor.HomeDecoration.asmdef',
                     'scripts/test_home_decoration_view.ps1'):
        inputs[relative] = sha(ROOT / relative)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        free_camera=recovered, previous_outputs=replacements, outputs=outputs,
        root_id=root_id, catalog_stage=payload.name,
        scope='Current original HomeFreeCamera hierarchy, settings and Bloom profiles; reused controller, configuration, Bloom and event-dispatch bodies match verified current C# through mechanical ports. Original camera manager events and an owned native hierarchy bind decoration to actual input, drag, render and Bloom services. The production editing scope borrows and restores the retained city render camera; full native main/UI camera and city scene migration remain pending.')
    (work / RECEIPT.name).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_HOME_CAMERA_PREPARED:', len(CLIENT), 'controller sources;', len(docs), 'native objects', flush=True)


def install(work):
    proof = json.loads((work / RECEIPT.name).read_bytes())
    if proof['manifest'] != OfficialSource().version:
        raise ValueError('Use the configured current official camera source')
    for relative, digest in {**proof['inputs'], **proof['free_camera']['input_sha256']}.items():
        if sha(ROOT / relative) != digest:
            raise ValueError('Consumed camera source changed: ' + relative)
    queue = []
    for relative, digest in proof['outputs'].items():
        destination = ROOT / relative
        source = work / ('current-home-camera-catalog.asset' if relative.endswith('HomeCameraAssets.asset')
                         else 'home-camera-native-assets/' + destination.name)
        if sha(source) != digest or (sha(destination) if destination.exists() else None) not in (digest, proof['previous_outputs'][relative]):
            raise ValueError('Preserve changed current camera input/output: ' + relative)
        queue.append((source, destination))
    for source, destination in queue:
        if not destination.exists() or source.read_bytes() != destination.read_bytes():
            destination.write_bytes(source.read_bytes())
    # Replace references to this session's borrowed script metadata with their
    # installed paths so subsequent verification needs no temporary files.
    proof['free_camera']['input_sha256'] = {
        (RUNTIME / Path(path).name).relative_to(ROOT).as_posix() if (ROOT / path).is_relative_to(work / 'home-camera-runtime') else path: digest
        for path, digest in proof['free_camera']['input_sha256'].items()}
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_HOME_CAMERA_INSTALLED:', len(queue), 'outputs', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    from validation_workspace import validation_root
    work = args.workspace.resolve()
    if work == validation_root() or not work.is_relative_to(validation_root()):
        raise ValueError('Use an owned camera workspace inside output/validation')
    work.mkdir(parents=True, exist_ok=True)
    install(work) if args.install else prepare(work)
