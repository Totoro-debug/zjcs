"""Bind only the two installed full creation posters to current official inputs."""
import argparse
import io
import json
import os
from pathlib import Path
import re
import subprocess

from PIL import Image
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/character-creation/poster-textures-source-manifest.json'
RECEIPT = 'assets/reference/character-creation/current-poster-textures-source-manifest.json'


def bind(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    inputs, outputs = {}, []
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))

    def read(path):
        assert path not in dirty, ('Preserve concurrent creation work', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and len(history['outputs']) == 2
    read('scripts/restore_creation_poster_textures.py')
    source = OfficialSource()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        objects = {str(o.path_id): o for o in apk.objects(history['bundle'])}
        for row in history['outputs']:
            path = row['path']
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw) == row['sha256'] and raw.startswith(b'\x89PNG\r\n\x1a\n')
            sprite_obj, texture_obj = objects[str(row['sprite_path_id'])], objects[str(row['texture_path_id'])]
            assert sprite_obj.type.name == 'Sprite' and texture_obj.type.name == 'Texture2D'
            sprite, texture = sprite_obj.read(), texture_obj.read()
            actual_texture = sprite.m_RD.texture.deref()
            assert actual_texture.path_id == texture_obj.path_id and actual_texture.assets_file.name == texture_obj.assets_file.name
            assert sprite.m_Name == texture.m_Name == row['name']
            assert sprite.m_Rect.x == sprite.m_Rect.y == 0
            origin = apk.provenance(texture_obj)
            assert origin['raw_sha256'] == history['source']['raw_sha256']
            assert origin['raw_size'] == history['source']['raw_size']
            pixels = texture.image.convert('RGBA')
            installed = Image.open(io.BytesIO(raw)).convert('RGBA')
            assert pixels.size == installed.size == (round(sprite.m_Rect.width), round(sprite.m_Rect.height))
            assert pixels.tobytes() == installed.tobytes() and texture.m_MipCount == 1
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                guid=re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode(), format_change=False,
                source_binding=dict(sprite=dict(source=apk.provenance(sprite_obj), object_sha256=sha(sprite_obj.get_raw_data())),
                    texture=dict(source=origin, object_sha256=sha(texture_obj.get_raw_data()),
                        encoded_sha256=sha(texture.get_image_data()), rgba_sha256=sha(pixels.tobytes()),
                        dimensions=list(pixels.size), mip_count=texture.m_MipCount)),
                historical=dict(receipt=HISTORY, original=row,
                    identical_complete_bundle_sha256=history['source']['raw_sha256'])))
            inputs.pop(path)
            print('Bound current full creation poster:', row['name'], flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_source.py',
                 'scripts/official_apk.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs,
        operation='Bind only the installed full male/female creation poster PNGs. Authenticate their historical output hashes, native Sprite/Texture2D IDs and the identical complete current source bundle, including external texture streams. Decode each full original standalone texture and require identical installed RGBA pixels and logical Sprite dimensions. Preserve PNG bytes, importers, GUIDs, original fractional tight bounds, layout and animation. Current provenance is recorded separately from the historical uncropping conversion. Same complete input and format: no runtime validation, resampling, padding, unused conversion or old payload backups.')))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
