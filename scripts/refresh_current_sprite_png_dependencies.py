"""Replace existing, unsplit single-mip Sprite PNG dependencies in their own format."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

import yaml

from official_apk import ROOT, canonical_bundle_name
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from refresh_current_weapon_meshes import documents
from PIL import Image


BASE = 'assets/reference/current-existing-sprites-source-manifest.json'
RECEIPT = 'assets/reference/current-sprite-png-dependencies-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(selection, work):
    source = OfficialSource()
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve()) and work.is_dir()
    destination = ROOT / RECEIPT
    assert not destination.exists()
    inputs = {}

    def read(path):
        raw = path.read_bytes()
        inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
        return json.loads(raw)

    base = read(ROOT / BASE)
    assert base['manifest'] == source.version
    cache = source.prepared_path / 'native-conversion'
    native = read(cache / 'source-manifest.json')
    inventory = read(cache / 'all-assets/inventory.json')
    converted = cache / 'all-assets/windows-textures'
    conversion = read(converted / 'source-manifest.json')
    assert native['manifest'] == inventory['manifest'] == conversion['manifest'] == source.version
    assert native['apk_sha256'] == source.apk_sha256 and conversion['completed']
    assert inventory['input_manifest_sha256'] == inputs[(cache / 'source-manifest.json').relative_to(ROOT).as_posix()]
    assert conversion['inventory_sha256'] == inputs[(cache / 'all-assets/inventory.json').relative_to(ROOT).as_posix()]
    bank = {(r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in conversion['textures']}
    grouped = defaultdict(list)
    for row in json.loads(selection.read_bytes()):
        grouped[row['old_path']].append(row)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    outputs, pngs, pending = [], [], []
    with CurrentNativeApk(cache, source.version) as apk:
        for name, rows in sorted(grouped.items()):
            assert name.endswith('.png') and name.startswith('unity/Assets/')
            if len(rows) != 1:
                pending.append(dict(path=name, reason='Current consumers split this formerly shared texture', consumers=rows))
                continue
            row, = rows
            if row['current_mips'] != 1 or row['current_size'] != row['old_size']:
                pending.append(dict(path=name, reason='Mip topology or dimensions require separate adaptation', consumer=row))
                continue
            assert name not in dirty and name + '.meta' not in dirty
            path = ROOT / name
            old, meta = path.read_bytes(), Path(str(path) + '.meta').read_bytes()
            assert sha(old) == base['inputs'][name] and sha(meta) == base['inputs'][name + '.meta'], name
            with Image.open(io.BytesIO(old)) as image:
                assert image.format == 'PNG' and image.mode == 'RGBA'
                size, pixels = image.size, image.tobytes()
            identity = tuple(row['current_identity'])
            apk.load(canonical_bundle_name(apk.cabs[identity[0]], apk.index))
            obj = apk.env.get_cab(identity[0]).objects[int(identity[1])]
            assert obj.type.name == 'Texture2D'
            texture = obj.read()
            assert texture.m_MipCount == 1 and not texture.m_MipsStripped
            assert texture.m_ImageCount == 1 and texture.m_TextureDimension == 2
            record = bank[identity]
            assert sha(obj.get_raw_data()) == record['source']['object_sha256']
            output, = [r for r in record['outputs'] if r['path'].endswith('.asset')]
            raw = (converted / output['path']).read_bytes()
            assert sha(raw) == output['sha256']
            data = next(iter(documents(raw).values()))['Texture2D']
            assert int(data['m_TextureFormat']) == 4
            rgba = bytes.fromhex(data['_typelessdata'])
            assert len(rgba) == size[0] * size[1] * 4
            image = Image.frombytes('RGBA', size, rgba).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            assert image.size == size
            stream = io.BytesIO()
            image.save(stream, format='PNG')
            payload = old if image.tobytes() == pixels else stream.getvalue()
            importer = yaml.safe_load(meta)['TextureImporter']
            assert importer['mipmaps']['enableMipMap'] == 0
            replacements = dict(filterMode=texture.m_TextureSettings.m_FilterMode,
                aniso=texture.m_TextureSettings.m_Aniso, mipBias=texture.m_TextureSettings.m_MipBias,
                wrapU=texture.m_TextureSettings.m_WrapU, wrapV=texture.m_TextureSettings.m_WrapV,
                wrapW=texture.m_TextureSettings.m_WrapW, sRGBTexture=texture.m_ColorSpace)
            metadata = meta
            sampler_changes = {}
            for key, value in replacements.items():
                before = importer['mipmaps']['sRGBTexture'] if key == 'sRGBTexture' else importer['textureSettings'][key]
                if before == value:
                    continue
                pattern = rb'(?m)^(    ' + key.encode() + rb': )[^\r\n]+'
                metadata, count = re.subn(pattern, lambda match: match[1] + str(value).encode(), metadata)
                assert count == 1, (name, key)
                sampler_changes[key] = dict(before=before, after=value)
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1] == re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1]
            for target, previous, installed in ((name, old, payload), (name + '.meta', meta, metadata)):
                staged = work / 'staged' / target
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(installed)
                outputs.append(dict(path=target, previous_sha256=sha(previous), sha256=sha(installed)))
            pngs.append(dict(path=name, previous_sha256=sha(old), sha256=sha(payload),
                previous_meta_sha256=sha(meta), meta_sha256=sha(metadata), source=apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), cached_output=output,
                pixels_sha256=sha(image.tobytes()), width=size[0], height=size[1], mode='RGBA',
                mip_count=1, sampler_changes=sampler_changes, sprite_consumers=row['users'],
                format='Existing PNG RGBA8 dimensions, channels, mip topology, GUID and importer structure retained'))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256'], row['path']
    for row in outputs:
        if row['previous_sha256'] != row['sha256']:
            path = ROOT / row['path']
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes((work / 'staged' / row['path']).read_bytes())
            temporary.replace(path)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/refresh_current_sprite_png_dependencies.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=inputs, outputs=outputs, textures=pngs, pending=pending,
        operation='Replace only existing PNG dependencies with the verified current complete single mip. Preserve PNG dimensions, RGBA8 channels, file paths, GUIDs and importer structure; synchronize actual current sampler values. Shared textures which split between current consumers, dimension changes and multiple mip levels remain separate. Keep identical PNG bytes. Same-format direct replacement without runtime validation; no unused textures converted.')
    destination.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Installed current Sprite PNG dependencies:', len(pngs), 'pixel payloads changed',
        sum(r['previous_sha256'] != r['sha256'] for r in pngs), 'pending textures', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', required=True, type=Path)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    refresh(args.selection, args.work)
