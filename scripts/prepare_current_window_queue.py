"""Migrate complete current popup operations, priority settings and the original wait queue."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_unity_schema import ScriptSchemas

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/WindowOperations'
ASSET = ROOT / 'unity/Assets/Official/World/Shared/WindowQueueCurrent/Resources/Window/WindowQueuePrioritySettings.asset'
RECEIPT = ROOT / 'assets/reference/official-map/current-window-queue-source-manifest.json'
NAMESPACE = 'Zjcs.Official.WindowOperations'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path.read_bytes()))


def guid(path):
    return hashlib.md5(('zjcs/current-window-queue/' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()


def block(text, marker):
    start = text.index(marker)
    opening = text.index('{', start)
    depth = 1
    for index in range(opening + 1, len(text)):
        depth += (text[index] == '{') - (text[index] == '}')
        if not depth:
            return start, opening, index + 1
    raise ValueError('Unclosed original source declaration: ' + marker)


def replace(text, before, after):
    if text.count(before) != 1:
        raise ValueError('Original window source changed: ' + before)
    return text.replace(before, after)


def wrap(text, imports=''):
    text = re.sub(r'^namespace [\w.]+;\s*', '', text, flags=re.M)
    text = re.sub(r'^using Framework(?:\.[\w.]+)?;\s*', '', text, flags=re.M)
    return ('// Migrated selected source; see current-window-queue-source-manifest.json.\n'
            + imports + '\nnamespace ' + NAMESPACE + '\n{\nusing Object = UnityEngine.Object;\n' + text + '\n}\n').encode('utf8')


def build(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    names = {
        'PriorityQueue.cs': 'framework-firstpass-source/Framework.Collections/PriorityQueue.cs',
        'WindowLifeType.cs': 'framework-firstpass-source/WindowLifeType.cs',
        'WindowContainerType.cs': 'framework-firstpass-source/Framework.UI/WindowContainerType.cs',
        'PopupWindowOperationResult.cs': 'framework-firstpass-source/PopupWindowOperationResult.cs',
        'WindowPrioritySetting.cs': 'framework-firstpass-source/Framework.UI/WindowPrioritySetting.cs',
        'IWindowQueuePriorityProvider.cs': 'framework-firstpass-source/Framework.UI/IWindowQueuePriorityProvider.cs',
        'WindowQueuePrioritySettings.cs': 'client-source/WindowQueuePrioritySettings.cs',
        'WindowQueuePriorityProvider.cs': 'client-source/WindowQueuePriorityProvider.cs',
        'PopupWindowOperation.cs': 'framework-firstpass-source/PopupWindowOperation.cs',
    }
    extra = ['framework-firstpass-source/WindowManager.cs', 'framework-firstpass-source/WindowManagerHelper.cs']
    verified = source.verify_code_files([code / path for path in (*names.values(), *extra)])
    outputs = {}
    for name, relative in names.items():
        text = (code / relative).read_text('utf8')
        imports = ''
        if name == 'WindowQueuePrioritySettings.cs':
            text = replace(text, '[ScriptableObjectConfig]\n', '')
        elif name == 'WindowQueuePriorityProvider.cs':
            text = replace(text, '[Inject]\n', '')
            text = replace(text, 'private IScriptableObjectConfig<WindowQueuePrioritySettings> WindowQueuePrioritySettings { get; set; }',
                           'public WindowQueuePrioritySettings Settings { private get; set; }')
            text = replace(text, 'WindowQueuePrioritySettings.Value.', 'Settings.')
        elif name == 'PopupWindowOperation.cs':
            imports = ('using Object = UnityEngine.Object;\nusing Zjcs.Official.StoryPlayables;\n'
                       'using PopupWindow = Zjcs.Official.World.Map13MiniMapWindows.PopupWindow;\n')
            text = replace(text, 'public class PopupWindowOperation : CustomYieldInstruction\n{',
                           'public class PopupWindowOperation : CustomYieldInstruction\n{\n\tprivate readonly IWindowQueuePriorityProvider priorityProvider;')
            text = replace(text, 'string node, bool autoAdjustByWindowContext)',
                           'string node, bool autoAdjustByWindowContext, IWindowQueuePriorityProvider priorityProvider)')
            _, opening, _ = block(text, 'public PopupWindowOperation(string windowPath')
            text = text[:opening + 1] + '\n\t\tthis.priorityProvider = priorityProvider;' + text[opening + 1:]
            text = replace(text, 'WindowManagerHelper.GetUIWindowName(windowPath)', 'System.IO.Path.GetFileName(windowPath)')
            text = replace(text, 'WindowManager.Instance.WindowQueuePriorityProvider?', 'priorityProvider?')
            start, _, end = block(text, 'if (IsDone)')
            text = text[:start] + 'if (IsDone)\n\t\t{\n\t\t\tDebug.LogWarning("Original window operation completed more than once: " + WindowName);\n\t\t}' + text[end:]
        outputs[DEST / name] = wrap(text, imports)
    manager = (code / extra[0]).read_text('utf8')
    start, _, end = block(manager, 'private class WaitForPopupData')
    queue = manager[start:end].replace('private class WaitForPopupData', 'public class WindowPopupQueue', 1)
    outputs[DEST / 'WindowPopupQueue.cs'] = wrap(queue, 'using System.Collections.Generic;\nusing UnityEngine;\nusing Object = UnityEngine.Object;\n')
    outputs[DEST / 'Zjcs.Official.WindowOperations.asmdef'] = (json.dumps(dict(
        name='Zjcs.Official.WindowOperations', rootNamespace=NAMESPACE, autoReferenced=True,
        references=['Zjcs.Official.StoryPlayables', 'Zjcs.Official.World.Map13MiniMapWindows']), indent=2) + '\n').encode()
    with Apk.current() as apk:
        obj = apk.asset('scriptableconfig_modules_window', 'Assets/ScriptableConfig/Modules/Window/WindowQueuePrioritySettings.asset')
        fields = ScriptSchemas(code_root=code).read(obj)
        original = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), fields=fields)
    settings = fields['mWindowQueuePrioritySettings']
    if not isinstance(settings, list) or any(not isinstance(value, str) for value in settings):
        raise ValueError('Review the selected original window priority fields')
    outputs[ASSET] = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
        '  m_ObjectHideFlags: 0\n  m_CorrespondingSourceObject: {fileID: 0}\n  m_PrefabInstance: {fileID: 0}\n'
        '  m_PrefabAsset: {fileID: 0}\n  m_GameObject: {fileID: 0}\n  m_Enabled: 1\n  m_EditorHideFlags: 0\n'
        '  m_Script: {fileID: 11500000, guid: ' + guid(DEST / 'WindowQueuePrioritySettings.cs') + ', type: 3}\n'
        '  m_Name: ' + fields['m_Name'] + '\n  m_EditorClassIdentifier:\n  mWindowQueuePrioritySettings:\n'
        + ''.join('  - ' + json.dumps(value, ensure_ascii=False) + '\n' for value in settings)).encode('utf8')
    # Source and data are distinct runtime assets. Existing stable metadata is
    # preserved; all new folders remain inside their explicit module roots.
    for path in list(outputs):
        metadata = Path(str(path) + '.meta')
        if metadata.is_file():
            if not re.search(rb'^guid: ' + guid(path).encode() + rb'$', metadata.read_bytes(), re.M):
                raise ValueError('Preserve unexpected existing window metadata: ' + str(metadata))
        else:
            outputs[metadata] = ('fileFormatVersion: 2\nguid: ' + guid(path) + '\n').encode()
    folders = {DEST}
    for path in ASSET.parents:
        if path == ROOT / 'unity/Assets/Official/World/Shared':
            break
        folders.add(path)
    for folder in folders:
        metadata = Path(str(folder) + '.meta')
        if not metadata.is_file():
            outputs[metadata] = ('fileFormatVersion: 2\nguid: ' + guid(folder) + '\nfolderAsset: yes\n').encode()
    for path, raw in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    all_paths = {path for path in outputs if not path.name.endswith('.meta')}
    all_paths.update(Path(str(path) + '.meta') for path in all_paths.copy())
    all_paths.update(Path(str(folder) + '.meta') for folder in folders)
    RECEIPT.write_bytes((json.dumps(dict(manifest=source.version, verified_code_inputs=verified,
        inputs=[record(code / path) for path in (*names.values(), *extra)], priority_settings=original,
        bindings=[record(ROOT / relative) for relative in (
            'unity/Assets/Game/Runtime/Official/WindowContainers/WindowManager.cs',
            'unity/Assets/Game/Runtime/Official/WindowContainers/WindowManager.cs.meta',
            'unity/Assets/Game/Runtime/Offline/StoryUI/Zjcs.Offline.StoryUI.asmdef')],
        tools=[record(Path(__file__).resolve())], outputs=[record(path) for path in sorted(all_paths)],
        operation='Migrate complete original PriorityQueue, popup operation, priority settings/provider, enums and WaitForPopupData class. Move namespaces and the nested queue declaration; bind original popup component/GAction ports. Priority provider is an explicit constructor dependency; GetUIWindowName retains Path.GetFileName. Only duplicate-Done diagnostic formatting changes. Preserve original constructor assignments, queue comparator/FIFO, active queued-window identity, removal without completion and Clear cancellation behavior. This queue does not itself replace the formal window factory or container.'), ensure_ascii=False, indent=2) + '\n').encode('utf8'))
    print('Current complete window queue migrated; configured queued windows:', len(settings))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    build(parser.parse_args().workspace)
