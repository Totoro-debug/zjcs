"""Bind existing partner skeleton packets and their complete source sidecars."""
import argparse
import json
from pathlib import Path
import subprocess

from UnityPy.classes.PPtr import PPtr

from bind_current_monster_skeleton_packets import unpack
from convert_official_skeletons import reader_type, TOOL_ROOT, WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_native_character_geometry import atlas_regions
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/battle-animation/current-partner-skeleton-packets-source-manifest.json'
HISTORY = 'assets/reference/partner-native-battle-source-manifest.json'
BASE = 'unity/Assets/Official/Combat/NativePartners/'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    Reader, _ = reader_type()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, native = {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    historical = json.loads(read(HISTORY))
    installed = {r['path']: (i, r) for i, r in enumerate(historical['installed'])}
    inventory = json.loads(read(BASE + 'catalog.json'))
    assert inventory['manifest'] == historical['manifest']
    wheel = (TOOL_ROOT / 'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel)) == WHEEL_SHA256
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        locations = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}

        def record(obj):
            identity = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            value = dict(type=obj.type.name, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            assert identity not in native or native[identity] == value
            native[identity] = value
            return identity

        def pointer(owner, value):
            obj = PPtr(assetsfile=owner.assets_file, **value).deref()
            record(obj)
            return obj

        for fighter in inventory['fighters']:
            for model in [fighter, *fighter['parts']]:
                loader = model['textureLoader']['path']
                suffix = '_TextureLoader_' + model['textureLoader']['resolution'] + '.asset'
                assert loader.endswith(suffix)
                original_path = loader.removesuffix(suffix) + '_SkeletonData.asset'
                location = locations[original_path]
                obj = apk.asset(location['bundle'], original_path)
                assert obj.type.name == 'MonoBehaviour'
                script = obj.read(check_read=False).m_Script.read()
                assert script.m_ClassName == 'SkeletonDataAsset' and script.m_Namespace == 'Spine.Unity'
                data = schemas.read(obj)
                assert len(data['atlasAssets']) == 1
                binary_obj = pointer(obj, data['skeletonJSON'])
                binary = binary_obj.read().m_Script.encode('utf-8', 'surrogateescape')
                reader = Reader()
                skeleton = reader.convert(binary)
                assert reader.inp.index == len(binary)
                atlas_obj = pointer(obj, data['atlasAssets'][0])
                atlas = schemas.read(atlas_obj)
                text_obj = pointer(atlas_obj, atlas['atlasFile'])
                text = text_obj.read().m_Script.encode('utf-8', 'surrogateescape')
                regions = atlas_regions(text.decode('utf-8'))
                paths = {key: BASE + model[key] for key in ('package', 'skeleton', 'binary', 'atlas', 'regions')}
                payloads = {key: read(path) for key, path in paths.items()}
                consumer_manifest, identity, scale, blocks = unpack(payloads['package'], b'ZJCSPNBT')
                assert consumer_manifest == inventory['manifest']
                assert identity == model['npcId'] and scale == data['scale'] == model['scale']
                assert blocks == [skeleton, regions]
                assert json.loads(payloads['skeleton']) == skeleton and json.loads(payloads['regions']) == regions
                assert payloads['binary'] == binary
                assert payloads['atlas'].replace(b'\r\n', b'\n') == text.replace(b'\r\n', b'\n')
                binding = dict(skeleton_data=dict(identity=record(obj), fields=data),
                    skeleton=dict(identity=record(binary_obj), payload_sha256=sha(binary)),
                    atlas=dict(identity=record(atlas_obj), fields=atlas, text_identity=record(text_obj), payload_sha256=sha(text)))
                for kind, path in paths.items():
                    raw, meta = payloads[kind], read(path + '.meta')
                    index, prior = installed[path]
                    assert prior['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
                    assert prior['meta_sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n')))
                    outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                        kind=kind, npc_id=identity, consumer_manifest=consumer_manifest, original_path=original_path,
                        binding=binding, historical=dict(receipt=HISTORY, pointer='/installed/' + str(index)),
                        format='Complete existing packet/raw binary/atlas text/JSON contents retained, with existing local GUID and consumer compatibility tag'))
                    inputs.pop(path)
        for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
            read(path.relative_to(ROOT).as_posix())
        for path in ('code-manifest.json', 'official-code/global-metadata.dat'):
            read((source.prepared_path / path).relative_to(ROOT).as_posix())
    for path in ('scripts/bind_current_partner_skeleton_packets.py', 'scripts/bind_current_monster_skeleton_packets.py',
            'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/official_manifest.py', 'scripts/convert_official_skeletons.py',
            'scripts/prepare_native_character_geometry.py'):
        # The shared parser adds an optional header argument for this packet
        # family; no installed packet or default monster parsing changes.
        if path == 'scripts/bind_current_monster_skeleton_packets.py':
            inputs[path] = sha((ROOT / path).read_bytes())
        else:
            read(path)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, sources=native, schemas=schemas.records,
        operation='Bind only existing partner packets and their installed raw skeleton, atlas text and decoded JSON sidecars. Resolve exact current SkeletonDataAsset paths through the recorded original loader paths; decode all skeleton bytes, parse full atlas regions and compare the complete existing packet blocks and native scale. Retain identical bytes, local GUIDs and consumer compatibility tags, recording actual current official provenance separately. Other inventory fields, renderer/controller/material/texture data remain under their own records. Same contents and formats: no runtime validation or conversion of unused assets.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Bound complete existing partner skeleton resources:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
