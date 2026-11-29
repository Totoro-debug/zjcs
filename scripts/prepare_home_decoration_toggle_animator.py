"""Reuse the official toggle status base for native decoration tab animation."""
import json
from pathlib import Path
import re

from official_apk import ROOT
from official_source import OfficialSource
from prepare_home_auto_increase_runtime import metadata, sha
from prepare_home_decoration_content import clean, span


def build():
    source = OfficialSource()
    code = source.prepared_path / 'official-code/framework-firstpass-source'
    paths = [code / (name + '.cs') for name in ('UIToggleAnimator', 'UIToggleStatusBase')]
    inputs = source.verify_code_files(paths)
    shared = ROOT / 'unity/Assets/Game/Runtime/Official/SkillsUI/UIToggleStatusBase.cs'
    originals = []
    for path in (paths[1], shared):
        raw = clean(path.read_text('utf-8-sig')).replace('UnityEngine.Object', 'Object')
        start, end = span(raw, 'public abstract class UIToggleStatusBase')
        originals.append(re.sub(r'\s+', '', raw[start:end]))
    if originals[0] != originals[1]:
        raise ValueError('Shared toggle status base differs from current official source')
    for path in (Path(__file__), shared, ROOT / 'scripts/prepare_home_decoration_content.py',
                 ROOT / 'scripts/prepare_home_auto_increase_runtime.py'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    destination = shared.with_name('UIToggleAnimator.cs')
    receipt = ROOT / 'assets/reference/home-decoration-toggle-animator-source-manifest.json'
    previous = json.loads(receipt.read_bytes()) if receipt.exists() else {}
    raw = ('// Original framework toggle animation; shared status lifecycle unchanged.\n'
        'using UnityEngine;\nusing Object = UnityEngine.Object;\nnamespace Zjcs.Official.SkillsUI\n{\n'
        + clean(paths[0].read_text('utf-8-sig')) + '\n}\n').encode('utf8')
    if destination.exists() and destination.read_bytes() != raw and previous.get('outputs', {}).get(destination.relative_to(ROOT).as_posix()) != sha(destination):
        raise ValueError('Preserve changed shared toggle animator')
    destination.write_bytes(raw)
    outputs = {path.relative_to(ROOT).as_posix(): sha(path) for path in (destination, metadata(destination))}
    receipt.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        adaptation='Namespace only; original toggle-on/off Animator bool assignments, instant end-state play and null-target branch retained; existing status base verified against the current source.',
        scope='Shared toggle animator code; native animator/prefab binding and rendered transitions pending.'),
        ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_DECORATION_TOGGLE_ANIMATOR_PORTED', flush=True)


if __name__ == '__main__':
    build()
