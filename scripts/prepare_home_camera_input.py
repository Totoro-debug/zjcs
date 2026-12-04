"""Stage selected original home camera pointer and zoom operations."""
import hashlib
import json
import re
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
import prepare_unity_map13_camera_controllers as camera
from prepare_partner_card_native import sha
from validation_workspace import validation_directory

SOURCE = OfficialSource()
CODE = SOURCE.prepared_path / 'official-code'
NAMESPACE = 'Zjcs.Official.HomeCamera'
NAMES = ('IInputOperation', 'InputOperationBase', 'IgnoreUIInputOperationBase',
         'GlobalPointerDownOperation', 'GlobalPointerHoldOperation', 'GlobalDragBeginOperation',
         'GlobalDragOperation', 'GlobalDragEndOperation', 'IgnoreUIDragBeginOperation',
         'GlobalZoomOperation', 'GlobalZoomBeginOperation', 'IgnoreUIZoomBeginOperation',
         'OnGlobalPointerDownResult', 'OnGlobalPointerHoldResult', 'OnGlobalDragBeginResult',
         'OnGlobalZoomBeginResult', 'InputOperationCallbackInfo', 'InputOperationLayer',
         'GlobalZoomEndOperation', 'OnGlobalZoomEndResult', 'GameObjectInputOperationBase',
         'GameObjectDragBeginOperation', 'GameObjectDragEndOperation',
         'GameObjectZoomBeginOperation', 'GameObjectZoomOperation', 'GameObjectZoomEndOperation',
         'GlobalClickOperation', 'OnGlobalClickResult', 'IgnoreUIClickOperation', 'OnIgnoreUIClickResult')

SHARED_RESULTS = ('OnGlobalZoomResult', 'OnGlobalDragResult', 'OnGlobalDragEndResult',
                  'OnIgnoreUIDragBeginResult', 'OnIgnoreUIZoomBeginResult', 'IInputOperationResult',
                  'GameObjectInputResult', 'OnGameObjectDragBeginResult', 'OnGameObjectDragEndResult',
                  'OnGameObjectZoomBeginResult', 'OnGameObjectZoomResult', 'OnGameObjectZoomEndResult')


