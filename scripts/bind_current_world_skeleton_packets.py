"""Bind installed world skeleton packets to complete identical current native data."""
import argparse
import gzip
import json
import os
from pathlib import Path
import struct
import subprocess

from convert_official_skeletons import reader_type, TOOL_ROOT, WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from prepare_native_character_geometry import atlas_regions
from refresh_current_home_tip_source_objects import encode, sha
from stage_current_npc_skeleton_data import schema_inputs
from UnityPy.classes.PPtr import PPtr

HISTORY = 'assets/reference/official-map/map15-current-ground-source-manifest.json'
BASE = 'unity/Assets/Official/World/Map/15/NativeCurrent/'
RECEIPT = 'assets/reference/official-map/current-map15-skeleton-packets-source-manifest.json'


def unpack(raw):
    assert raw[:8] == b'ZJCSWRLD'
    offset = 8

    def integer():
        nonlocal offset
        assert offset + 4 <= len(raw)
        value, = struct.unpack_from('<I', raw, offset)
        offset += 4
        return value

    def string():
        nonlocal offset
        size = integer()
        assert 0 < size <= len(raw) - offset
        value = raw[offset:offset + size].decode('utf-8')
        offset += size
        return value

    assert integer() == 1
    manifest, name = string(), string()
    assert offset + 4 <= len(raw)
    scale, = struct.unpack_from('<f', raw, offset)
    offset += 4
    blocks, hashes = [], []
    for _ in range(2):
        size = integer()
        assert offset + 32 <= len(raw)
        digest = raw[offset:offset + 32].hex()
        offset += 32
        packed_size = integer()
        assert 0 < packed_size <= len(raw) - offset
        payload = gzip.decompress(raw[offset:offset + packed_size])
        offset += packed_size
        assert len(payload) == size and sha(payload) == digest
        blocks.append(json.loads(payload))
        hashes.append(digest)
    assert offset == len(raw), 'Consume the entire installed world packet'
    return manifest, name, scale, blocks, hashes


def bind(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source, schemas = OfficialSource(), CurrentSchemas()
    Reader, _ = reader_type()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent skeleton input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['mapClassId'] == 15 and len(history['skeletons']) == 4
    wheel = (TOOL_ROOT / 'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel)) == WHEEL_SHA256
    for row in schema_inputs(source):
        assert sha(read(row['path'])) == row['sha256']
    outputs, pending, native = [], [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        bundles = {}

        def record(obj):
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            native[key] = dict(type=obj.type.name, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            return key

        def pointer(owner, value):
            obj = PPtr(**value, assetsfile=owner.assets_file).deref()
            record(obj)
            return obj

        for index, old in enumerate(history['skeletons']):
            path = BASE + str(Path(old['output']).with_suffix('.bytes')).replace('\\', '/')
            raw, metadata = read(path), read(path + '.meta')
            assert sha(raw) == history['outputs'][path]
            assert sha(metadata) == history['outputs'][path + '.meta']
            manifest, name, scale, blocks, hashes = unpack(raw)
            assert manifest == history['manifest'] and name == old['fields']['m_Name'] and scale == old['fields']['scale']
            origin = old['source']
            if origin['bundle'] not in bundles:
                bundles[origin['bundle']] = {str(o.path_id): o for o in apk.objects(origin['bundle'])}
            obj = bundles[origin['bundle']][origin['path_id']]
            assert obj.type.name == 'MonoBehaviour'
            script = obj.read(check_read=False).m_Script.read()
            assert (script.m_Namespace, script.m_ClassName) == ('Spine.Unity', 'SkeletonDataAsset')
            fields = schemas.read(obj)
            assert fields['m_Name'] == name and fields['scale'] == scale
            assert len(fields['atlasAssets']) == 1
            assert not any(fields[k] for k in ('skeletonDataModifiers', 'fromAnimation', 'toAnimation', 'duration', 'zSlots'))
            binary_obj = pointer(obj, fields['skeletonJSON'])
            assert binary_obj.type.name == 'TextAsset'
            binary = binary_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            if binary.lstrip().startswith(b'{'):
                skeleton = json.loads(binary)
            else:
                reader = Reader()
                skeleton = reader.convert(binary)
                assert reader.inp.index == len(binary), 'Consume the entire current skeleton'
            atlas = pointer(obj, fields['atlasAssets'][0])
            atlas_fields = schemas.read(atlas)
            text_obj = pointer(atlas, atlas_fields['atlasFile'])
            assert text_obj.type.name == 'TextAsset' and len(atlas_fields['materials']) == 1
            text = text_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            regions = atlas_regions(text.decode('utf-8-sig'))
            if blocks != [skeleton, regions]:
                pending.append(dict(path=path, reason='Complete current skeleton or atlas regions differ'))
                inputs.pop(path)
                continue
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(metadata),
                consumer_manifest=manifest, name=name, scale=scale, decompressed_sha256=hashes,
                source_binding=dict(skeleton_data=dict(identity=record(obj), fields=fields),
                    skeleton=dict(identity=record(binary_obj), payload_sha256=sha(binary)),
                    atlas=dict(identity=record(atlas), fields=atlas_fields,
                        text_identity=record(text_obj), payload_sha256=sha(text))),
                historical=dict(receipt=HISTORY, skeleton_pointer='/skeletons/' + str(index)),
                format_change=False))
            inputs.pop(path)
            print('Bound complete current world skeleton:', name, flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for helper in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                   'scripts/official_apk.py', 'scripts/official_unity_schema.py', 'scripts/convert_official_skeletons.py',
                   'scripts/prepare_native_character_geometry.py', 'scripts/stage_current_npc_skeleton_data.py',
                   'scripts/refresh_current_home_tip_source_objects.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(helper)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, sources=native, schemas=schemas.records,
        operation='Bind only installed Map15 world skeleton packets whose complete skeleton and atlas-region blocks equal the actual current native data. Resolve historical recorded SkeletonDataAsset identities, verify scale/name and supported settings, consume every skeleton and packet byte, and compare complete decompressed blocks. Retain identical packet bytes, GUIDs and the existing reader compatibility tag; record current official provenance here. Renderer, controller, texture, material and adapter assets retain their separate sources. Same contents and format: no runtime validation, unused conversion or old payload backups.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Current world skeleton packets:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
