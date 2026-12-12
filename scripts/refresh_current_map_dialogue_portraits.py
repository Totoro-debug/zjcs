"""Refresh existing map dialogue portrait PNGs through current native face proxies."""
from official_source import current_version
import argparse
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import subprocess

from PIL import Image
import yaml

from official_apk import ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_minimap_prefab_graphs import sha
from prepare_unity_map10_dialog_assets import extract_portrait
from refresh_current_streaming_ui_sprites import same_layout


RECEIPT = 'assets/reference/official-map/current-map11-map12-dialogue-portraits-source-manifest.json'


def float32_equal(a, b):
    return a == b or struct.pack('<f', a) == struct.pack('<f', b)


def portrait_format(before, after):
    """rightResource already belongs to the installed expression schema."""
    if isinstance(before, dict) and isinstance(after, dict):
        before, after = dict(before), dict(after)
        if before.keys() != after.keys():
            assert before.keys() ^ after.keys() <= {'rightResource'}
            assert {'type', 'resource', 'position', 'nativeSize'} <= before.keys() & after.keys()
            before.setdefault('rightResource', '')
            after.setdefault('rightResource', '')
        assert before.keys() == after.keys()
        for key in before:
            portrait_format(before[key], after[key])
    elif isinstance(before, list):
        assert isinstance(after, list) and len(before) == len(after)
        for a, b in zip(before, after):
            portrait_format(a, b)
    else:
        same_layout(before, after)


