"""Recover current island popup/container bindings for the shared native manager."""
from official_source import current_version
import argparse
import hashlib
import json
import os
from pathlib import Path

from UnityPy.classes.PPtr import PPtr
from official_apk import Apk, ROOT
from official_unity_schema import ScriptSchemas


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def object_key(obj):
    return obj.assets_file.name.lower(), obj.path_id


def read_pointer(owner, raw):
    return PPtr(**raw, assetsfile=owner.assets_file).deref() if raw['m_PathID'] else None


def build(work):
    if work.resolve().parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    inputs = ROOT / 'unity/Assets/Official/World/Map/10/Source/ui-prefabs-source-manifest.json'
    sources = json.loads(inputs.read_bytes())
    if sources['manifest'] != current_version():
        raise ValueError('Use the selected current island UI source')
    panels, records = [], []
    operation_outputs = []
    selected = {'PopupWindow', 'WindowContainer', 'WindowMask', 'WindowBlurMask', 'WindowMaskEffectColor', 'StoryNodeRegister', 'WorldUIRoot', 'WorldPanel'}
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
        os.environ['PATH'] = str(ROOT / '.tools/dotnet') + os.pathsep + os.environ.get('PATH', '')
        schemas = ScriptSchemas(code_root=code)
        for name, source in sources['prefabs'].items():
            original = apk.asset(source['bundle'], source['path'])
            if str(original.path_id) != source['path_id']:
                raise ValueError('Original island prefab identity changed: ' + name)
            objects, addresses = [], {}

            def walk(go, path=''):
                raw = go.read_typetree()
                path = path + '/' + raw['m_Name']
                addresses[object_key(go)] = dict(path=path, type='GameObject')
                transform = None
                for reference in raw['m_Component']:
                    obj = read_pointer(go, reference['component'])
                    kind = obj.type.name
                    if kind in ('Transform', 'RectTransform'):
                        transform = obj
                    elif kind == 'MonoBehaviour':
                        script = obj.read(check_read=False).m_Script.read()
                        kind = script.m_ClassName
                    addresses[object_key(obj)] = dict(path=path, type=kind)
                    if kind in selected:
                        objects.append((obj, kind, path))
                for child in transform.read_typetree()['m_Children']:
                    child_transform = read_pointer(transform, child)
                    walk(read_pointer(child_transform, child_transform.read_typetree()['m_GameObject']), path)

            walk(original)

            def convert(owner, value):
                if isinstance(value, dict) and set(value) == {'m_FileID', 'm_PathID'}:
                    target = read_pointer(owner, value)
                    if target is None:
                        return None
                    known = addresses.get(object_key(target))
                    if known is not None:
                        return known
                    return dict(asset=target.read().m_Name, type=target.type.name, source=apk.provenance(target))
                if isinstance(value, dict):
                    return {key: convert(owner, val) for key, val in value.items()}
                if isinstance(value, list):
                    return [convert(owner, val) for val in value]
                return value

            bindings = []
            for obj, kind, path in objects:
                raw = schemas.read(obj)
                fields = {key: value for key, value in raw.items() if key not in (
                    'm_ObjectHideFlags', 'm_GameObject', 'm_Enabled', 'm_Script', 'm_Name', 'm_EditorHideFlags')}
                bindings.append(dict(path=path, type=kind, enabled=raw['m_Enabled'], fields=convert(obj, fields)))
                records.append(dict(prefab=name, path=path, type=kind, fields=raw, source=apk.provenance(obj)))
            if bindings:
                panels.append(dict(name=name, originalPath=source['path'], bindings=bindings))
        code_inputs = apk.source.verify_code_files([code / ('client-source' if name in ('StoryNodeRegister', 'WorldUIRoot', 'WorldPanel') else 'framework-firstpass-source') / ('Framework.UI/' if name == 'WindowContainer' else '') / (name + '.cs')
            for name in sorted(selected)] + [code / 'client-source' / (name + '.cs')
            for name in ('OpenWindowNode', 'CloseWindowNode', 'CloseAllWindowNode', 'UIRootBase', 'UIRootScopeModule',
                'UIRootManager', 'StoryPlayEnvMainUI', 'StoryPlayMainUIEnvParam', 'StoryPlayEnvOtherUI', 'StoryPlayEnvOtherUIParam',
                'StartStoryNode', 'EnterStoryWorldCameraNode', 'ExitStoryWorldCameraNode', 'HideAllUINode', 'ShowAllUINode', 'DialogNode', 'OptionDialogNode')]
            + [code / 'framework-firstpass-source' / (name + '.cs') for name in (
                'IWindowManagerExtensions', 'PopupWindowOperationExtensions', 'PopupWindowException', 'PopupWindowCancelException')]
            + [code / 'framework-source/Framework/CanvasGroupExtensions.cs'])
        previous_path = work / 'map10-native-windows/source-manifest.json'
        previous = json.loads(previous_path.read_bytes()) if previous_path.exists() else {}
        known = {row['path']: row['sha256'] for row in previous.get('operationTaskOutputs', [])}
        for name in ('PopupWindowOperationExtensions', 'PopupWindowException', 'PopupWindowCancelException'):
            text = (code / 'framework-firstpass-source' / (name + '.cs')).read_text('utf8')
            if name == 'PopupWindowOperationExtensions':
                text = text.replace('ref token)', 'out token)').replace('sPool.TryPop(ref popupWindowOperationTaskSource)',
                    'sPool.TryPop(out popupWindowOperationTaskSource)')
            raw = ('// Migrated current source; see map10-native-window-bindings-source-manifest.json.\n'
                'namespace Zjcs.Official.WindowOperations\n{\n' + text + '\n}\n').encode()
            path = ROOT / 'unity/Assets/Game/Runtime/Official/WindowOperations' / (name + '.cs')
            if path.exists() and path.read_bytes() != raw and sha(path.read_bytes()) != known.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve a changed native window operation source: ' + str(path))
            path.write_bytes(raw)
            operation_outputs.append(dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(raw)))
    payload = dict(manifest=current_version(), mapClassId=10, prefabs=panels)
    proof = dict(manifest=current_version(), uiSource=dict(path=inputs.relative_to(ROOT).as_posix(), sha256=sha(inputs.read_bytes())),
        originalCode=code_inputs, components=records, operationTaskOutputs=operation_outputs,
        generator=dict(path=Path(__file__).resolve().relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    target = work / 'map10-native-windows'
    target.mkdir(exist_ok=True)
    for name, value in [('bindings.json', payload), ('source-manifest.json', proof)]:
        (target / name).write_bytes((json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf8'))
    print('Recovered current island window bindings:', len(panels), 'prefabs,', len(records), 'components', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    build(parser.parse_args().workspace.resolve())
