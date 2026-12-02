"""Bind existing monster packets whose complete skeleton and atlas-region data are current."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from UnityPy.classes.PPtr import PPtr

from convert_official_skeletons import reader_type, TOOL_ROOT, WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_native_character_geometry import atlas_regions
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/battle-animation/current-monster-skeleton-packets-source-manifest.json'
HISTORY = 'assets/reference/battle-animation/live-monsters-source-manifest.json'
BASE = 'unity/Assets/Official/Combat/NativeMonsters/'


def unpack(raw, magic=b'ZJCSMNST'):
    assert raw[:8] == magic
    version, length = struct.unpack_from('<II', raw, 8)
    assert version == 1 and 0 < length < 64
    manifest = raw[16:16 + length].decode('ascii')
    entity, scale = struct.unpack_from('<if', raw, 16 + length)
    offset, blocks = 24 + length, []
    for _ in range(2):
        size = struct.unpack_from('<I', raw, offset)[0]
        digest = raw[offset + 4:offset + 36]
        compressed_size = struct.unpack_from('<I', raw, offset + 36)[0]
        compressed = raw[offset + 40:offset + 40 + compressed_size]
        assert len(compressed) == compressed_size
        payload = gzip.decompress(compressed)
        assert len(payload) == size and hashlib.sha256(payload).digest() == digest
        blocks.append(json.loads(payload))
        offset += 40 + compressed_size
    assert offset == len(raw), 'Consume the complete installed packet'
    return manifest, entity, scale, blocks


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    Reader, _ = reader_type()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, sources = {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    def record(obj):
        identity = obj.assets_file.name.lower() + ':' + str(obj.path_id)
        value = dict(type=obj.type.name, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
        assert identity not in sources or sources[identity] == value
        sources[identity] = value
        return identity

    def pointer(owner, value):
        obj = PPtr(assetsfile=owner.assets_file, **value).deref()
        record(obj)
        return obj

    historical = json.loads(read(HISTORY))
    inventory_path = BASE + 'inventory.json'
    inventory = json.loads(read(inventory_path))
    assert inventory['manifest'] == historical['manifest']
    wheel = (TOOL_ROOT / 'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel)) == WHEEL_SHA256
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        locations = read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))
        for model in inventory['models']:
            location, = [r for r in locations if r['path'].endswith('/' + model['skeletonName'] + '_SkeletonData.asset')]
            data_obj = apk.asset(location['bundle'], location['path'])
            assert data_obj.type.name == 'MonoBehaviour'
            script = data_obj.read(check_read=False).m_Script.read()
            assert script.m_ClassName == 'SkeletonDataAsset' and script.m_Namespace == 'Spine.Unity'
            data = schemas.read(data_obj)
            data_identity = record(data_obj)
            assert len(data['atlasAssets']) == 1
            binary_obj = pointer(data_obj, data['skeletonJSON'])
            assert binary_obj.type.name == 'TextAsset'
            binary = binary_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            reader = Reader()
            skeleton = reader.convert(binary)
            assert reader.inp.index == len(binary), 'Consume the complete current official skeleton'
            atlas_obj = pointer(data_obj, data['atlasAssets'][0])
            atlas = schemas.read(atlas_obj)
            text_obj = pointer(atlas_obj, atlas['atlasFile'])
            assert text_obj.type.name == 'TextAsset'
            text = text_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            regions = atlas_regions(text.decode('utf-8'))
            path = BASE + model['package']
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw) == historical['outputs'][path]
            assert historical['outputs'][path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
            consumer_manifest, entity, scale, blocks = unpack(raw)
            assert consumer_manifest == inventory['manifest']
            assert entity == model['entityId'] and scale == data['scale'] == model['scale']
            assert blocks == [skeleton, regions], ('Current complete packet data differs', path)
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                entity_id=entity, consumer_manifest=consumer_manifest, original_path=location['path'],
                skeleton_data=dict(identity=data_identity, fields=data),
                skeleton=dict(identity=record(binary_obj), payload_sha256=sha(binary)),
                atlas=dict(identity=record(atlas_obj), fields=atlas, text_identity=record(text_obj), payload_sha256=sha(text)),
                historical=dict(receipt=HISTORY, pointer='/outputs/' + path.replace('~', '~0').replace('/', '~1')),
                format='Retain complete version-1 packet bytes, compressed blocks, local GUID and existing consumer compatibility tag'))
            inputs.pop(path)
        for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
            read(path.relative_to(ROOT).as_posix())
        for path in ('code-manifest.json', 'official-code/global-metadata.dat'):
            read((source.prepared_path / path).relative_to(ROOT).as_posix())
    for path in ('scripts/bind_current_monster_skeleton_packets.py', 'scripts/current_component_schemas.py',
            'scripts/official_unity_schema.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
            'scripts/official_manifest.py', 'scripts/convert_official_skeletons.py', 'scripts/prepare_native_character_geometry.py'):
        read(path)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, sources=sources, schemas=schemas.records,
        operation='Bind only the existing monster packets. Resolve current original SkeletonDataAsset identities from the official catalog, decode every skeleton byte and parse the complete referenced atlas, then compare both full installed packet blocks and native scale. Verify historical installed hashes and complete gzip blocks. Identical contents retain their packet bytes and existing consumer manifest compatibility tag; current actual input provenance is recorded separately here. Renderer, controllers, materials, textures and other catalog fields remain under their own source records. Same contents/format: no runtime validation or unused resource conversion.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Bound complete current existing monster packets:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
