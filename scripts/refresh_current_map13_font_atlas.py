"""Restore the current complete atlas in the existing Map13 font-local Texture2D."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_native_images import serialization_format
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout


ATLAS = 'unity/Assets/Official/World/Map/13/NativeText/FZY4K-Dynamic-Atlas.texture.asset'
IDENTITY = 'assets/reference/current-font-owned-material-identities-source-manifest.json'
BINDING = 'assets/reference/official-map/map13-native-text-binding-source-manifest.json'
RECEIPT = 'assets/reference/current-map13-font-atlas-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    identity = json.loads(read(IDENTITY))
    binding = json.loads(read(BINDING))
    assert identity['manifest'] == source.version and identity['apk_sha256'] == source.apk_sha256
    for row in binding['imported']:
        if row['path'] != ATLAS:
            assert sha(read(row['path'])) == row['sha256'], row['path']
        assert sha(read(row['path'] + '.meta')) == row['meta_sha256']
    before, meta = read(ATLAS), read(ATLAS + '.meta')
    previous_git = subprocess.check_output(['git', 'show', 'HEAD:' + ATLAS], cwd=ROOT)
    assert sha(previous_git) in (sha(before), sha(before.replace(b'\r\n', b'\n')))
    assert re.search(rb'(?m)^  m_Width: 0\r?$', before) and re.search(rb'(?m)^  m_Height: 0\r?$', before)
    cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    manifest = json.loads(read((cache / 'source-manifest.json').relative_to(ROOT).as_posix()))
    assert manifest['manifest'] == source.version and manifest['completed']
    assert sha(read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())) == manifest['inventory_sha256']
    original = next(r for r in identity['native_objects'] if r['type'] == 'Texture2D')
    row, = [r for r in manifest['textures'] if r['source']['path_id'] == original['source']['path_id']
        and Path(r['source']['input']).name == original['source']['bundle']]
    assert row['source']['object_sha256'] == original['object_sha256']
    assert row['native_format'] == 1 and row['source']['width'] == row['source']['height'] == 2048 and len(row['mips']) == 1
    converted, = [r for r in row['outputs'] if r['path'].endswith('.asset')]
    current = read((cache / converted['path']).relative_to(ROOT).as_posix())
    assert sha(current) == converted['sha256']
    payload = retain_version_layout(before, retain_editor_defaults(before, current))
    assert serialization_format(before) == serialization_format(payload)
    assert re.search(rb'(?m)^  m_IsReadable: 1\r?$', payload)
    pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]+)[\'\"]?\r?$', payload)[1].decode())
    mip = row['mips'][0]
    assert len(pixels) == 2048 * 2048 and sha(pixels) == row['pixels_sha256'] == mip.get('native_sha256', mip.get('rgba_sha256'))
    if b'\r\n' in before:
        payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for origin in identity['native_objects']:
            apk.load(origin['source']['bundle'])
            obj, = [o for o in apk.objects(origin['source']['bundle']) if str(o.path_id) == origin['source']['path_id']]
            assert obj.type.name == origin['type'] and sha(obj.get_raw_data()) == origin['object_sha256']
        obj, = [o for o in apk.objects(original['source']['bundle']) if str(o.path_id) == original['source']['path_id']]
        native = obj.read()
        assert native.m_Width == native.m_Height == 2048 and native.m_TextureFormat == 1 and native.m_IsReadable
        origin = apk.provenance(obj)
        font = apk.asset('textmesh_pro_fonts_fzy4k', '/FZY4K.TTF')
        ttf, = [r for r in binding['imported'] if r['path'].endswith('.ttf')]
        assert sha(bytes(font.read().m_FontData)) == sha(read(ttf['path']))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    read('scripts/refresh_current_map13_font_atlas.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    inputs.pop(ATLAS)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=ATLAS, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta),
            source=origin, cab=row['source']['cab'], object_sha256=row['source']['object_sha256'],
            pixels_sha256=row['pixels_sha256'], cached_output=converted,
            format='Same existing readable Alpha8 Texture2D class, version and field layout; complete 2048x2048 current atlas; original GUID retained')],
        operation='Replace the existing empty Map13 font-local atlas with its complete current official Alpha8 pixels. The current font, owned Material and native atlas match their original source objects; installed font/Material/TTF snapshots and local metadata remain bound. Preserve the local mutable atlas instance rather than sharing another font cache. Same serialization format: direct replacement without runtime validation. This does not certify other font assets or glyph-cache states.')
    assert (ROOT / ATLAS).read_bytes() == before
    (ROOT / ATLAS).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Restored complete current Map13 font-local atlas: 2048x2048 Alpha8; same format and GUID', flush=True)


if __name__ == '__main__':
    refresh()
