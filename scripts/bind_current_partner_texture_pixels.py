"""Bind installed partner PNGs to previously extracted complete current pixels.

The current material receipt already captures every native texture reference,
encoded payload hash and full decoded RGBA hash. This pass certifies the actual
installed images, not just their references inside a material record.
"""
from official_source import current_version
import argparse
import json
from pathlib import Path
import subprocess

from PIL import Image

from official_apk import ROOT
from refresh_current_battle_bgm_assets import sha, encode


MATERIALS = 'assets/reference/battle-animation/current-partner-material-records-source-manifest.json'
HISTORY = 'assets/reference/partner-native-battle-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-partner-texture-pixels-source-manifest.json'
PREFIX = 'unity/Assets/Official/Combat/NativePartners/'


def bind(work):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    work.mkdir(parents=True, exist_ok=True)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    proof = json.loads(read(MATERIALS))
    assert proof['manifest'] == current_version() and not proof['pending']
    history = json.loads(read(HISTORY))
    historical = {r['path'] for r in history['installed'] if r['path'].endswith('.png')}
    images = {}
    for row in proof['outputs']:
        if not row['path'].endswith('/materials.json'):
            continue
        raw = read(row['path'])
        assert sha(raw) == row['sha256']
        assert sha(read(row['path'] + '.meta')) == row['meta_sha256']
        for material in json.loads(raw):
            for field in ('textures', 'runtimeTextures'):
                for texture in material[field]:
                    path = PREFIX + texture['file']
                    if path not in historical:
                        continue
                    source = texture['source']
                    assert proof['native_objects'][source]['type'] == 'Texture2D'
                    expected = (texture['width'], texture['height'], texture['rgba_sha256'])
                    if path not in images:
                        payload = read(path)
                        metadata = read(path + '.meta')
                        with Image.open(ROOT / path) as image:
                            assert image.format == 'PNG' and image.mode == 'RGBA', path
                            assert (image.width, image.height, sha(image.tobytes())) == expected, path
                        images[path] = dict(path=path, sha256=sha(payload), meta_sha256=sha(metadata),
                            width=expected[0], height=expected[1], rgba_sha256=expected[2],
                            native_sources=[], consumers=[],
                            format='Existing unchanged RGBA8 PNG; complete decoded current pixels match, original importer and GUID retained')
                    record = images[path]
                    assert (record['width'], record['height'], record['rgba_sha256']) == expected
                    if source not in record['native_sources']:
                        record['native_sources'].append(source)
                    consumer = dict(path=row['path'], field=field, property=texture['property'])
                    if consumer not in record['consumers']:
                        record['consumers'].append(consumer)
    assert images
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed during binding', path)
    for path in images:
        inputs.pop(path)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    result = dict(format=1, manifest=proof['manifest'], apk_sha256=proof['apk_sha256'],
        inputs=inputs, outputs=list(images.values()),
        native_objects={key: proof['native_objects'][key] for row in images.values() for key in row['native_sources']},
        historical_not_referenced=sorted(historical - images.keys()),
        operation='Bind only installed historical partner PNGs currently referenced by fully verified current native material records. Compare every RGBA pixel and dimensions, retain identical file bytes and importer metadata. No new texture conversion, resource expansion or runtime test is needed for this unchanged format. Unreferenced historical images remain outside this receipt.')
    (work / 'current-partner-texture-pixels-plan.json').write_bytes(encode(result))
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Current unchanged partner PNGs:', len(images), 'historical unreferenced:', len(result['historical_not_referenced']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
