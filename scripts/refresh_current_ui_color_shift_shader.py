"""Replace the existing ColorShift adaptation with the complete current CG conversion."""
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


SHADER = 'unity/Assets/Game/Shaders/OfficialUIColorShift.shader'
RECEIPT = 'assets/reference/current-ui-color-shift-shader-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert SHADER not in dirty and SHADER + '.meta' not in dirty
    before, meta = (ROOT / SHADER).read_bytes(), (ROOT / (SHADER + '.meta')).read_bytes()
    assert b'UI/ColorShift, APK 854_156383 shader pathId 6814085886608541704.' in before
    original_revision = subprocess.check_output(['git', 'log', '-1', '--format=%H', '--', SHADER], cwd=ROOT).decode().strip()
    original_git = subprocess.check_output(['git', 'show', original_revision + ':' + SHADER], cwd=ROOT)
    assert sha(original_git) in (sha(before), sha(before.replace(b'\r\n', b'\n')))
    cache = source.prepared_path / 'native-conversion/all-assets/windows-shaders'
    manifest_raw = (cache / 'source-manifest.json').read_bytes()
    manifest = json.loads(manifest_raw)
    inventory = cache.parent / 'inventory.json'
    assert manifest['manifest'] == source.version and manifest['completed'] and not manifest['unresolved']
    assert sha(inventory.read_bytes()) == manifest['inventory_sha256']
    inputs = {(cache / 'source-manifest.json').relative_to(ROOT).as_posix(): sha(manifest_raw),
        inventory.relative_to(ROOT).as_posix(): manifest['inventory_sha256']}
    for digest in [manifest['generator_sha256']] + [r['sha256'] for r in manifest['conversion_dependencies']]:
        path = cache / 'Converters' / (digest + '.py')
        assert sha(path.read_bytes()) == digest
        inputs[path.relative_to(ROOT).as_posix()] = digest
    row, = [r for r in manifest['shaders'] if r['source']['input'].startswith('inputs/DefaultPackage/')
        and r['source']['path_id'] == '6814085886608541704']
    assert row['source']['name'] == 'UI/ColorShift'
    current_raw = (cache / row['path']).read_bytes()
    assert sha(current_raw) == row['sha256']
    inputs[(cache / row['path']).relative_to(ROOT).as_posix()] = row['sha256']
    containers = lambda raw: re.findall(rb'\b(CGPROGRAM|HLSLPROGRAM)\s*\r?\n', raw)
    assert containers(before) == containers(current_raw) == [b'CGPROGRAM']
    old_keywords = set(re.findall(rb'(?m)^\s*#pragma multi_compile_local _ (\w+)\s*$', before))
    new_keywords = set(re.findall(rb'(?m)^\s*#pragma multi_compile_local __ (\w+)\s*$', current_raw))
    assert old_keywords == new_keywords == {b'UNITY_UI_CLIP_RECT', b'UNITY_UI_ALPHACLIP'}
    keywords = sorted(k.decode() for k in old_keywords)
    expected = {tuple(k for k, enabled in zip(keywords, flags) if enabled) for flags in itertools.product((False, True), repeat=2)}
    assert {(r['subshader'], r['pass_index']) for r in row['programs']} == {(0, 0)}
    assert {tuple(sorted(r['keywords'])) for r in row['programs']} == expected and len(row['programs']) == 4
    for program in row['programs']:
        path = cache / program['path']
        assert sha(path.read_bytes()) == program['sha256']
        inputs[path.relative_to(ROOT).as_posix()] = program['sha256']
    name, = re.findall(rb'\bShader\s+"([^"\r\n]+)"', before)
    payload, count = re.subn(rb'\bShader\s+"[^"\r\n]+"', lambda _: b'Shader "' + name + b'"', current_raw, count=1)
    assert count == 1
    assert not re.findall(rb'(?mi)^\s*Fallback\b[^\r\n]*', before)
    payload, count = re.subn(rb'(?mi)^\s*Fallback\s+Off\s*$', b'', payload)
    assert count == 1
    payload = ('// Current UI/ColorShift Windows conversion: ' + source.version + '.\n').encode() + payload
    if b'\r\n' in before:
        payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        src = row['source']
        apk.load(Path(src['input']).name)
        obj = apk.env.get_cab(src['cab'].lower()).objects[int(src['path_id'])]
        assert obj.type.name == 'Shader' and sha(obj.get_raw_data()) == src['object_sha256']
        assert obj.read().m_ParsedForm.m_Name == 'UI/ColorShift'
        origin = apk.provenance(obj)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    inputs['scripts/refresh_current_ui_color_shift_shader.py'] = sha(Path(__file__).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert (ROOT / SHADER).read_bytes() == before and (ROOT / (SHADER + '.meta')).read_bytes() == meta
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=SHADER, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta),
            source=origin, cab=src['cab'], object_sha256=src['object_sha256'], name='UI/ColorShift', loading_name=name.decode(),
            converted_path=(cache / row['path']).relative_to(ROOT).as_posix(), converted_sha256=row['sha256'],
            historical=dict(git_revision=original_revision, git_sha256=sha(original_git)),
            format='ShaderLab CGPROGRAM; same two local keyword dimensions and all four original combinations')],
        operation='Replace the existing old hand-adapted UI/ColorShift shader with its complete current verified Windows conversion. Preserve GUID, loading name, CG container, implicit disabled fallback and the complete existing four-combination keyword domain. No unused shader is converted; same-format direct replacement without runtime validation.')
    (ROOT / SHADER).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Replaced current UI/ColorShift: complete native CG programs, existing four keyword combinations', flush=True)


if __name__ == '__main__':
    replace()
