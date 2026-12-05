"""Migrate the selected complete native window container with explicit service ports."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_window_queue import block

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/WindowContainers'
RECEIPT = ROOT / 'assets/reference/official-map/current-window-container-source-manifest.json'
NAMESPACE = 'Zjcs.Official.WindowContainers'


def replace_block(text, marker, replacement):
    start, _, end = block(text, marker)
    return text[:start] + replacement + text[end:]


def wrap(text):
    text = text.replace('), \n', '),\n')
    text = re.sub(r'^using (?:Framework(?:\.[\w.]+)?|GFrameCore[^;]*|Microsoft[^;]*|R3|ZLogger);\s*', '', text, flags=re.M)
    text = text.replace('namespace Framework.UI;', '')
    text = text.replace('using System.Diagnostics;', '')
    return ('// Migrated selected source; see current-window-container-source-manifest.json.\n'
            'using Object = UnityEngine.Object;\nusing Zjcs.Official.World.Map13MiniMapWindows;\n'
            'using Zjcs.Official.WindowOperations;\n'
            'using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;\n'
            'namespace ' + NAMESPACE + '\n{\nusing Object = UnityEngine.Object;\n' + text + '\n}\n').encode()


PORTS = '''using System;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.StoryPlayables;

public interface IWindowContainerManager
{
    void AddContainer(WindowContainer container);
    void RemoveContainer(WindowContainer container);
    void AddWindow(PopupWindow window, string node);
    void RemoveWindow(PopupWindow window);
}
public interface IWindowContainerApplication
{
    GAction OnLowMemory { get; }
}
'''

OPEN = '''public async UniTask OpenWindow(PopupWindowOperation op, CancellationToken token)
    {
        PopupWindow window = await PopupWindowsFactory.Get(op.WindowPath, op.WindowName,
            (WindowLifeType)(int)op.LifeType, this, token);
        op.GameObject = window.gameObject;
        mOpeningWindow = window;
        bool shouldClose = TryGetDuplicateWindow(window, out PopupWindow duplicate, out bool isTop);
        bool reopenWindowInTop = shouldClose & isTop;
        WindowMaskBase mask = GetMask(MaskList, window);
        try
        {
            if (mask != null) await mask.Prepare(window, reopenWindowInTop, token);
            if (shouldClose) await InternalClose(duplicate, duplicate.IsPause);
            window.OnShowing += new Action<PopupWindow>(OnWindowShowing);
            InternalOpen(op);
        }
        finally { mOpeningWindow = null; }
    }'''

CLOSE = '''private async UniTask InternalClose(PopupWindow window, bool instant = false)
    {
        mWindowList.Remove(window);
        WindowManager.RemoveWindow(window);
        PopupWindow parent = window.WindowDependence.Parent;
        if (parent != null) parent.WindowDependence.RemoveChild(window);
        window.WindowDependence.SetParent(null);
        for (int index = window.WindowDependence.Children.Count - 1; index >= 0; index--)
            InternalClose(window.WindowDependence.Children[index], instant).Forget();
        await window.Hide(instant);
        PopupWindowsFactory.Return(window);
    }'''


def build(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    source = OfficialSource()
    raw = source.prepared_path / 'official-code/framework-firstpass-source'
    names = ['Framework.UI/WindowContainer.cs', 'Framework.UI/IWindowContainer.cs',
             'Framework.UI/IPopupWindowsFactory.cs', 'PopupWindowControlStrategy.cs',
             'PopupWindowControlStrategyDialog.cs', 'PopupWindowControlStrategyPanel.cs',
             'PopupWindowControlStrategyFactory.cs']
    inputs = [raw / name for name in names]
    verified = source.verify_code_files(inputs)
    text = inputs[0].read_text('utf8')
    # Compiler-generated state machines are reconstructed from the verified
    # MoveNext bodies. Every non-async operation below remains source text.
    for name in ('_003CInternalClose_003Ed__35', '_003COpenWindow_003Ed__32'):
        start, _, end = block(text, '\tprivate struct ' + name)
        prefix = text.rfind('\t[StructLayout', 0, start)
        text = text[:prefix] + text[end:]
    text = re.sub(r'\t\[AsyncStateMachine\([^\n]+\)\]\n', '', text)
    text = replace_block(text, 'internal UniTask OpenWindow(', OPEN)
    text = replace_block(text, 'private UniTask InternalClose(', CLOSE)
    text = replace_block(text, 'catch (Exception ex)', '''catch (Exception ex)
        {
            Debug.LogError("Init Window Exception, windowPath:" + operation.WindowPath + "\\n" + ex);
        }''')
    text = text.replace('WindowManager.Instance', 'WindowManager')
    text = text.replace('private DisposableBag mDisposableBag;', 'private IDisposable mLowMemorySubscription;')
    text = re.sub(r'\t\[Inject\]\n\tprotected IApplicationService ApplicationService \{ get; set; \}',
        'public IWindowContainerApplication ApplicationService { get; set; }', text)
    text = text.replace('[Inject]\n\tprotected IPopupWindowsFactory', 'public IPopupWindowsFactory')
    text = re.sub(r'\t\[Inject\]\n\tprotected ILogger<WindowContainer> Logger \{ get; set; \}',
        'public IWindowContainerManager WindowManager { get; set; }', text)
    text = text.replace('mDisposableBag = default;', 'mLowMemorySubscription = null;')
    text = text.replace('Disposable.AddTo<IDisposable>(ApplicationService.OnLowMemory.Subscribe(OnLowMemory), ref mDisposableBag);',
        'mLowMemorySubscription = ApplicationService.OnLowMemory.Subscribe(OnLowMemory);')
    text = text.replace('mDisposableBag.Dispose();', 'mLowMemorySubscription?.Dispose();')
    # The operation module still exposes a legacy window getter. The native
    # container always resolves its actual original component on the same GO.
    text = text.replace('PopupWindow popupWindow = operation.PopupWindow;',
        'PopupWindow popupWindow = operation.GameObject.GetComponent<PopupWindow>();')
    text = text.replace('internal void Close(', 'public void Close(')
    text = text.replace('internal void UpdateMaskByWindow(', 'public void UpdateMaskByWindow(')
    text = text.replace('Object.op_Implicit((Object)(object)GetWindow(window.WindowName))',
        'GetWindow(window.WindowName) != null')
    checked = re.sub(r'^using [^;]+;\s*', '', text, flags=re.M)
    if any(word in checked for word in ('[Inject]', 'ILogger', 'ZLogger', 'DisposableBag', 'op_Implicit', '_003C')):
        raise ValueError('Review an untranslated native container dependency')
    outputs = {DEST / 'WindowContainer.cs': wrap(text), DEST / 'WindowContainerServices.cs': wrap(PORTS)}
    for path in inputs[1:]:
        outputs[DEST / path.name] = wrap(path.read_text('utf8'))
    outputs[DEST / 'Zjcs.Official.WindowContainers.asmdef'] = (json.dumps(dict(
        name=NAMESPACE, references=['Zjcs.Official.World.Map13MiniMapWindows',
        'Zjcs.Official.WindowOperations', 'Zjcs.Official.StoryPlayables', 'UniTask'], autoReferenced=True), indent=2) + '\n').encode()
    DEST.mkdir(exist_ok=True)
    paths = []
    for path, data in outputs.items():
        path.write_bytes(data)
        meta = Path(str(path) + '.meta')
        if not meta.exists():
            meta.write_bytes(('fileFormatVersion: 2\nguid: ' + hashlib.md5(
                ('zjcs/current-window-containers/' + path.name).encode()).hexdigest() + '\n').encode())
        paths.extend((path, meta))
    folder_meta = Path(str(DEST) + '.meta')
    if not folder_meta.exists():
        folder_meta.write_bytes(('fileFormatVersion: 2\nguid: ' + hashlib.md5(
            b'zjcs/current-window-containers').hexdigest() + '\nfolderAsset: yes\n').encode())
    paths.append(folder_meta)
    def record(path):
        return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    RECEIPT.write_bytes((json.dumps(dict(manifest=source.version, verified_code_inputs=verified,
        inputs=[record(path) for path in inputs], tools=[record(Path(__file__).resolve())],
        outputs=[record(path) for path in paths],
        operation='Complete original container and control strategies. Reconstruct both async state machines; retain mask prepare before duplicate close, removal before hide, parallel dependent closes, 10-step sorting, duplicate lookup quirks, disable/scene/low-memory behavior. Replace only DI/singleton/application subscription and diagnostic formatting with explicit service ports. Resolve the native PopupWindow from the operation GameObject. Resource factory and actual island manager binding remain separate.'), ensure_ascii=False, indent=2) + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    build(parser.parse_args().workspace)
