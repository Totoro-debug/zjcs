"""Recover the complete current shared WorldCamera prefab and bind original components."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import PartnerNativeRecovery, documents, identity, pointer
from prepare_current_home_camera import normalized
from prepare_partner_card_native import guid
from prepare_unity_story_playable_runtime import logging_adapter
from home_native_assets import write_staged_assets
import prepare_unity_map13_camera_controllers as camera

RUNTIME = ROOT / 'unity/Assets/Game/Runtime/Official/World/NativeCamera'
ASSETS = ROOT / 'unity/Assets/Official/World/Shared/NativeCameraCurrent'
RECEIPT = ROOT / 'assets/reference/official-map/current-world-camera-source-manifest.json'
EXTRA = ('MapMeCharacterUIBase', 'WorldCameraIniter', 'FollowCameraController',
         'WorldCameraFixedController', 'WorldCameraInitialControllerType',
         'IWorldCameraInitialControllerBridge', 'MapCameraManager', 'MapUICameraBinder',
         'AudioListenerFollowZ', 'ZSetUtils')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def tokens(text):
    return normalized(text.replace(camera.NAMESPACE, 'Zjcs.Official.HomeCamera'))


def adapt(text, name):
    text = re.sub(r'\t\[Rename\([^\n]+\n', '', text)
    text = text.replace('namespace Common;\n', '')
    if name in EXTRA:
        text, _ = logging_adapter(text)
        text = text.replace('private IMapMyCharacterManagerProxy MapMyCharacterManager',
                            'public ICameraMapCharacters MapMyCharacterManager')
        text = text.replace('IMyMapController', 'ICameraMapCharacter')
        text = text.replace('private IMapRootManagerProxy RootManager', 'public IWorldCameraRootManager RootManager')
        text = text.replace('MeManager.MainPlayer', 'WorldPlayer')
        text = text.replace('myMapController.ActionAgentComponent.FindAction(ActionType.TeamMember).IsValid()', 'myMapController.IsTeamMember')
        if name == 'WorldCameraIniter':
            text = text.replace('public ICameraMapCharacters MapMyCharacterManager', 'public new ICameraMapCharacters MapMyCharacterManager')
            text = text.replace('public CameraControlBrain ControlBrain;',
                                'public IWorldCameraPlayer WorldPlayer { get; set; }\n\tpublic CameraControlBrain ControlBrain;')
        if name == 'AudioListenerFollowZ':
            text = text.replace('private ICameraControlManager CameraControlManager', 'public ICameraControlManager CameraControlManager')
    converted = camera.port(text, name)
    if name == 'MapMeCharacterUIBase':
        converted = 'using UIBase = Zjcs.Official.World.NativeMap13Labels.UIBase;\n' + converted
    if name == 'ICameraControlManager':
        converted = 'using Zjcs.Official.HomeCamera;\n' + converted
    return converted


def scene_culler(text):
    text = camera.clean(text).replace('using GameFramework;\n', '')
    text = text.replace('private IPerformanceSetting PerformanceSetting', 'public ICameraPerformanceSetting PerformanceSetting')
    text = text.replace('\tprivate bool mIsCulling;', '\tpublic ICameraWindowEvents WindowEvents { get; set; }\n'
                        '\tpublic ICameraSceneEvents SceneEvents { get; set; }\n\tprivate bool mIsCulling;')
    text = text.replace('WindowManager.Instance', 'WindowEvents').replace('MySceneManager.Instance', 'SceneEvents')
    text = text.replace('Action<SceneData>', 'Action<CameraSceneData>').replace('OnScenceLoad(SceneData sceneData)', 'OnScenceLoad(CameraSceneData sceneData)')
    for field in ('mCamera.cullingMask', 'mFullScreenUICullingMask', 'mCacheCameraLayer'):
        text = text.replace('LayerMask.op_Implicit(' + field + ')', field)
    pattern = re.compile(r'(?m)^([ \t]*)(?:GLogger\w+InterpolatedStringHandler\s+)?(?:val|message)\d* = new GLogger\w+InterpolatedStringHandler\(')
    while match := pattern.search(text):
        branch = re.search(r'if \((?:flag|enabled)\d*\)', text[match.end():])
        start = match.end() + branch.start()
        _, end = camera.span(text[start:], branch[0]); end += start
        log_start = text.index('Log.', end); log_end = text.index('\n', log_start)
        line = text[log_start:log_end]
        severity = 'LogError' if line.startswith('Log.Error(') else 'LogWarning' if line.startswith('Log.Warn(') else 'Log'
        text = text[:match.start()] + match[1] + 'Debug.' + severity + '("CameraSceneLayerCuller");' + text[log_end:]
    text = re.sub(r'(?m)^\s*(?:GLogger\w+InterpolatedStringHandler\s+\w+|bool (?:flag|enabled)\d*(?: = default)?)\s*;\s*$', '', text)
    if any(token in text for token in ('GLogger', 'LayerMask.op_Implicit', 'WindowManager', 'Log.Error(')):
        raise ValueError('Review current camera-culling dependency conversion')
    first = re.search(r'(?m)^(?:\[|public |internal )', text).start()
    return text[:first] + 'namespace Zjcs.Official.HomeCamera\n{\n' + text[first:].rstrip() + '\n}\n'


def prepare(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    source = OfficialSource()
    stage = work / 'world-camera-current'
    inputs, outputs, replaces = {}, {}, {}

    def emit(path, raw):
        relative = path.relative_to(ROOT).as_posix()
        target = stage / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        outputs[relative] = sha(raw)
        replaces[relative] = sha(path.read_bytes()) if path.exists() else None

    def metadata(path, importer='MonoImporter'):
        meta = Path(str(path) + '.meta')
        raw = meta.read_bytes() if meta.exists() else (
            'fileFormatVersion: 2\nguid: ' + hashlib.md5(('zjcs:current-world-camera:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
            + '\n' + importer + ':\n  externalObjects: {}\n').encode()
        emit(meta, raw)

    code = source.prepared_path / 'official-code'
    originals = []
    for area, names in (('client-source', camera.CLIENT + list(EXTRA)), ('common-source', camera.COMMON + ['WorldCameraMode'])):
        for name in names:
            path = code / area / (name + '.cs')
            if not path.exists(): path = code / area / 'Common' / (name + '.cs')
            originals.append(path)
            converted = adapt(path.read_text('utf-8-sig'), name)
            installed = RUNTIME / (name + '.cs')
            if installed.exists() and tokens(converted) == tokens(installed.read_text('utf8')):
                inputs[installed.relative_to(ROOT).as_posix()] = sha(installed.read_bytes())
            else:
                emit(installed, converted.encode())
                metadata(installed)
    # Reuse the already migrated shared manager and SafeAction implementation.
    # The brain has a different namespace, so its typed manager belongs to this scope.
    manager = ROOT / 'unity/Assets/Game/Runtime/Official/HomeCamera/CameraControlManager.cs'
    text = 'using Zjcs.Official.HomeCamera;\n' + manager.read_text('utf8').replace('namespace Zjcs.Official.HomeCamera', 'namespace ' + camera.NAMESPACE)
    emit(RUNTIME / manager.name, text.encode()); metadata(RUNTIME / manager.name)
    for name in ('CameraControlManager', 'ActiveCameraControlManagerInfo', 'InactiveCameraControlManagerInfo'):
        originals.append(code / 'client-source' / (name + '.cs'))
    inputs[manager.relative_to(ROOT).as_posix()] = sha(manager.read_bytes())
    inputs['assets/reference/home-camera-current-source-manifest.json'] = sha((ROOT / 'assets/reference/home-camera-current-source-manifest.json').read_bytes())
    home = ROOT / 'unity/Assets/Game/Runtime/Official/HomeCamera'
    path = code / 'client-source/CameraSceneLayerCuller.cs'
    originals.append(path)
    emit(home / path.name, scene_culler(path.read_text('utf8')).encode())
    path = home / 'CameraCullingContracts.cs'
    inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    path = code / 'launch-source/CameraPerformanceSetter.cs'
    originals.append(path)
    text = camera.clean(path.read_text('utf8')).replace('private IBloomIntensityService BloomIntensityService', 'public IBloomIntensityService BloomIntensityService')
    first = re.search(r'(?m)^(?:\[|public |internal )', text).start()
    converted = text[:first] + 'namespace Zjcs.Official.HomeCamera\n{\n' + text[first:].rstrip() + '\n}\n'
    if normalized(converted) != normalized((home / path.name).read_text('utf8')):
        raise ValueError('Migrate changed shared camera performance behavior')
    inputs[(home / path.name).relative_to(ROOT).as_posix()] = sha((home / path.name).read_bytes())
    current_home = json.loads((ROOT / 'assets/reference/home-camera-current-source-manifest.json').read_bytes())
    for path in (code / 'launch-source/BloomIntensityVolumeRefreshTrigger.cs', home / 'BloomIntensityVolumeRefreshTrigger.cs'):
        relative = path.relative_to(ROOT).as_posix()
        if sha(path.read_bytes()) != current_home['inputs'][relative]:
            raise ValueError('Verify changed shared bloom behavior: ' + relative)
        inputs[relative] = sha(path.read_bytes())
    inputs.update(source.verify_code_files(originals))
    contracts = RUNTIME / 'WorldCameraBindings.cs'
    inputs[contracts.relative_to(ROOT).as_posix()] = sha(contracts.read_bytes())
    metadata(contracts)
    services = ROOT / 'unity/Assets/Game/Runtime/Offline/World/NativeCamera/OfflineMap13CameraServices.cs'
    inputs[services.relative_to(ROOT).as_posix()] = sha(services.read_bytes())
    offline = services.parent
    for name in ('WorldCameraAssets.cs', 'OfflineWorldCameraRig.cs'):
        path = offline / name
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        metadata(path)
    path = offline / 'Zjcs.Offline.World.NativeCamera.asmdef'
    inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())

    assembly = RUNTIME / 'Zjcs.Official.World.NativeCamera.asmdef'
    definition = json.loads(assembly.read_bytes())
    for name in ('Zjcs.Official.HomeCamera', 'Zjcs.Official.World.NativeMap13Labels'):
        if name not in definition['references']: definition['references'].append(name)
    emit(assembly, (json.dumps(definition, indent=2) + '\n').encode())

    recovery = PartnerNativeRecovery(bundle='defaultpackage_assets_prefabs_map_common_entityui.bundle')
    recovery.recover('WorldCamera', work / 'world-camera-native-recovery', bundle=recovery.bundle,
                     native_relative='Prefabs/Map/Common/EntityUI/WorldCamera.prefab')
    recovery.finalize()
    native, intermediate, panel, record = recovery.outputs[0]
    if panel['unresolved'] or len(panel['objectMap']) != 45:
        raise ValueError('Recover the complete current original WorldCamera hierarchy')
    if set(panel['external']) != {'cab-38be27e86f58151753c8cdc1fc93215b:3114153764899500196'}:
        raise ValueError('Review changed original world-camera volume dependencies')

    bindings = {name: RUNTIME / (name + '.cs.meta') for name in
        ('MapCameraManager', 'OrthographicCameraResolutionAdaptor', 'CameraControlBrain', 'WorldCameraIniter',
         'IgnoreUIDragController', 'FollowCameraController', 'AudioListenerFollowZ')}
    home = ROOT / 'unity/Assets/Game/Runtime/Official/HomeCamera'
    bindings.update({name: home / (name + '.cs.meta') for name in
                     ('CameraSceneLayerCuller', 'CameraPerformanceSetter', 'BloomIntensityVolumeRefreshTrigger')})
    bindings['StoryNodeRegister'] = ROOT / 'unity/Assets/Game/Runtime/Official/StoryNodes/StoryNodeRegister.cs.meta'
    package = ROOT / 'unity/Packages/com.unity.cinemachine/Runtime'
    bindings.update({name: package / (folder + '/' + name + '.cs.meta') for name, folder in
        (('CinemachineVirtualCamera', 'Behaviours'), ('CinemachineBrain', 'Behaviours'),
         ('CinemachinePipeline', 'Behaviours'), ('CinemachineTransposer', 'Components'),
         ('CinemachineImpulseListener', 'Impulse'))})
    bindings['UniversalAdditionalCameraData'] = ROOT / 'unity/Packages/com.unity.render-pipelines.universal/Runtime/UniversalAdditionalCameraData.cs.meta'
    core = ROOT / 'unity/Library/PackageCache/com.unity.render-pipelines.core@14.0.11/Runtime/Volume'
    bindings['Volume'] = core / 'Volume.cs.meta'
    for name in ('AkGameObj', 'AkAudioListener'):
        bindings[name] = ROOT / 'unity/Assets/Game/Runtime/Official/Wwise/MonoBehaviour/Runtime' / (name + '.cs.meta')
    if {row['type'] for row in panel['scripts']} != set(bindings):
        raise ValueError('Bind every current original world-camera component')

    def staged(path):
        relative = path.relative_to(ROOT).as_posix()
        if relative in outputs: return stage / relative
        inputs[relative] = sha(path.read_bytes())
        return path

    for row in panel['scripts']:
        panel['documents'][row['nativeFileID']]['MonoBehaviour']['m_Script'] = dict(
            fileID=11500000, guid=guid(staged(bindings[row['type']])), type=3)
    volume_row, = [r for r in panel['scripts'] if r['type'] == 'Volume']
    volume, = [obj for obj in recovery.objects if identity(obj) == volume_row['original']]
    profile = pointer(recovery.fields(volume)['sharedProfile'], volume)
    bloom, = [pointer(entry, profile) for entry in recovery.fields(profile)['components']]
    settings = recovery.apk.asset('defaultpackage_assets_scriptableconfig_modules_camera.bundle', '/CameraControlSettings.asset')
    asset_paths = dict(profile=recovery.native / 'Settings/Volume/Global Volume Profile.asset',
                       bloom=recovery.native / 'MonoBehaviour/Bloom_0.asset',
                       settings=recovery.native / 'ScriptableConfig/Modules/Camera/CameraControlSettings.asset')
    script_paths = dict(profile=core / 'VolumeProfile.cs.meta',
                        bloom=ROOT / 'unity/Packages/com.unity.render-pipelines.universal/Runtime/Overrides/Bloom.cs.meta',
                        settings=RUNTIME / 'CameraControlSettings.cs.meta')
    keys = {name: hashlib.md5(('zjcs:current-world-camera:' + name).encode()).hexdigest()
            for name in ('prefab', 'profile', 'bloom', 'settings')}
    queue, source_assets = [], {}
    for name, obj in (('profile', profile), ('bloom', bloom), ('settings', settings)):
        docs = documents(asset_paths[name].read_text('utf8'))
        if set(docs) != {11400000}: raise ValueError('Original camera asset structure changed')
        target = docs[11400000]['MonoBehaviour']
        target['m_Script'] = dict(fileID=11500000, guid=guid(staged(script_paths[name])), type=3)
        for key, value in recovery.fields(obj).items():
            if key in ('m_GameObject', 'm_Enabled', 'm_Script', 'm_Name'): continue
            if name == 'profile' and key == 'components': value = [dict(fileID=11400000, guid=keys['bloom'], type=2)]
            elif name == 'bloom' and key == 'dirtTexture':
                if value['m_Value']['m_PathID']: raise ValueError('Recover the original bloom dirt texture')
                value = dict(value, m_Value=dict(fileID=0))
            target[key] = value
        queue.append((Path(name + '.asset'), keys[name], docs))
        source_assets[name] = dict(original=identity(obj), sha256=sha(obj.get_raw_data()),
                                   provenance=recovery.apk.provenance(obj), fields=recovery.fields(obj))
    panel['documents'][volume_row['nativeFileID']]['MonoBehaviour']['sharedProfile'] = dict(fileID=11400000, guid=keys['profile'], type=2)
    queue.append((Path('WorldCamera.prefab'), keys['prefab'], panel['documents']))
    converted = work / 'world-camera-native-assets'
    for name in write_staged_assets(queue, converted):
        emit(ASSETS / name, (converted / name).read_bytes())
    catalog = ROOT / 'unity/Assets/Game/Resources/WorldCameraAssets.asset'
    catalog_script = guid(staged(offline / 'WorldCameraAssets.cs.meta'))
    text = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
        '  m_ObjectHideFlags: 0\n  m_CorrespondingSourceObject: {fileID: 0}\n  m_PrefabInstance: {fileID: 0}\n'
        '  m_PrefabAsset: {fileID: 0}\n  m_GameObject: {fileID: 0}\n  m_Enabled: 1\n  m_EditorHideFlags: 0\n'
        '  m_Script: {fileID: 11500000, guid: ' + catalog_script + ', type: 3}\n'
        '  m_Name: WorldCameraAssets\n  m_EditorClassIdentifier:\n'
        '  Prefab: {fileID: ' + str(panel['root']) + ', guid: ' + keys['prefab'] + ', type: 3}\n'
        '  Settings: {fileID: 11400000, guid: ' + keys['settings'] + ', type: 2}\n')
    emit(catalog, text.encode()); metadata(catalog, 'NativeFormatImporter')
    if not Path(str(ASSETS) + '.meta').exists():
        emit(Path(str(ASSETS) + '.meta'), ('fileFormatVersion: 2\nguid: '
            + hashlib.md5(b'zjcs:current-world-camera:folder').hexdigest()
            + '\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode())
    for path in (native, Path(str(native) + '.meta'), *asset_paths.values()):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    inputs['scripts/prepare_current_partner_native.py'] = sha((ROOT / 'scripts/prepare_current_partner_native.py').read_bytes())
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    proof = dict(manifest=source.version, inputs=inputs, outputs=outputs, replaces=replaces,
                 prefab=record, source_assets=source_assets, source_scripts=panel['scripts'],
                 root_file_id=panel['root'], unresolved=panel['unresolved'], external=panel['external'],
                 scope='Complete original shared WorldCamera hierarchy, current controller changes, settings and bloom. Runtime scene/player/input bindings and complete island playthrough remain required.')
    (work / RECEIPT.name).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Staged complete current WorldCamera with', len(outputs), 'outputs.', flush=True)


def install(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    proof = json.loads((work / RECEIPT.name).read_bytes())
    if proof['manifest'] != OfficialSource().version: raise ValueError('Selected camera source changed')
    for name, digest in proof['inputs'].items():
        if sha((ROOT / name).read_bytes()) != digest: raise ValueError('Camera input changed: ' + name)
    for name, digest in proof['outputs'].items():
        staged = work / 'world-camera-current' / name
        if sha(staged.read_bytes()) != digest: raise ValueError('Staged camera changed: ' + name)
        target = ROOT / name
        before = sha(target.read_bytes()) if target.exists() else None
        if before != proof['replaces'][name]: raise ValueError('Preserve concurrent camera changes: ' + name)
    for name in proof['outputs']:
        target = ROOT / name; target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(work / 'world-camera-current' / name, target)
    RECEIPT.write_bytes((work / RECEIPT.name).read_bytes())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    install(args.workspace) if args.install else prepare(args.workspace)
