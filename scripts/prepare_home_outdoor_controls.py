"""Migrate the selected optional outdoor light override without changing its lifecycle."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_entity_bindings import remove_logging


TARGET = ROOT / 'unity/Assets/Game/Runtime/Official/HomeSceneUiControls/HomeLightSettingOverride.cs'
RECEIPT = ROOT / 'assets/reference/home-outdoor-controls-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def strip_original_info(text):
    pattern = re.compile(r'(?m)^[\t ]*GLoggerInfoInterpolatedStringHandler [^\n]+\n.*?^[\t ]*Log.Info\([^\n]+\);\n', re.S)
    def strip(match):
        for line in match[0].splitlines()[1:-1]:
            value = line.strip()
            if value and value not in ('{', '}', 'if (enabled)') and not value.startswith('message.Append'):
                raise ValueError('Verify original light diagnostic before removing it: ' + value)
        return ''
    result, count = pattern.subn(strip, text)
    if count != 3:
        raise ValueError('Verify the original three light-override information diagnostics')
    return result


def prepare():
    source = OfficialSource()
    if source.version != current_version():
        raise ValueError('Outdoor controls require the selected current source')
    original = source.prepared_path / 'official-code/client-source/LightSettingOverride.cs'
    inputs = source.verify_code_files([original])
    text = original.read_text('utf-8-sig')
    guard = 'typeof(Light2D).Assembly.GetType("UnityEngine.Rendering.Universal.RendererLightingSettings") != null'
    member = 'RendererLightingSettings.shadowlessLightTextureScale'
    if text.count(guard) != 1 or text.count(member) != 3:
        raise ValueError('Verify the original optional pipeline guard and capture/restore sequence')
    text = re.sub(r'(?m)^using [^\n]+;\n|^\s*//IL_[^\n]*\n', '', text)
    text = remove_logging(strip_original_info(text), 'LightSettingOverride')
    text = text.replace('public class LightSettingOverride', 'public class HomeLightSettingOverride')
    text = text.replace(guard, 'Settings.IsSupported')
    text = text.replace(member, 'Settings.ShadowlessLightTextureScale')
    anchor = 'public class HomeLightSettingOverride : MonoBehaviour\n{'
    if text.count(anchor) != 1:
        raise ValueError('Verify the original light override declaration')
    text = text.replace(anchor, anchor + '\n    public IHomeRendererLightingSettings Settings { get; set; } = HomeRendererLightingSettings.Current;\n')
    template = ROOT / 'scripts/templates/home_outdoor_controls/HomeRendererLightingSettings.cs'
    raw = ('// Selected official outdoor light override; see its source receipt.\n'
           'using System;\nusing System.Reflection;\nusing UnityEngine;\n'
           'using UnityEngine.Rendering.Universal;\n\nnamespace Zjcs.Official.HomeSceneUiControls\n{\n'
           + text.strip() + '\n\n' + template.read_text('utf-8').strip() + '\n}\n').encode('utf-8')
    prior = json.loads(RECEIPT.read_bytes())['outputs'] if RECEIPT.exists() else {}
    token = hashlib.md5(b'zjcs:home-outdoor-controls:HomeLightSettingOverride').hexdigest()
    meta = ('fileFormatVersion: 2\nguid: ' + token + '\nMonoImporter:\n  externalObjects: {}\n').encode()
    outputs = {}
    for path, data in ((TARGET, raw), (Path(str(TARGET) + '.meta'), meta)):
        key = path.relative_to(ROOT).as_posix()
        if path.exists() and path.read_bytes() != data and sha(path.read_bytes()) != prior.get(key):
            raise ValueError('Preserve another outdoor control change: ' + key)
        path.write_bytes(data)
        outputs[key] = sha(data)
    for path in (Path(__file__), template, ROOT / 'scripts/prepare_home_entity_bindings.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    validation = [ROOT / 'scripts/fixtures/home_outdoor_controls_validation.cs',
                  ROOT / 'scripts/test_home_outdoor_controls.ps1',
                  ROOT / 'scripts/unity_isolated_desktop.ps1', ROOT / 'scripts/validation_workspace.ps1',
                  ROOT / 'scripts/unity_internal_display.ps1', ROOT / 'scripts/assert_home_validation_project.ps1',
                  TARGET.parent / 'Zjcs.Official.HomeSceneUiControls.asmdef']
    receipt = dict(manifest=source.version, inputs=inputs, outputs=outputs,
        validation_inputs={p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in validation if p.exists()},
        adaptations=['Original optional-feature detection and enable/disable capture/restore order are retained.',
                     'The optional URP static member crosses an explicit local settings interface; unsupported pipelines retain the original inactive branch.',
                     'Only original logging and decompiler syntax are removed.'],
        scope='Original optional light override component; complete native outdoor resource binding and formal scene verification remain separate.')
    RECEIPT.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Prepared original outdoor light override')


if __name__ == '__main__':
    prepare()
