"""Bind existing target Sprite carriers to unchanged current geometry and logical pixels."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from PIL import Image


RECEIPT = 'assets/reference/official-map/current-map12-target-sprite-carriers-source-manifest.json'
HISTORY = 'assets/reference/official-map/map12-team-target-sprites-source-manifest.json'
PREFABS = 'assets/reference/official-map/map12-team-target-prefabs-source-manifest.json'
NATIVE = 'unity/Assets/Official/World/Map/12/Source/native-team-ui-prefabs.json'
GEOMETRY = 'unity/Assets/Official/World/Map/12/Source/team-target-sprite-geometry.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    source = OfficialSource()
    target = ROOT / RECEIPT
    assert not target.exists(), target
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def existing(name, expected=None):
        assert name not in dirty, name
        raw = (ROOT / name).read_bytes()
        if expected is not None:
            assert expected in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), name
        inputs[name] = sha(raw)
        return raw

    history = json.loads(existing(HISTORY))
    prefabs = json.loads(existing(PREFABS))
    for row in history['inputs'] + history['adapters']:
        existing(row['path'], row['sha256'])
    native_input, = [r for r in prefabs['inputs'] if r['path'] == NATIVE]
    native = json.loads(existing(NATIVE, native_input['sha256']))
    geometry = json.loads(existing(GEOMETRY))
    references = {r['identity']: r for r in native['externalReferences']}
    installed = {r['path']: r['sha256'] for r in history['outputs']}
    outputs, originals, bundles, pending = [], [], {}, []
    cache = source.prepared_path / 'native-conversion'
    inventory = json.loads(existing((cache / 'source-manifest.json').relative_to(ROOT).as_posix()))
    available = {r['name']: r for r in inventory['inputs'] if r.get('package') == 'DefaultPackage'}
    with CurrentNativeApk(cache, source.version) as apk:
        for row in geometry['sprites']:
            original = references[row['identity']]
            previous = original['source']
            bundle = previous['bundle']
            current = available[bundle]
            apk.load(bundle)
            obj, = [o for o in apk.objects(bundle) if str(o.path_id) == previous['path_id']]
            assert obj.type.name == 'Sprite'
            if sha(obj.get_raw_data()) != original['payload_sha256']:
                pending.append(dict(path='unity/' + row['path'], reason='Current native Sprite payload differs; inspect before replacement'))
                continue
            sprite = obj.read()
            assert sprite.m_Name == row['name']
            image = sprite.image
            png_path = 'unity/' + row['texturePath']
            png_raw = existing(png_path)
            with Image.open(ROOT / png_path) as png:
                if not (png.mode == image.mode and png.size == image.size and png.tobytes() == image.tobytes()):
                    pending.append(dict(path='unity/' + row['path'], reason='Current logical pixels differ; replace dependency separately'))
                    continue
            png_meta = existing(png_path + '.meta')
            # Sprite geometry/fields are byte-identical; independently resolve
            # the current atlas and compare the complete logical PNG pixels.
            originals.append(dict(path='unity/' + row['path'], source=apk.provenance(obj),
                object_sha256=sha(obj.get_raw_data()), historical_reference=original,
                texture=dict(path=png_path, sha256=sha(png_raw), meta_sha256=sha(png_meta),
                    pixels_sha256=sha(image.tobytes()), mode=image.mode, width=image.width, height=image.height)))
            bundles[bundle] = dict(bundle_hash=current['hash'], raw_sha256=current['raw_sha256'],
                identical_historical_bundle=current['raw_sha256'] == previous.get('bundle_sha256', previous.get('raw_sha256')))
            name = 'unity/' + row['path']
            raw, meta = existing(name, installed[name]), existing(name + '.meta', installed[name + '.meta'])
            outputs.append(dict(path=name, sha256=sha(raw), meta_sha256=sha(meta),
                format='Historical Unity-generated Sprite carrier, geometry, UV, logical texture and metadata retained'))
    assert outputs and len(outputs) + len(pending) == 10 and len({r['path'] for r in outputs}) == len(outputs)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/bind_current_map12_target_sprite_carriers.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=inputs, bundles=bundles, original_objects=originals, outputs=outputs, pending=pending,
        operation='Bind only existing Map12 target Sprite carriers with byte-identical current native Sprite objects and identical complete logical PNG pixels resolved through current atlas references. Geometry inputs, original generator/templates, installed carrier payloads and metadata still match their historical receipt. Preserve identical assets and formats without runtime validation or unused resource conversion. Pending outputs, target prefabs, fonts, code and the whole Team UI module are not certified.')
    assert not target.exists(), target
    target.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound existing target Sprite carriers:', len(outputs), flush=True)


if __name__ == '__main__':
    bind()
