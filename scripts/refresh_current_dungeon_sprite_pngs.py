"""Replace existing single-mip dungeon atlas PNGs through actual current SpriteAtlas references."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess

from PIL import Image
import yaml

from current_native_apk import CurrentNativeApk
from official_apk import ROOT, canonical_bundle_name
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer
from refresh_current_weapon_meshes import documents


RECEIPT = 'assets/reference/current-dungeon-sprite-pngs-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selected = json.loads((work / 'additional-dungeon-sprite-selection.json').read_bytes())['selected']
    histories = {r['path']: r for r in json.loads((work / 'additional-dungeon-sprite-history.json').read_bytes())['selected']}
    png_paths = json.loads((work / 'additional-dungeon-sprite-texture-paths.json').read_bytes())
    all_history = {r['path']: r for r in json.loads((work / 'whole-repository-old-resource-selection.json').read_bytes())['remaining']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, replacements = {}, {}, {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    cache = source.prepared_path / 'native-conversion/all-assets/windows-textures'
    inventory = json.loads(read((cache / 'source-manifest.json').relative_to(ROOT).as_posix()))
    assert inventory['manifest'] == source.version and inventory['completed']
    assert sha(read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())) == inventory['inventory_sha256']
    bank = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in inventory['textures']}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for selected_row in selected:
            path = selected_row['path']
            old, meta = read(path), read(path + '.meta')
            historical = histories[path]
            assert sha(old) == historical['previous_sha256'] and sha(meta) == historical['meta_sha256']
            for row in historical['historical']:
                doc = json.loads(read(row['receipt']))
                assert pointer(doc, row['pointer']) == row['sha256'] == sha(old)
            fields = next(iter(documents(old).values()))['Sprite']
            current, = selected_row['current']
            apk.load(canonical_bundle_name(apk.cabs[current['cab']], apk.index))
            obj = apk.env.get_cab(current['cab']).objects[int(current['path_id'])]
            assert obj.type.name == 'Sprite' and sha(obj.get_raw_data()) == current['object_sha256']
            sprite = obj.read()
            assert sprite.m_Name == fields['m_Name'] == current['name']
            assert list(fields['m_RenderDataKey']) == [current['render_key']]
            atlas = sprite.m_SpriteAtlas.deref() if sprite.m_SpriteAtlas.path_id else None
            rd = dict(atlas.read().m_RenderDataMap)[sprite.m_RenderDataKey] if atlas else sprite.m_RD
            target = rd.texture.deref()
            png, = png_paths[fields['m_RD']['texture']['guid']]
            consumer = dict(path=path, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                atlas=dict(source=apk.provenance(atlas), object_sha256=sha(atlas.get_raw_data())) if atlas else None)
            if png in outputs:
                assert outputs[png]['source'] == apk.provenance(target)
                outputs[png]['consumers'].append(consumer)
                continue
            raw, png_meta = read(png), read(png + '.meta')
            originals = [r for r in all_history[png]['historical'] if r['sha256'] == sha(raw)]
            assert originals, ('Historical PNG snapshot requires recovery', png)
            for record in originals:
                node = pointer(json.loads(read(record['receipt'])), record['pointer'])
                assert (node['sha256'] if isinstance(node, dict) else node) == sha(raw)
            texture = target.read()
            record = bank[(target.assets_file.name.lower(), str(target.path_id))]
            assert sha(target.get_raw_data()) == record['source']['object_sha256']
            assert texture.m_MipCount == len(record['mips']) == 1 and record['native_format'] == 4
            converted, = [r for r in record['outputs'] if r['path'].endswith('.asset')]
            payload = read((cache / converted['path']).relative_to(ROOT).as_posix())
            assert sha(payload) == converted['sha256']
            pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: ([0-9a-f]+)', payload)[1].decode())
            assert len(pixels) == texture.m_Width * texture.m_Height * 4 and sha(pixels) == record['pixels_sha256']
            image = Image.open(io.BytesIO(raw))
            assert image.format == 'PNG' and image.mode == 'RGBA' and image.size == (texture.m_Width, texture.m_Height)
            importer = yaml.safe_load(png_meta)['TextureImporter']
            settings = importer['textureSettings']
            assert importer['mipmaps']['enableMipMap'] == 0 and importer['mipmaps']['sRGBTexture'] == texture.m_ColorSpace
            assert importer['isReadable'] == int(texture.m_IsReadable) and importer['textureShape'] == 1
            assert settings['filterMode'] == texture.m_TextureSettings.m_FilterMode and settings['aniso'] == texture.m_TextureSettings.m_Aniso
            assert struct.pack('<f', float(settings['mipBias'])) == struct.pack('<f', texture.m_TextureSettings.m_MipBias)
            assert all(settings['wrap' + axis] == getattr(texture.m_TextureSettings, 'm_Wrap' + axis) for axis in 'UVW')
            stream = io.BytesIO()
            Image.frombytes('RGBA', image.size, pixels).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(stream, format='PNG')
            after = raw if image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes() == pixels else stream.getvalue()
            assert Image.open(io.BytesIO(after)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes() == pixels
            replacements[png] = after
            outputs[png] = dict(path=png, previous_sha256=sha(raw), sha256=sha(after), meta_sha256=sha(png_meta),
                source=apk.provenance(target), cab=target.assets_file.name, object_sha256=sha(target.get_raw_data()),
                cached_output=converted, pixels_sha256=record['pixels_sha256'], historical=originals, consumers=[consumer],
                format='Same existing RGBA PNG, dimensions, single mip and unchanged TextureImporter bytes/GUID; complete current atlas pixels')
            inputs.pop(png)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for name in ('scripts/refresh_current_dungeon_sprite_pngs.py', 'scripts/current_native_apk.py', 'scripts/refresh_current_existing_sprites.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for path, row in outputs.items():
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=list(outputs.values()),
        operation='Replace only the existing single-mip PNG atlases reached by existing dungeon Sprites, following their actual current SpriteAtlas render-data entries. Use complete verified current decoded pixels, retain PNG/importer formats and GUIDs, and preserve metadata byte-for-byte. No same-format runtime validation or additional unused resource conversion. Sprite payload replacement is handled separately.')
    for path, payload in replacements.items():
        (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated existing dungeon atlas PNGs:', len(outputs), 'same formats and unchanged metadata', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