def main():
    work = validation_directory()
    folder = work / 'home-camera-input'
    folder.mkdir(parents=True, exist_ok=True)
    camera.NAMESPACE = NAMESPACE
    names = (*NAMES, 'InputOperationModule', 'IInputOperationModule', *SHARED_RESULTS)
    inputs = SOURCE.verify_code_files([CODE / 'client-source' / (name + '.cs') for name in names])
    for path in (Path(__file__), ROOT / 'scripts/prepare_unity_map13_camera_controllers.py',
                 ROOT / 'scripts/official_source.py', ROOT / 'official-source.json'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    # Result types are already shared with the native camera controllers. Check
    # their exact current-source declarations instead of creating a second type.
    for name in SHARED_RESULTS:
        path = ROOT / 'unity/Assets/Game/Runtime/Official/HomeCamera' / (name + '.cs')
        original = camera.port((CODE / 'client-source' / (name + '.cs')).read_text('utf8'), name)
        def declaration(text):
            return re.sub(r'\s+', '', re.sub(r'(?m)^using [^\n]+\n', '', text))
        if declaration(path.read_text('utf8')) != declaration(original):
            raise ValueError('Shared camera result differs from the selected source: ' + name)
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs = {}

    def write(name, content, importer='MonoImporter'):
        path = folder / name
        raw = content.encode('utf8')
        path.write_bytes(raw)
        key = hashlib.md5(('zjcs:home-camera-input:' + SOURCE.version + ':' + name).encode()).hexdigest()
        meta = ('fileFormatVersion: 2\nguid: ' + key + '\n' + importer + ':\n  externalObjects: {}\n').encode()
        Path(str(path) + '.meta').write_bytes(meta)
        outputs[name] = sha(raw)
        outputs[name + '.meta'] = sha(meta)

    for name in NAMES:
        path = CODE / 'client-source' / (name + '.cs')
        raw = path.read_text('utf8')
        relative = path.relative_to(ROOT).as_posix()
        inputs[relative] = sha(path.read_bytes())
        if name == 'InputOperationBase':
            start = raw.index('\t\t\tGLoggerErrorInterpolatedStringHandler message')
            end = raw.index('\n', raw.index('\t\t\tLog.Error(', start))
            raw = raw[:start] + '\t\t\tUnityEngine.Debug.LogException(exception);' + raw[end:]
        if name == 'IgnoreUIInputOperationBase':
            raw = raw.replace('private IEventSystemManager EventSystemManager', 'public IEventSystemManager EventSystemManager')
        raw = raw.replace('Input.GetMouseButtonDown(', 'CameraPointerInput.GetMouseButtonDown(')
        raw = raw.replace('Input.GetMouseButtonUp(', 'CameraPointerInput.GetMouseButtonUp(')
        raw = raw.replace('Input.GetMouseButton(', 'CameraPointerInput.GetMouseButton(')
        raw = raw.replace('Input.mousePosition', 'CameraPointerInput.MousePosition')
        raw = raw.replace('Input.touchCount', 'CameraPointerInput.TouchCount')
        raw = raw.replace('Input.GetTouch(', 'CameraPointerInput.GetTouch(')
        if name == 'GameObjectInputOperationBase':
            raw = raw.replace('ref val, 1000f', 'out val, 1000f')
        write(name + '.cs', camera.port(raw, name).replace('CameraVectorCast.Convert(', 'CameraInputVectorCast.Convert('))
    write('CameraPointerInput.cs', '''using System;
using UnityEngine;
using UnityEngine.EventSystems;
namespace Zjcs.Official.HomeCamera
{
    // The local host supplies process-local input in tests; default delegates
    // read Unity's own input state in the Windows player.
    public static class CameraPointerInput
    {
        public static Func<int, bool> MouseButtonDown = Input.GetMouseButtonDown;
        public static Func<int, bool> MouseButtonUp = Input.GetMouseButtonUp;
        public static Func<int, bool> MouseButton = Input.GetMouseButton;
        public static Func<Vector3> Position = () => Input.mousePosition;
        public static Func<int> Touches = () => Input.touchCount;
        public static Func<int, Touch> Touch = Input.GetTouch;
        public static bool GetMouseButtonDown(int button) => MouseButtonDown(button);
        public static bool GetMouseButtonUp(int button) => MouseButtonUp(button);
        public static bool GetMouseButton(int button) => MouseButton(button);
        public static Vector3 MousePosition => Position();
        public static int TouchCount => Touches();
        public static Touch GetTouch(int index) => Touch(index);
    }
    public interface IEventSystemManager
    {
        bool EventSystemValid { get; }
        bool TryGetFirstRaycastResult(Vector2 screenPos, out RaycastResult result);
    }
    internal static class CameraInputVectorCast
    {
        public static Vector3 Convert(Vector2 value) => value;
        public static Vector2 Convert(Vector3 value) => value;
    }
}
''')
    path = CODE / 'client-source/InputOperationModule.cs'
    raw = camera.clean(path.read_text('utf8'))
    relative = path.relative_to(ROOT).as_posix()
    inputs[relative] = sha(path.read_bytes())
    raw = raw.replace(': BackgroundServiceBase, IInputOperationModule, IUpdatable', ': IInputOperationModule')
    raw = raw.replace('\tprivate IServiceProvider mServiceProvider;\n', '')
    constructor = '''\tpublic InputOperationModule(IEnumerable<IInputOperation> inputOperations)
\t{
\t\tif (inputOperations == null) throw new ArgumentNullException(nameof(inputOperations));
\t\tmInputOperations = new List<IInputOperation>();
\t\tmCallbackExecutionBuffer = new Dictionary<Type, List<long>>();
\t\tmCallbacksMatcher = new Dictionary<long, InputOperationCallbackInfo>();
\t\tmSignaturesMatcher = new Dictionary<Delegate, long>();
\t\tmBlockSignatures = new Dictionary<int, HashSet<long>>();
\t\tforeach (InputOperationLayer value in Enum.GetValues(typeof(InputOperationLayer)))
\t\t\tmBlockSignatures.Add(value.GetHashCode(), new HashSet<long>());
\t\tforeach (IInputOperation operation in inputOperations)
\t\t{
\t\t\tmInputOperations.Add(operation);
\t\t\tmCallbackExecutionBuffer.Add(operation.ResultType, new List<long>());
\t\t\tmBlockSignatures.Add(operation.ResultType.GetHashCode(), new HashSet<long>());
\t\t}
\t}'''
    start, end = camera.span(raw, '\tpublic InputOperationModule(IServiceProvider serviceProvider)')
    raw = raw[:start] + constructor + raw[end:]
    start, end = camera.span(raw, '\tprivate void LoadOperations()')
    raw = raw[:start] + raw[end:]
    raw = raw.replace('void IUpdatable.Update()', 'public void Update()')
    raw = raw.replace('void IInputOperationModule.HookOnInput<T>(Action<T> callback)',
                      'public void HookOnInput<T>(Action<T> callback) where T : IInputOperationResult')
    raw = raw.replace('void IInputOperationModule.UnhookOnInput<T>(Action<T> callback)',
                      'public void UnhookOnInput<T>(Action<T> callback) where T : IInputOperationResult')
    raw = raw.replace('long IInputOperationModule.Block<T>()', 'public long Block<T>() where T : IInputOperationResult')
    raw = raw.replace('long IInputOperationModule.Block(InputOperationLayer layer)', 'public long Block(InputOperationLayer layer)')
    raw = raw.replace('void IInputOperationModule.Unblock(long signature)', 'public void Unblock(long signature)')
    raw = raw.replace('mSignaturesMatcher.Remove((Delegate)callback, ref key)', 'mSignaturesMatcher.TryGetValue((Delegate)callback, out key)')
    raw = raw.replace('\t\t\tmCallbacksMatcher.Remove(key);', '\t\t\tmSignaturesMatcher.Remove((Delegate)callback);\n\t\t\tmCallbacksMatcher.Remove(key);')
    pattern = re.compile(r'(?m)^(\s*)(?:GLogger\w+InterpolatedStringHandler\s+)?message\d* = new GLogger\w+InterpolatedStringHandler\(')
    while match := pattern.search(raw):
        marker = raw.index('if (enabled)', match.end())
        _, end = camera.span(raw[marker:], 'if (enabled)'); end += marker
        log_start = raw.index('Log.', end); log_end = raw.index('\n', log_start)
        line = raw[log_start:log_end]
        severity = 'LogError' if line.startswith('Log.Error(') else 'Log'
        raw = raw[:match.start()] + '\n' + match.group(1) + 'UnityEngine.Debug.' + severity + '("InputOperationModule");' + raw[log_end:]
    if any(item in raw for item in ('GLogger', 'ReflectionClassManager', 'IUpdatable', 'mServiceProvider')):
        raise ValueError('Unresolved original input-module adaptation.')
    first = re.search(r'(?m)^(?:\[|public |internal )', raw).start()
    write('InputOperationModule.cs', raw[:first] + 'namespace ' + NAMESPACE + '\n{\n' + raw[first:].rstrip() + '\n}\n')
    write('Zjcs.Official.HomeCameraInput.asmdef', json.dumps(dict(name='Zjcs.Official.HomeCameraInput',
        references=['Zjcs.Official.HomeCamera', 'UnityEngine.UI'], autoReferenced=True), indent=2) + '\n',
        'AssemblyDefinitionImporter')
    proof = dict(manifest=SOURCE.version, inputs=inputs, outputs=outputs,
        scope='Current original pointer/click/drag/zoom operations and dispatcher with shared native camera results; complete home host binding remains pending.')
    (work / 'home-camera-input-source-manifest.json').write_text(
        json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Staged original camera input operations:', len(outputs) // 2, flush=True)


if __name__ == '__main__':
    main()
