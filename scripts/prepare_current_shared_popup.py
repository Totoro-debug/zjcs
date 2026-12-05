"""Update the shared complete popup class from current source using its existing async port."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_window_queue import block
import prepare_unity_map13_minimap_window as prior

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/World/Map13MiniMapWindows'
RECEIPT = ROOT / 'assets/reference/official-map/current-shared-popup-source-manifest.json'


def record(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def replay(work, code):
    tree = ast.parse(Path(prior.__file__).read_text('utf8'))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'build')
    stop = next(index for index, node in enumerate(function.body)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name) and node.value.func.id == 'emit'
        and node.value.args and isinstance(node.value.args[0], ast.Constant) and node.value.args[0].value == 'PopupWindow.cs')
    function.name = 'build_popup_only'
    function.body = function.body[:stop + 1]
    module = ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[]))
    scope = dict(vars(prior), SOURCE=code, DEST=work / 'popup-current-replay')
    exec(compile(module, str(prior.__file__), 'exec'), scope)
    scope['build_popup_only'](work)
    return work / 'popup-current-replay/PopupWindow.cs'


def wrap(text):
    text = re.sub(r'^using Framework(?:\.[\w.]+)?;\s*', '', text, flags=re.M)
    return ('// Migrated selected source; see current-shared-popup-source-manifest.json.\n'
        'using Object = UnityEngine.Object;\nnamespace Zjcs.Official.World.Map13MiniMapWindows\n{\n'
        + text + '\n}\n').encode('utf8')


def normalize(text):
    tokens = re.findall(r'@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/|\s+|.', text)
    return ''.join(token for token in tokens if not token.isspace() and not token.startswith(('//', '/*')))


def build(work):
    work = work.resolve()
    if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
        raise ValueError('Use an owned validation workspace')
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    names = ['PopupWindow.cs', 'PopupWindowFullScreenOverride.cs', 'WindowDependence.cs',
             'WindowType.cs', 'WindowMaskType.cs', 'WindowLifeType.cs']
    inputs = [code / 'framework-firstpass-source' / name for name in names]
    verified = source.verify_code_files(inputs)
    popup = replay(work, code)
    outputs = {DEST / 'PopupWindow.cs': popup.read_bytes()}
    reused = []
    for path in inputs[1:]:
        text = path.read_text('utf8')
        if path.name == 'PopupWindowFullScreenOverride.cs':
            start, _, end = block(text, 'if ((Object)(object)mPopupWindow == (Object)null)\n\t\t{\n\t\t\tGLogger')
            text = text[:start] + ('if ((Object)(object)mPopupWindow == (Object)null)\n\t\t{\n'
                '\t\t\tDebug.LogError("PopupWindowFullScreenOverride.OnEnable 找不到父节点上的 PopupWindow, go:" + gameObject.name);\n\t\t}') + text[end:]
            outputs[DEST / path.name] = wrap(text)
        else:
            existing = DEST / path.name
            actual = existing.read_text('utf8')
            marker = 'public ' + ('class ' if path.stem == 'WindowDependence' else 'enum ') + path.stem
            a, _, b = block(text, marker)
            c, _, d = block(actual, marker)
            if normalize(text[a:b]) != normalize(actual[c:d]):
                raise ValueError('Review changed shared popup dependency: ' + path.name)
            reused.extend((existing, Path(str(existing) + '.meta')))
    for path, data in outputs.items():
        path.write_bytes(data)
        metadata = Path(str(path) + '.meta')
        if not metadata.is_file():
            value = hashlib.md5(('zjcs/current-shared-popup/' + path.name).encode()).hexdigest()
            metadata.write_bytes(('fileFormatVersion: 2\nguid: ' + value + '\n').encode())
    paths = [item for path in outputs for item in (path, Path(str(path) + '.meta'))]
    RECEIPT.write_bytes((json.dumps(dict(manifest=source.version, verified_code_inputs=verified,
        inputs=[record(path) for path in inputs],
        tools=[record(Path(__file__).resolve()), record(Path(prior.__file__))],
        outputs=[record(path) for path in paths],
        bindings=[record(path) for path in reused] + [record(DEST / 'Map13WindowServices.cs')]
            + [record(ROOT / relative) for relative in (
                'unity/Assets/Game/Editor/Map13MiniMap/OfficialMap13MiniMapMarkDialogsAcceptance.cs',
                'unity/Assets/Game/Editor/Map13MiniMap/OfficialMainlineMiniMapRootAcceptance.Panel.cs',
                'scripts/fixtures/partner_friendship_dialog_validation.cs')],
        operation='Reuse the formal-map complete PopupWindow and its existing exact async state-machine translation, replayed against selected current source. Migrate complete FullScreenOverride and current dependence/enums; preserve existing metadata. Keep original override stack/reordering, outermost-parent search, cached owner, enable/disable registration and change-only full-screen notifications. Only missing-owner diagnostic formatting and DI/window-host boundaries differ. Native factories, containers and initial-island entry still require integration.'), ensure_ascii=False, indent=2) + '\n').encode('utf8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, required=True)
    build(parser.parse_args().workspace)
