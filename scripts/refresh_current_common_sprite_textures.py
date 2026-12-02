"""Refresh existing Common PNG atlases and their current wrap settings."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

from PIL import Image
import yaml

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


RECEIPT = 'assets/reference/current-common-sprite-textures-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        name = path.relative_to(ROOT).as_posix()
        assert name not in dirty, name
        raw = path.read_bytes()
        inputs[name] = sha(raw)
        return raw

    cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    manifest = json.loads(read(cache / 'source-manifest.json'))
    assert manifest['manifest'] == source.version and manifest['completed']
    assert sha(read(cache.parent / 'inventory.json')) == manifest['inventory_sha256']
    row, = [r for r in manifest['textures'] if r['source']['path_id'] == '6851371968451515034'
        and Path(r['source']['input']).name == 'defaultpackage_assets_textmesh_pro_assets_sprite_assets_common.bundle']
    assert row['native_format'] == 4 and len(row['mips']) == 1 and row['pixel_bytes'] == 400 * 200 * 4
    converted, = [r for r in row['outputs'] if r['path'].endswith('.asset')]
    payload = read(cache / converted['path'])
    assert sha(payload) == converted['sha256']
    pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]+)[\'\"]?\r?$', payload)[1].decode())
    assert sha(pixels) == row['pixels_sha256'] == row['mips'][0]['rgba_sha256']
    outputs, replacements = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        apk.load(Path(row['source']['input']).name)
        obj = apk.env.get_cab(row['source']['cab'].lower()).objects[int(row['source']['path_id'])]
        assert obj.type.name == 'Texture2D' and sha(obj.get_raw_data()) == row['source']['object_sha256']
        texture = obj.read()
        settings = texture.m_TextureSettings
        assert texture.m_MipCount == 1 and texture.m_Width == 400 and texture.m_Height == 200
        for map_id in (12, 13, 14):
            path = f'unity/Assets/Official/World/Map/{map_id}/UI/Common.png'
            historical_path = f'unity/Assets/Official/World/Map/{map_id}/UI/source-manifest.json'
            old = json.loads(read(ROOT / historical_path))['source']['commonSpriteAsset']
            assert old['texture']['path_id'] == str(obj.path_id)
            raw, meta = read(ROOT / path), read(ROOT / (path + '.meta'))
            assert sha(raw) == old['output']['sha256']
            image = Image.open(io.BytesIO(raw)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            assert image.size == (400, 200)
            pixel_changes = image.tobytes() != pixels
            stream = io.BytesIO()
            Image.frombytes('RGBA', (400, 200), pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(stream, format='PNG')
            png = stream.getvalue() if pixel_changes else raw
            assert Image.open(io.BytesIO(png)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes() == pixels
            importer = yaml.safe_load(meta)['TextureImporter']
            sampler = importer['textureSettings']
            assert sampler['filterMode'] == settings.m_FilterMode and sampler['aniso'] == settings.m_Aniso
            assert sampler['mipBias'] == settings.m_MipBias
            assert importer['mipmaps']['enableMipMap'] == 0 and importer['mipmaps']['sRGBTexture'] == texture.m_ColorSpace
            updated = meta
            expected = yaml.safe_load(meta)
            for axis in 'UVW':
                current = getattr(settings, 'm_Wrap' + axis)
                pattern = rb'(?m)^(    wrap' + axis.encode() + rb': )' + str(sampler['wrap' + axis]).encode() + rb'(\r?)$'
                updated, count = re.subn(pattern, lambda m: m[1] + str(current).encode() + m[2], updated)
                assert count == 1
                expected['TextureImporter']['textureSettings']['wrap' + axis] = current
            assert yaml.safe_load(updated) == expected
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(png), previous_meta_sha256=sha(meta), meta_sha256=sha(updated),
                source=apk.provenance(obj), cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()),
                pixels_sha256=row['pixels_sha256'], cached_output=converted, historical_receipt=historical_path,
                format='Existing PNG, complete single mip, TextureImporter layout and GUID retained; current U/V/W wrap settings'))
            replacements.extend(((path, png), (path + '.meta', updated)))
            inputs.pop(path)
            inputs.pop(path + '.meta')
            for config in (f'unity/Assets/Official/World/Map/{map_id}/UI/map{map_id}-ui.json',
                           f'unity/Assets/Game/Resources/Map{map_id}/UI/catalog.json'):
                before = read(ROOT / config)
                value = json.loads(before)
                assert value['commonSpriteAsset']['textureSha256'] == sha(raw)
                pattern = rb'("textureSha256"\s*:\s*")' + sha(raw).encode() + rb'(")'
                after, count = re.subn(pattern, lambda m: m[1] + sha(png).encode() + m[2], before)
                assert count == 1
                value['commonSpriteAsset']['textureSha256'] = sha(png)
                assert json.loads(after) == value
                outputs.append(dict(path=config, previous_sha256=sha(before), sha256=sha(after),
                    changed_fields=['commonSpriteAsset/textureSha256']))
                replacements.append((config, after))
                inputs.pop(config)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    read(Path(__file__).resolve())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        operation='Replace only the three existing Common PNG atlases with complete current RGBA pixels and current U/V/W wrap settings. Preserve all other importer data and GUIDs, and update the corresponding source/runtime catalog texture hashes. No new or unused textures; same PNG/importer format without runtime validation. TMP Sprite asset tables and materials are separate.')
    for path, raw in replacements:
        (ROOT / path).write_bytes(raw)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current Common atlases and sampler settings:', len(outputs), flush=True)


if __name__ == '__main__':
    replace()
