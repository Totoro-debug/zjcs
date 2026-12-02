"""Replace the installed TMP Sprite shader with its current complete CG programs."""
from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


SHADER = 'unity/Assets/TextMesh Pro/Shaders/TMP_Sprite.shader'
RECEIPT = 'assets/reference/current-tmp-sprite-shader-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert SHADER not in dirty and SHADER + '.meta' not in dirty
    before, meta = (ROOT / SHADER).read_bytes(), (ROOT / (SHADER + '.meta')).read_bytes()
    revision = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', SHADER], cwd=ROOT).decode().strip()
    historical = subprocess.check_output(['git', 'show', revision + ':' + SHADER], cwd=ROOT)
    assert sha(historical) in (sha(before), sha(before.replace(b'\r\n', b'\n')))
    cache = source.prepared_path / 'native-conversion/all-assets/windows-shaders'
    inputs = {}

    def read(path):
        raw = path.read_bytes()
        inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
        return raw

    manifest = json.loads(read(cache / 'source-manifest.json'))
    assert manifest['manifest'] == source.version and manifest['completed'] and not manifest['unresolved']
    assert sha(read(cache.parent / 'inventory.json')) == manifest['inventory_sha256']
    for digest in [manifest['generator_sha256']] + [r['sha256'] for r in manifest['conversion_dependencies']]:
        assert sha(read(cache / 'Converters' / (digest + '.py'))) == digest
    row, = [r for r in manifest['shaders'] if r['source']['input'].startswith('inputs/DefaultPackage/')
        and r['source']['path_id'] == '3416126243364311598']
    assert row['source']['name'] == 'TextMeshPro/Sprite'
    payload = read(cache / row['path'])
    assert sha(payload) == row['sha256']
    for raw in (before, payload):
        assert re.findall(rb'\b(CGPROGRAM|HLSLPROGRAM)\s*\r?\n', raw) == [b'CGPROGRAM']
        assert re.findall(rb'\bShader\s+"([^"\r\n]+)"', raw) == [b'TextMeshPro/Sprite']
        assert set(re.findall(rb'(?m)^\s*#pragma multi_compile __ (\w+)\s*$', raw)) == {b'UNITY_UI_CLIP_RECT', b'UNITY_UI_ALPHACLIP'}
        assert b'#pragma multi_compile_local' not in raw
    keywords = ('UNITY_UI_ALPHACLIP', 'UNITY_UI_CLIP_RECT')
    expected = {tuple(k for k, enabled in zip(keywords, flags) if enabled) for flags in itertools.product((False, True), repeat=2)}
    assert {(p['subshader'], p['pass_index']) for p in row['programs']} == {(0, 0)}
    assert len(row['programs']) == 4 and {tuple(sorted(p['keywords'])) for p in row['programs']} == expected
    for program in row['programs']:
        assert sha(read(cache / program['path'])) == program['sha256']
    assert not re.findall(rb'(?mi)^\s*Fallback\b[^\r\n]*', before)
    payload, count = re.subn(rb'(?mi)^\s*Fallback\s+Off\s*$', b'', payload)
    assert count == 1
    if b'\r\n' in before:
        payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        src = row['source']
        apk.load(Path(src['input']).name)
        obj = apk.env.get_cab(src['cab'].lower()).objects[int(src['path_id'])]
        assert obj.type.name == 'Shader' and sha(obj.get_raw_data()) == src['object_sha256']
        assert obj.read().m_ParsedForm.m_Name == 'TextMeshPro/Sprite'
        origin = apk.provenance(obj)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    read(Path(__file__).resolve())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert (ROOT / SHADER).read_bytes() == before and (ROOT / (SHADER + '.meta')).read_bytes() == meta
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=SHADER, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta),
            source=origin, cab=src['cab'], object_sha256=src['object_sha256'], name='TextMeshPro/Sprite',
            converted_path=(cache / row['path']).relative_to(ROOT).as_posix(), converted_sha256=row['sha256'],
            historical=dict(git_revision=revision, git_sha256=sha(historical)),
            format='ShaderLab CGPROGRAM; same two global keyword dimensions and all four combinations')],
        operation='Replace the existing TMP Sprite shader with the complete current verified Windows conversion. Preserve Shader name, GUID, CG container, disabled implicit fallback and existing global keyword domain. No unused shaders converted; same-format direct replacement without runtime validation.')
    (ROOT / SHADER).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Replaced existing TMP Sprite shader with all four current CG programs', flush=True)


if __name__ == '__main__':
    replace()