def refresh(work, install):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, configs, writes = {}, [], [], {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version == current_version()
    runtime_contract = read('unity/Assets/Game/Runtime/Presentation/World/OfficialMap10RuntimeData.cs')
    runtime_view = read('unity/Assets/Game/Runtime/Presentation/World/OfficialMap10DialoguePortraitView.cs')
    assert b'public string rightResource;' in runtime_contract
    assert b'onRight && !string.IsNullOrEmpty(expression.rightResource)' in runtime_view
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    native_portraits = {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        embedded = read_asset_manifest(apk.archive.read(f'assets/yoo/DefaultPackage/PackageManifest_DefaultPackage_{source.apk_version}.v3.bytes'))
        current = read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))
        routes = {r['path']: r for r in embedded if r['bundle'] in apk.index}
        routes.update({r['path']: r for r in current})
        by_guid = {r['guid'].lower(): r for r in routes.values() if r['guid']}
        images = {}
        for map_id in (11, 12):
            prefix = f'unity/Assets/Official/World/Map/{map_id}/Resources/Map{map_id}/'
            history_path = f'assets/reference/official-map/map{map_id}-dialogue-source-manifest.json'
            history = json.loads(read(history_path))
            existing = {r['path']: r['sha256'] for r in history['outputs']}
            config_path = prefix + 'dialogue-portraits.json'
            config_raw, config_meta = read(config_path), read(config_path + '.meta')
            config = json.loads(config_raw)
            assert existing[config_path] in (sha(config_raw), sha(config_raw.replace(b'\r\n', b'\n')))
            original = deepcopy(config)
            selected, covered = {p for p in existing if p.endswith('.png')}, set()

            def sprite(asset_guid, output_name):
                path = prefix + 'Dialogue/' + output_name + '.png'
                dependency = None
                if path not in selected:
                    assert output_name.endswith('_right')
                    template = prefix + 'Dialogue/' + output_name[:-6] + '.png'
                    assert template in selected, ('Only right-face dependencies of existing expressions may be added', path)
                    assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
                    dependency = dict(template=template + '.meta', reason='Current right-side Sprite proxy for an already installed expression; existing runtime rightResource field')
                route = by_guid[asset_guid.lower()]
                key = route['path']
                if key not in images:
                    obj, = [pointer.deref() for path, pointer in apk.container(route['bundle'])
                        if path.lower() == route['path'].lower() and pointer.type.name == 'Sprite']
                    value = obj.read()
                    atlas = value.m_SpriteAtlas.deref() if value.m_SpriteAtlas.path_id else None
                    packed = dict(atlas.read().m_RenderDataMap)[value.m_RenderDataKey] if atlas else value.m_RD
                    assert not ((packed.settingsRaw >> 2) & 15) and not packed.alphaTexture.path_id, 'Sprite packing format changed'
                    texture = packed.texture.deref()
                    image = value.image.convert('RGBA')
                    width, height = value.m_Rect.width, value.m_Rect.height
                    assert width > 0 and height > 0 and int(width) == width and int(height) == height
                    size = int(width), int(height)
                    offset = packed.textureRectOffset
                    x, y = round(offset.x), round(offset.y)
                    assert x >= 0 and y >= 0 and x + image.width <= size[0] and y + image.height <= size[1]
                    if image.size != size:
                        padded = Image.new('RGBA', size, (0, 0, 0, 0))
                        padded.alpha_composite(image, (x, y))
                        image = padded
                    images[key] = dict(image=image, width=size[0], height=size[1],
                        pivot=[value.m_Pivot.x, value.m_Pivot.y], ppu=value.m_PixelsToUnits,
                        source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                        sources=[dict(source=apk.provenance(o), object_sha256=sha(o.get_raw_data())) for o in (obj, atlas, texture) if o is not None])
                native = images[key]
                if dependency:
                    raw, meta = None, read(dependency['template'])
                    identity = sha(('zjcs-current-dialogue-face:' + path).encode())[:32]
                    meta, count = re.subn(rb'(?m)^guid: [a-f0-9]{32}', b'guid: ' + identity.encode(), meta)
                    assert count == 1
                    writes[path + '.meta'] = meta
                else:
                    raw, meta = read(path), read(path + '.meta')
                    assert sha(raw) == existing[path]
                image = native['image']
                same_pixels = False
                if raw is not None:
                    with Image.open(BytesIO(raw)) as previous:
                        assert previous.format == 'PNG' and previous.mode == image.mode == 'RGBA'
                        assert previous.size == image.size, ('Existing portrait bounds changed', path)
                        same_pixels = previous.tobytes() == image.tobytes()
                importer = yaml.safe_load(meta)['TextureImporter']
                assert importer['spriteMode'] == 1 and importer['textureType'] == 8
                assert all(float32_equal(importer['spritePivot'][k], v) for k, v in zip('xy', native['pivot']))
                assert float32_equal(importer['spritePixelsToUnits'], native['ppu'])
                assert max(image.size) <= importer['maxTextureSize']
                buffer = BytesIO()
                image.save(buffer, format='PNG', optimize=False, compress_level=9)
                payload = raw if same_pixels else buffer.getvalue()
                if path not in covered:
                    outputs.append(dict(path=path, previous_sha256=sha(raw) if raw is not None else None,
                        sha256=sha(payload), meta_sha256=sha(meta), required_dependency=dependency,
                        width=image.width, height=image.height, mode=image.mode, pixels_sha256=sha(image.tobytes()),
                        proxy_guid=asset_guid.lower(), official_asset=route['path'],
                        **{k: v for k, v in native.items() if k not in ('image', 'width', 'height')},
                        historical=dict(receipt=history_path, sha256=existing.get(path)),
                        format='Existing padded RGBA PNG dimensions, Sprite pivot, pixels-per-unit, path, importer and GUID retained; current native Sprite/atlas/texture pixels'))
                    covered.add(path)
                    inputs.pop(path, None)
                    if payload != raw:
                        writes[path] = payload
                info = dict(path=path, resource=f'Map{map_id}/Dialogue/' + output_name,
                    sha256=sha(payload), width=image.width, height=image.height, pivot=native['pivot'], pixelsPerUnit=native['ppu'])
                return info, dict(source=native['source'], object_sha256=native['object_sha256'], proxy_guid=asset_guid.lower())

            layouts = []
            for portrait in config['portraits']:
                class_id = portrait['portraitPath'].removeprefix('UI/Portrait/Npc_Portrait_')
                faces = {r['type'] for r in portrait['face']['expressions']}
                faces.update(portrait['face'].get('ignoredExpressions', []))
                layout, proof, _ = extract_portrait(apk, schemas, class_id, faces, {}, sprite,
                    preserve_unknown_faces=map_id == 12, region_code=0 if map_id == 12 else None)
                portrait_format(portrait, layout)
                layouts.append(layout)
                native_portraits[f'{map_id}:{class_id}'] = proof
                print('Bound current dialogue portrait:', map_id, class_id, 'sprites', len(covered), flush=True)
            assert selected <= covered, ('Unmatched existing dialogue PNGs', selected - covered)
            config['portraits'] = layouts
            portrait_format(original, config)
            payload = config_raw
            if config != original:
                payload = (json.dumps(config, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
                if b'\r\n' in config_raw:
                    payload = payload.replace(b'\n', b'\r\n')
                writes[config_path] = payload
            configs.append(dict(installed_path=config_path, previous_sha256=sha(config_raw), installed_sha256=sha(payload),
                meta_sha256=sha(config_meta), field='portraits',
                scope='Existing portrait selection, actual current Main/Face rect layout, flip policy, expression offsets and native sizes; story source, speaker style, voice-over IDs and other fields retain independent provenance'))
            inputs.pop(config_path)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('refresh_current_map_dialogue_portraits.py', 'prepare_unity_map10_dialog_assets.py', 'current_component_schemas.py',
                 'official_unity_schema.py', 'current_native_apk.py', 'official_apk.py', 'official_manifest.py', 'refresh_current_streaming_ui_sprites.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs + configs:
        path = row.get('path', row.get('installed_path'))
        if row['previous_sha256'] is None:
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        else:
            assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
            assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        partial_consumers=configs, native_portraits=native_portraits, schemas=schemas.records,
        operation='Replace only existing Map11/Map12 dialogue portrait images and synchronize their existing portrait layout projections through actual current PortraitFace asset GUIDs. Preserve existing PNG/JSON formats, portrait/expression selection and importer identities. Add only right-side Sprite dependencies of existing expressions through the already declared/consumed rightResource field. No unused portraits or expressions are extracted. Same formats require no runtime validation. Other story/UI data keeps independent source ownership.')
    for path, payload in writes.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    encoded = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode()
    (work / 'map-dialogue-portraits-plan.json').write_bytes(encoded)
    if install:
        for path, payload in writes.items():
            assert (work / 'staged' / path).read_bytes() == payload
            (ROOT / path).write_bytes(payload)
        (ROOT / RECEIPT).write_bytes(encoded)
    print('Current dialogue PNGs:', len(outputs), 'changed files:', len(writes), 'installed:', install, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    refresh(args.work.resolve(), args.install)
