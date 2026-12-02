"""Replace the existing dungeon dynamic-font PNG from its actual current atlas."""
from __future__ import annotations

import hashlib
import io
import json
import re
import struct
import subprocess
from pathlib import Path

from PIL import Image
import yaml

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


ATLAS = 'unity/Assets/Official/Dungeons/884/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic Atlas_0.png'
FONT = ATLAS.removesuffix(' Atlas_0.png') + '_0.asset'
MATERIAL = ATLAS.removesuffix(' - dynamic Atlas_0.png') + ' Material_2.mat'
IDENTITY = 'assets/reference/current-font-owned-material-identities-source-manifest.json'
HISTORY = 'assets/reference/dungeon-ui/884_156692/prefab-binding-source-manifest.json'
RECEIPT = 'assets/reference/current-dungeon-font-png-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    identity, history = json.loads(read(IDENTITY)), json.loads(read(HISTORY))
    assert identity['manifest'] == source.version and identity['apk_sha256'] == source.apk_sha256
    before, meta = read(ATLAS), read(ATLAS + '.meta')
    historical, = [r for r in history['native_route_dependencies']['current']['assets'] if r['path'] == ATLAS]
    assert sha(before) == historical['sha256']
    committed_meta = subprocess.check_output(['git', 'show', 'HEAD:' + ATLAS + '.meta'], cwd=ROOT)
    assert committed_meta.replace(b'\r\n', b'\n') == meta.replace(b'\r\n', b'\n')
    font, material = read(FONT), read(MATERIAL)
    atlas_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1]
    material_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(MATERIAL + '.meta'))[1]
    assert re.search(rb'(?m)^  material: .*guid: ' + material_guid, font)
    assert atlas_guid in font and atlas_guid in material
    native_atlas = next(r for r in identity['native_objects'] if r['type'] == 'Texture2D')
    cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    inventory = json.loads(read((cache / 'source-manifest.json').relative_to(ROOT).as_posix()))
    assert inventory['manifest'] == source.version and inventory['completed']
    assert sha(read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())) == inventory['inventory_sha256']
    row, = [r for r in inventory['textures'] if r['source']['path_id'] == native_atlas['source']['path_id']
        and r['source']['object_sha256'] == native_atlas['object_sha256']
        and Path(r['source']['input']).name == native_atlas['source']['bundle']]
    converted, = [r for r in row['outputs'] if r['path'].endswith('.asset')]
    payload = read((cache / converted['path']).relative_to(ROOT).as_posix())
    assert sha(payload) == converted['sha256']
    pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: ([0-9a-f]+)', payload)[1].decode())
    assert sha(pixels) == row['pixels_sha256'] and len(pixels) == 2048 * 2048
    image = Image.open(io.BytesIO(before))
    assert image.format == 'PNG' and image.mode == 'RGBA' and image.size == (2048, 2048)
    assert image.getchannel('A').transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes() == pixels
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for origin in identity['native_objects']:
            apk.load(origin['source']['bundle'])
            obj, = [o for o in apk.objects(origin['source']['bundle']) if str(o.path_id) == origin['source']['path_id']]
            assert sha(obj.get_raw_data()) == origin['object_sha256']
        obj, = [o for o in apk.objects(native_atlas['source']['bundle']) if str(o.path_id) == native_atlas['source']['path_id']]
        native = obj.read()
        assert native.m_TextureFormat == 1 and native.m_Width == native.m_Height == 2048 and native.m_MipCount == 1
        importer = yaml.safe_load(meta)['TextureImporter']
        settings = importer['textureSettings']
        assert importer['isReadable'] == int(native.m_IsReadable)
        assert importer['mipmaps']['enableMipMap'] == 0 and importer['mipmaps']['sRGBTexture'] == native.m_ColorSpace
        assert settings['filterMode'] == native.m_TextureSettings.m_FilterMode and settings['aniso'] == native.m_TextureSettings.m_Aniso
        assert struct.pack('<f', float(settings['mipBias'])) == struct.pack('<f', native.m_TextureSettings.m_MipBias)
        assert all(settings['wrap' + axis] == getattr(native.m_TextureSettings, 'm_Wrap' + axis) for axis in 'UVW')
        origin = apk.provenance(obj)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    rgba = Image.new('RGBA', image.size, (255, 255, 255, 255))
    rgba.putalpha(Image.frombytes('L', image.size, pixels))
    stream = io.BytesIO()
    rgba.transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(stream, format='PNG')
    after = stream.getvalue()
    read('scripts/refresh_current_dungeon_font_png.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    inputs.pop(ATLAS)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=ATLAS, previous_sha256=sha(before), sha256=sha(after), meta_sha256=sha(meta),
            source=origin, cab=row['source']['cab'], object_sha256=row['source']['object_sha256'],
            cached_output=converted, pixels_sha256=row['pixels_sha256'], historical=historical,
            format='Same 2048x2048 RGBA PNG and existing readable single-mip importer; white RGB plus complete official Alpha8 data; GUID retained')],
        operation='Replace only the existing dungeon dynamic-font atlas PNG, identified through its local font and Material references and the actual current native font-owned Material. Retain alpha/glyph coordinates and metadata. Same format: direct replacement without runtime validation.')
    assert (ROOT / ATLAS).read_bytes() == before
    (ROOT / ATLAS).write_bytes(after)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Replaced existing dungeon dynamic-font PNG; complete current Alpha8 pixels and unchanged importer/GUID', flush=True)


if __name__ == '__main__':
    refresh()
