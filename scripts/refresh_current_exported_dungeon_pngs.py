"""Replace existing dungeon PNGs through their recorded original asset paths."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

from PIL import Image

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer


RECEIPT = 'assets/reference/current-exported-dungeon-pngs-source-manifest.json'
HISTORY = 'assets/reference/dungeon-ui/884_156692/daily-dungeon-result-ui-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selected = json.loads((work / 'current-exported-png-selection.json').read_bytes())['selected']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, replacements = {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    historical = json.loads(read(HISTORY))
    source = OfficialSource()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        identity = apk.native_union_identity
        assert sha(read(identity['path'])) == identity['sha256']
        locations = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}
        for row in selected:
            path = row['path']
            assert path.startswith('unity/Assets/Official/Dungeons/884_156692/') and path.endswith('.png')
            assert row['history']['receipt'] == HISTORY
            original = pointer(historical, row['history']['pointer'])
            assert original['path'] == path and original['source'].endswith('.png')
            old, meta = read(path), read(path + '.meta')
            assert sha(old) == original['sha256'] == row['history']['sha256']
            assert sha(meta.replace(b'\r\n', b'\n')) == original['meta_sha256'] or sha(meta) == original['meta_sha256']
            original_path = original['source']
            original_path = original_path if original_path.startswith('Assets/') else 'Assets/' + original_path
            location = locations[original_path]
            assert location == row['location']
            obj = apk.asset(location['bundle'], original_path)
            assert obj.type.name == 'Texture2D' and str(obj.path_id) == row['path_id']
            assert obj.assets_file.name.lower() == row['cab'].lower()
            assert sha(obj.get_raw_data()) == row['object_sha256']
            texture = obj.read()
            assert texture.m_Name == Path(original_path).stem
            assert texture.m_MipCount == 1 and texture.m_ImageCount == 1 and texture.m_TextureDimension == 2
            with Image.open(io.BytesIO(old)) as image:
                assert image.format == 'PNG' and image.mode in ('RGB', 'RGBA')
                assert image.size == (texture.m_Width, texture.m_Height) == tuple(row['previous_size'])
                previous_pixels, mode = image.tobytes(), image.mode
            current = texture.image
            assert current.size == (texture.m_Width, texture.m_Height)
            if mode == 'RGB':
                assert current.convert('RGBA').getchannel('A').getextrema() == (255, 255)
            current = current.convert(mode)
            pixels = current.tobytes()
            stream = io.BytesIO()
            current.save(stream, format='PNG')
            payload = old if previous_pixels == pixels else stream.getvalue()
            with Image.open(io.BytesIO(payload)) as image:
                assert image.format == 'PNG' and image.mode == mode and image.size == current.size
                assert image.tobytes() == pixels
            replacements[path] = payload
            outputs.append(dict(path=path, previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta),
                guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode(),
                original_path=original_path, official_guid=location['guid'], source=apk.provenance(obj),
                cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()),
                width=current.width, height=current.height, mode=mode, mips=1, pixels_sha256=sha(pixels),
                historical=dict(receipt=HISTORY, pointer=row['history']['pointer'], record=original),
                format='Same existing PNG dimensions, channel layout and single native mip; preserve importer bytes and local GUID'))
            inputs.pop(path)
        for path in ('scripts/refresh_current_exported_dungeon_pngs.py', 'scripts/current_native_apk.py',
                'scripts/official_apk.py', 'scripts/official_manifest.py', 'scripts/refresh_current_existing_sprites.py'):
            read(path)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        operation='Replace only existing historically installed dungeon PNGs by exact original asset paths in the pinned current official catalog. Decode the complete current single-mip Texture2D, preserving PNG dimensions/channel format and all importer/GUID bytes. AssetRipper source_guid values are local exported identities; official catalog GUIDs are recorded separately. Identical pixels retain their PNG bytes. No unused assets converted and no same-format runtime validation.')
    for path, payload in replacements.items():
        if sha(payload) != sha((ROOT / path).read_bytes()):
            (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated existing dungeon PNGs:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    refresh(parser.parse_args().work.resolve())
