"""Migrate the complete selected window manager onto the existing original queue and containers."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_window_queue import block
from prepare_current_window_container import DEST, replace_block, wrap

CONSTRUCTOR = '''public WindowManager()
    {
        if (Instance != null) throw new Exception("WindowManager is a singleton, cannot create multiple instances.");
        Instance = this;
        mSubscriptions.Add(OnWindowOpened.Subscribe(PopupWindow_OnOpenedEvent));
        mSubscriptions.Add(OnWindowClosing.Subscribe(PopupWindow_OnHidingEvent));
        mSubscriptions.Add(OnWindowClosed.Subscribe(PopupWindow_OnHideEvent));
        mSubscriptions.Add(OnWindowFullScreenDisplayChanged.Subscribe(PopupWindow_OnFullScreenDisplayChangedEvent));
        ExecuteWindow().Forget();
    }'''

EXECUTE = '''private async UniTaskVoid ExecuteWindow()
    {
        while (!mDisposed)
        {
            PopupWindowOperation op = mWaitForPopupData.Pop();
            WindowContainer container = op == null ? null : GetContainer(op.LifeType);
            if (op == null || container == null)
            {
                op?.Done(PopupWindowOperationResult.Cacnel);
                await UniTask.NextFrame();
                continue;
            }
            mCurPopupWindowBehaviour = new PopupWindowBehaviour(op, container);
            OnOpeningWindowStateChanged.SafeInvoke(true);
            PopupWindowOperationResult result;
            try
            {
                await container.OpenWindow(mCurPopupWindowBehaviour.PopupWindowOperation,
                    mCurPopupWindowBehaviour.CancellationTokenSource.Token);
                result = PopupWindowOperationResult.Success;
                mWaitForPopupData.TrySetCurrentQueueOp(op);
            }
            catch (Exception ex)
            {
                if (ex is OperationCanceledException) result = PopupWindowOperationResult.Cacnel;
                else
                {
                    Debug.LogError("OpenWindow Exception, path:" + mCurPopupWindowBehaviour.PopupWindowOperation.WindowPath + "\\n" + ex);
                    result = PopupWindowOperationResult.Fail;
                }
            }
            mCurPopupWindowBehaviour.Done(result);
            mCurPopupWindowBehaviour = null;
            OnOpeningWindowStateChanged.SafeInvoke(false);
        }
    }'''

DISPOSE = '''public void Dispose()
    {
        // The official manager lives until application shutdown. An owned
        // offline scope also ends its execution loop when it is disposed.
        mDisposed = true;
        if (OpeningWindow) mCurPopupWindowBehaviour.Stop();
        foreach (IDisposable subscription in mSubscriptions) subscription.Dispose();
        mSubscriptions.Clear();
        Instance = null;
    }'''


def build(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    source = OfficialSource()
    raw = source.prepared_path / 'official-code/framework-firstpass-source'
    inputs = [raw / name for name in ('WindowManager.cs', 'IWindowManager.cs', 'IWindowOperator.cs')]
    verified = source.verify_code_files(inputs)
    text = inputs[0].read_text('utf8')
    start, _, end = block(text, 'private class WaitForPopupData')
    text = text[:start] + text[end:]
    start, _, end = block(text, 'private struct _003CExecuteWindow_003Ed__53')
    start = text.rfind('\t[StructLayout', 0, start)
    text = text[:start] + text[end:]
    text = text.replace('WaitForPopupData mWaitForPopupData = new WaitForPopupData()',
        'WindowPopupQueue mWaitForPopupData = new WindowPopupQueue()')
    text = re.sub(r'\t\[AsyncStateMachine\([^\n]+\)\]\n', '', text)
    text = replace_block(text, 'private UniTaskVoid ExecuteWindow()', EXECUTE)
    text = replace_block(text, 'public WindowManager(ILogger<WindowManager> logger)', CONSTRUCTOR)
    text = replace_block(text, 'public void Dispose()', DISPOSE)
    for marker, condition, diagnostic in (
        ('private void TryStopPopupWindowOperationOfContainer(WindowContainer windowContainer)',
         'OpeningWindow && mCurPopupWindowBehaviour.IsPopupByTargetContainer(windowContainer)',
         '"CancelPopupWindowOperationOfContainer, containerType: " + windowContainer.ContainerType'),
        ('private void TryStopPopupWindowOperationOfWindow(string windowName)',
         'OpeningWindow && mCurPopupWindowBehaviour.IsPopupTargetWindow(windowName)',
         '"TryStopPopupWindowOperationOfWindow, windowName: " + windowName'),
        ('private void TryStopPopupWindowOperation()', 'OpeningWindow', '"TryStopPopupWindowOperationOfWindow"')):
        text = replace_block(text, marker, marker + '\n    {\n        if (' + condition + ')\n        {\n'
            '            mCurPopupWindowBehaviour.Stop();\n            Debug.Log(' + diagnostic + ');\n        }\n    }')
    text = replace_block(text, 'if ((Object)(object)component == (Object)null)',
        'if ((Object)(object)component == (Object)null)\n        {\n'
        '            Debug.LogError("WindowManager.Close -> " + go.name + " has not PopupWindow!!!");\n        }')
    text = text.replace('private readonly ILogger mLogger;', '')
    text = text.replace('private DisposableBag mDisposableBag;',
        'private readonly List<IDisposable> mSubscriptions = new List<IDisposable>();\n\tprivate bool mDisposed;')
    text = text.replace('public class WindowManager : IWindowManager, IDisposable',
        'public class WindowManager : IWindowManager, IWindowContainerManager, IMap13PopupWindowHost, IDisposable')
    for name in ('AddContainer', 'RemoveContainer'):
        text = text.replace('internal bool ' + name, 'public bool ' + name)
    for name in ('AddWindow', 'RemoveWindow'):
        text = text.replace('internal void ' + name, 'public void ' + name)
    # The original shared popup already has its verified historical enum. Keep
    # explicit numeric conversion at that boundary, rather than duplicate rules.
    for expression in ('window.WindowLifeType', 'WindowList[i].WindowLifeType', 'contextWindow.WindowLifeType'):
        text = text.replace(expression, '(WindowLifeType)(int)' + expression)
    offset = text.rfind('}')
    text = text[:offset] + '''
    void IWindowContainerManager.AddContainer(WindowContainer container) { AddContainer(container); }
    void IWindowContainerManager.RemoveContainer(WindowContainer container) { RemoveContainer(container); }
''' + text[offset:]
    text = re.sub(r'(?m)^[ \t]+$', '', text)
    checked = re.sub(r'^using [^;]+;\s*', '', text, flags=re.M)
    if any(word in checked for word in ('ILogger', 'ZLogger', 'DisposableBag', '_003C')):
        raise ValueError('Review an untranslated manager dependency')
    def port(content):
        return wrap('using Zjcs.Official.StoryPlayables;\n' + content).replace(
            b'using WindowLifeType = Zjcs.Official.World.Map13MiniMapWindows.WindowLifeType;',
            b'using WindowLifeType = Zjcs.Official.WindowOperations.WindowLifeType;')
    outputs = {DEST / 'WindowManager.cs': port(text)}
    outputs.update({DEST / path.name: port(path.read_text('utf8')) for path in inputs[1:]})
    paths = []
    for path, data in outputs.items():
        path.write_bytes(data)
        meta = Path(str(path) + '.meta')
        if not meta.is_file():
            meta.write_bytes(('fileFormatVersion: 2\nguid: ' + hashlib.md5(
                ('zjcs/current-window-containers/' + path.name).encode()).hexdigest() + '\n').encode())
        paths.extend((path, meta))
    def record(path):
        return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    receipt = ROOT / 'assets/reference/official-map/current-window-manager-source-manifest.json'
    receipt.write_bytes((json.dumps(dict(manifest=source.version, verified_code_inputs=verified,
        inputs=[record(path) for path in inputs], tools=[record(Path(__file__).resolve()),
        record(ROOT / 'scripts/prepare_current_window_container.py')], outputs=[record(path) for path in paths],
        bindings=[record(ROOT / relative) for relative in (
            'unity/Assets/Game/Runtime/Official/WindowOperations/WindowPopupQueue.cs',
            'unity/Assets/Game/Runtime/Offline/StoryUI/NativeStoryWindowState.cs',
            'unity/Assets/Game/Runtime/Offline/StoryUI/NativeStoryWindowState.cs.meta',
            'unity/Assets/Game/Runtime/Offline/StoryUI/Zjcs.Offline.StoryUI.asmdef',
            'unity/Assets/Game/Runtime/Presentation/World/NativeStoryMaskHost.cs')],
        operation='Complete current manager and interfaces, reusing the verified original dual queue and complete native containers. Reconstruct ExecuteWindow; retain container selection, global/local ordering, context lifetime/node inheritance, pause/resume boundaries, removal/close notification distinction, queue locks, cancellation and completion order. Explicit enum conversions bind the shared popup. Only logging/subscription plumbing and additional owned-scope loop shutdown differ. Actual island scene/UI binding remains separate.'), ensure_ascii=False, indent=2) + '\n').encode())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path)
    build(parser.parse_args().workspace)
