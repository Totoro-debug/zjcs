"""Bind existing partner-detail packets with complete, unsplit current skeleton contents."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes.PPtr import PPtr

from bind_current_monster_skeleton_packets import unpack
from convert_official_skeletons import reader_type, TOOL_ROOT, WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_native_character_geometry import atlas_regions
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/current-partner-detail-skeleton-packets-source-manifest.json'
HISTORY = 'assets/reference/partner-detail-actor-native-source-manifest.json'
DATA = 'unity/Assets/Official/Partners/Resources/PartnerDetailActors/ActorData/'
PACKETS = 'unity/Assets/Official/Partners/UI/DetailActors/ActorData/'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    Reader, _ = reader_type()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, sources, pending, bundles = {}, [], {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    historical = json.loads(read(HISTORY))
    data = historical['actor_data']
    guid_index = {}
    for path in (ROOT / DATA).glob('*.asset.meta'):
        raw = path.read_bytes()
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()
        assert guid not in guid_index
        guid_index[guid] = path.with_suffix('').relative_to(ROOT).as_posix()
    wheel = (TOOL_ROOT / 'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel)) == WHEEL_SHA256
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']

        def record(obj):
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            value = dict(type=obj.type.name, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            assert key not in sources or sources[key] == value
            sources[key] = value
            return key

        def pointer(owner, value):
            obj = PPtr(assetsfile=owner.assets_file, **value).deref()
            record(obj)
            return obj

        for index, actor in enumerate(data['actors']):
            if actor['splitSource']:
                pending.append(dict(actor=index, npc_id=actor['npcId'], reason='Resolve and consume every current split-animation input separately'))
                continue
            binding = historical['native_actor_assets'][actor['source']]
            if binding['guid'] not in guid_index:
                pending.append(dict(actor=index, npc_id=actor['npcId'],
                    reason='Historical wrapper has moved or retired; resolve its current installed binding separately'))
                continue
            wrapper_path = guid_index[binding['guid']]
            wrapper_raw, wrapper_meta = read(wrapper_path), read(wrapper_path + '.meta')
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', wrapper_meta)[1].decode() == binding['guid']
            wrapper = documents(wrapper_raw.decode().replace('\r\n', '\n'))[11400000]['MonoBehaviour']
            assert wrapper['npcId'] == actor['npcId']
            path = PACKETS + Path(wrapper_path).stem + '.bytes'
            raw, meta = read(path), read(path + '.meta')
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            assert wrapper['payload'] == dict(fileID=4900000, guid=guid, type=3)
            assert sha(raw) == historical['installed_output_sha256'][path]
            origin = data['sources'][actor['source']]['source']
            bundle = origin['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            obj = bundles[bundle][origin['path_id']]
            assert obj.type.name == 'MonoBehaviour' and obj.peek_name() == wrapper['m_Name']
            script = obj.read(check_read=False).m_Script.read()
            assert script.m_ClassName == 'SkeletonDataAsset' and script.m_Namespace == 'Spine.Unity'
            fields = schemas.read(obj)
            assert len(fields['atlasAssets']) == 1
            binary_obj = pointer(obj, fields['skeletonJSON'])
            assert binary_obj.type.name == 'TextAsset'
            binary = binary_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            reader = Reader()
            skeleton = reader.convert(binary)
            assert reader.inp.index == len(binary)
            atlas_obj = pointer(obj, fields['atlasAssets'][0])
            atlas = schemas.read(atlas_obj)
            text_obj = pointer(atlas_obj, atlas['atlasFile'])
            assert text_obj.type.name == 'TextAsset'
            text = text_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            regions = atlas_regions(text.decode('utf-8'))
            consumer_manifest, npc_id, scale, blocks = unpack(raw, b'ZJCSPNUI')
            assert consumer_manifest == data['manifest'] == historical['manifest']
            assert npc_id == actor['npcId'] and scale == actor['scale'] == fields['scale']
            if blocks != [skeleton, regions]:
                pending.append(dict(path=path, actor=index, npc_id=npc_id, reason='Complete current skeleton or atlas-region contents differ'))
                inputs.pop(path)
                continue
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                npc_id=npc_id, consumer_manifest=consumer_manifest,
                skeleton_data=dict(identity=record(obj), fields=fields),
                skeleton=dict(identity=record(binary_obj), payload_sha256=sha(binary)),
                atlas=dict(identity=record(atlas_obj), fields=atlas, text_identity=record(text_obj), payload_sha256=sha(text)),
                historical=dict(receipt=HISTORY, actor_pointer='/actor_data/actors/' + str(index), actor=actor,
                    output_pointer='/installed_output_sha256/' + path.replace('~', '~0').replace('/', '~1')),
                wrapper=dict(path=wrapper_path, sha256=sha(wrapper_raw), guid=binding['guid']),
                format='Existing complete unsplit version-1 UI packet, local GUID and consumer compatibility tag retained'))
            inputs.pop(path)
        for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
            read(path.relative_to(ROOT).as_posix())
        for path in ('code-manifest.json', 'official-code/global-metadata.dat'):
            read((source.prepared_path / path).relative_to(ROOT).as_posix())
    for path in ('scripts/bind_current_partner_detail_packets.py', 'scripts/bind_current_monster_skeleton_packets.py',
            'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/convert_official_skeletons.py', 'scripts/prepare_native_character_geometry.py',
            'scripts/prepare_current_partner_native.py'):
        read(path)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, sources=sources, pending=pending, schemas=schemas.records,
        operation='Bind only existing partner-detail packets that use complete unsplit skeleton inputs. Follow the historical actual bundle/object identity, check current SkeletonDataAsset type/name and the installed wrapper-to-payload GUID, then consume the entire current skeleton and atlas and compare both full packet blocks plus scale. Retain identical payloads, local GUIDs and consumer compatibility tags, with current official provenance recorded separately. Split animations, wrapper fields and rendering dependencies require their own source bindings. Same contents/format: no runtime validation or unused resource conversion.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Bound complete existing partner-detail packets:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
