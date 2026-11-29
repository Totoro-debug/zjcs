"""Port the selected original decoration camera/view controllers."""
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import metadata, sha


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/client-source'
    names = ('HomeViewController', 'HomeViewControlData', 'HomeViewControlConfig', 'ViewData', 'ViewDataType',
             'OnGlobalZoomResult')
    math_path = source.prepared_path / 'official-code/common-source/Common/MathUtils.cs'
    inputs = source.verify_code_files([code / (name + '.cs') for name in names] + [math_path])
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__))
    inputs['scripts/prepare_home_auto_increase_runtime.py'] = sha(ROOT / 'scripts/prepare_home_auto_increase_runtime.py')
    destination = ROOT / 'unity/Assets/Game/Runtime/Official/HomeDecorationUI'
    camera_destination = destination.parent / 'HomeCamera'
    receipt = ROOT / 'assets/reference/home-decoration-view-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.is_file() else {}
    payloads = {}
    for name in names:
        body = (code / (name + '.cs')).read_text('utf-8-sig').replace('\r\n', '\n')
        body = re.sub(r'^using [^\n]+;\n', '', body, flags=re.M)
        body = re.sub(r'^\s*//IL_[^\n]*\n', '', body, flags=re.M)
        folder, namespace = destination, 'Zjcs.Official.HomeDecorationUI'
        if name == 'HomeViewController':
            for service in ('ICameraControlManager CameraControlManager', 'IInputOperationModule InputOperationModule'):
                before = '\t[Inject]\n\tprotected ' + service
                if body.count(before) != 1:
                    raise ValueError('Review original decoration view injection: ' + service)
                body = body.replace(before, '\tpublic ' + service)
            start = body.index('\t\t\tGLoggerErrorInterpolatedStringHandler message')
            end = body.index('\n', body.index('\t\t\tLog.Error(', start))
            body = body[:start] + '\t\t\tDebug.LogError($"持续时间：{duration},必须大于0");' + body[end:]
            body = body.replace('MathUtils.Clamp(', 'HomeDecorationViewMath.Clamp(')
        elif name == 'HomeViewControlConfig':
            if body.count('[ScriptableObjectConfig]\n') != 1:
                raise ValueError('Review original decoration view config attribute')
            body = body.replace('[ScriptableObjectConfig]\n', '')
        elif name == 'OnGlobalZoomResult':
            # Restore the compiler-generated backing field as a Unity-compatible
            # auto-property without changing its accessors or constructor.
            start = body.index('\tpublic Vector2 ScreenPos\n')
            end = body.index('\n\tpublic float ZoomFactor', start)
            if 'return field;' not in body[start:end] or 'field = value;' not in body[start:end]:
                raise ValueError('Review original zoom position backing field')
            body = body[:start] + '\tpublic Vector2 ScreenPos { get; private set; }\n' + body[end:]
            folder, namespace = camera_destination, 'Zjcs.Official.HomeCamera'
        header = ('// Selected original decoration view; explicit existing camera/input services.\n'
                  'using System;\nusing System.Collections.Generic;\nusing UnityEngine;\n'
                  'using UnityEngine.Events;\nusing UnityEngine.UI;\n'
                  'using Zjcs.Official.HomeCamera;\nusing Zjcs.Official.HomeUI;\n'
                  'using Zjcs.Official.HomeEntityCreation;\nusing Zjcs.Official.ProfessionUI;\n'
                  'using Object = UnityEngine.Object;\n')
        if name == 'OnGlobalZoomResult':
            header = 'using UnityEngine;\n'
        payloads[folder / (name + '.cs')] = (header + 'namespace ' + namespace + '\n{\n' + body + '\n}\n').encode('utf8')
    math = math_path.read_text('utf-8-sig').replace('\r\n', '\n')
    methods = re.findall(r'\tpublic static float Clamp\(float val, float min, float max\)\n\t\{\n.*?\n\t\}', math, re.S)
    if len(methods) != 1:
        raise ValueError('Review original float clamp')
    payloads[destination / 'HomeDecorationViewMath.cs'] = (
        'using System;\nnamespace Zjcs.Official.HomeDecorationUI\n{\ninternal static class HomeDecorationViewMath\n{\n'
        + methods[0] + '\n}\n}\n').encode('utf8')
    for path, raw in payloads.items():
        if path.exists() and path.read_bytes() != raw and previous.get('outputs', {}).get(path.relative_to(ROOT).as_posix()) != sha(path):
            raise ValueError('Preserve changed decoration view source: ' + str(path))
    outputs = {}
    for path, raw in payloads.items():
        path.write_bytes(raw)
        for item in (path, metadata(path)):
            outputs[item.relative_to(ROOT).as_posix()] = sha(item)
    receipt.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs,
        adaptation='Original focus timing, slider formulas, input subscription, camera/border/axis restoration and config lookups retained; existing camera/input ports injected explicitly; diagnostic logging and compiler backing field syntax adapted.',
        scope='Original view controller and config types; native config resource binding and host window integration pending.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('HOME_DECORATION_VIEW_PORTED', flush=True)


if __name__ == '__main__':
    build()
