"""Bind existing partner-detail packets against their complete selected current inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes.PPtr import PPtr

from bind_current_monster_skeleton_packets import unpack
from convert_official_skeletons import reader_type, TOOL_ROOT, WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, Apk, UnityPy
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_native_character_geometry import atlas_regions
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/current-partner-detail-skeleton-packets-source-manifest.json'
HISTORY = 'assets/reference/partner-detail-actor-native-source-manifest.json'
DATA = 'unity/Assets/Official/Partners/Resources/PartnerDetailActors/ActorData/'
PACKETS = 'unity/Assets/Official/Partners/UI/DetailActors/ActorData/'


def bind(work, *, split_animations=False, additional_bindings=False,
        actor_selection=None, packet_observer=None, receipt_override=None, packet_baselines=None):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    receipt_path = (RECEIPT.replace('detail-skeleton', 'detail-split-skeleton') if split_animations else RECEIPT)
    if additional_bindings:
        assert not split_animations
        receipt_path = RECEIPT.replace('detail-skeleton', 'detail-additional-skeleton')
    if receipt_override is not None:
        receipt_target = (ROOT / receipt_override).resolve()
        assert receipt_target.is_relative_to(work.resolve())
        receipt_path = receipt_target.relative_to(ROOT).as_posix()
    assert not (ROOT / receipt_path).exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    Reader, BinaryInput = reader_type()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, sources, pending, bundles, historical_splits = {}, [], {}, [], {}, {}

    def read(path):
        assert path == 'scripts/bind_current_partner_detail_packets.py' or path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    historical = json.loads(read(HISTORY))
    data = historical['actor_data']
    selected_actors = None
    if additional_bindings:
        prior = json.loads(read(RECEIPT))
        selected_actors = {r['actor'] for r in prior['pending'] if 'wrapper' in r['reason']}
        assert selected_actors
    guid_index = {}
    for directory in (DATA, PACKETS):
        for path in (ROOT / directory).glob('*.asset.meta'):
            raw = path.read_bytes()
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()
            assert guid not in guid_index
            guid_index[guid] = path.with_suffix('').relative_to(ROOT).as_posix()
    wheel = (TOOL_ROOT / 'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel)) == WHEEL_SHA256
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        locations = {}
        if split_animations:
            entry = 'assets/yoo/DefaultPackage/PackageManifest_DefaultPackage_' + source.apk_version + '.v3.bytes'
            for row in read_asset_manifest(apk.archive.read(entry)):
                if row['guid']:
                    locations[row['guid']] = row
            for row in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive)):
                if row['guid']:
                    locations[row['guid']] = row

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
            if actor_selection is not None and index not in actor_selection:
                continue
            if selected_actors is not None and index not in selected_actors:
                continue
            if bool(actor['splitSource']) != split_animations:
                if split_animations:
                    continue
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
            current_raw = raw
            if packet_baselines is not None and path in packet_baselines:
                assert packet_observer is not None
                raw = packet_baselines[path]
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
            split_proof = None
            if split_animations:
                origin = data['sources'][actor['splitSource']]['source']
                bundle = origin['bundle']
                if bundle not in bundles:
                    bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
                split_obj = bundles[bundle][origin['path_id']]
                split_script = split_obj.read(check_read=False).m_Script.read()
                assert split_script.m_ClassName == 'SpineAnimationSplitBinarySO'
                split_fields = schemas.read(split_obj)
                # Several original skeletons deliberately share one split table.
                # Authenticate its actual historical identity rather than deriving
                # an expected table name from the individual skeleton name.
                old_split_key = actor['splitSource']
                prior_split = data['sources'][old_split_key]
                old_path = '.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle'
                if old_path not in historical_splits:
                    old_raw = read(old_path)
                    assert hashlib.md5(old_raw).hexdigest() == origin['bundle_hash']
                    assert sha(old_raw) == origin.get('raw_sha256', origin.get('bundle_sha256'))
                    assert len(old_raw) == origin.get('raw_size', origin.get('bundle_size'))
                    historical_splits[old_path] = {str(o.path_id): o for o in UnityPy.load(Apk.decode(old_raw)).objects}
                old_split = historical_splits[old_path][origin['path_id']]
                assert old_split.assets_file.name.lower() + ':' + str(old_split.path_id) == old_split_key
                assert sha(old_split.get_raw_data()) == prior_split['payload_sha256']
                assert split_fields['m_Name'] == old_split.peek_name()
                split_type = (split_script.m_Namespace + '.' if split_script.m_Namespace else '') + split_script.m_ClassName
                old_split_fields = old_split.read_typetree(nodes=schemas.tree(split_script.m_AssemblyName, split_type), check_read=True)
                assert old_split_fields.keys() == split_fields.keys()
                _, _, _, old_blocks = unpack(raw, b'ZJCSPNUI')
                assert set(old_blocks[0]['animations']) == set(actor['animationNames'])
                animation_inputs = []
                selected_names = []
                old_content_names = {r['ContentName'] for r in old_split_fields['ListAnimationContent']}
                # The original recovery merges only the selected NPC-prefixed
                # split entries. A shared table can also contain names that
                # already belong to an individual rig's base skeleton (e.g.
                # 200/idle_01); replacing those with the shared rig is invalid.
                wanted_names = {name for name in set(old_blocks[0]['animations']) & old_content_names
                    if any(name.startswith('npc_' + str(npc_id) + '/') for npc_id in actor['npcIds'])}
                assert wanted_names <= set(wrapper['splitAnimationNames'])
                for content in split_fields['ListAnimationContent']:
                    name = content['ContentName']
                    if name not in wanted_names:
                        continue
                    location = locations[content['TextAsset']['mAssetGuid']]
                    animation_obj = apk.asset(location['bundle'], location['path'])
                    assert animation_obj.type.name == 'TextAsset'
                    animation_raw = animation_obj.read().m_Script.encode('utf-8', 'surrogateescape')
                    reader.inp = BinaryInput(animation_raw)
                    reader.inp.strings = split_fields['StringArray']
                    assert reader.inp.read_string() == name
                    skeleton['animations'][name] = reader._read_animation()
                    assert reader.inp.index == len(animation_raw)
                    selected_names.append(name)
                    animation_inputs.append(dict(identity=record(animation_obj), original_path=location['path'],
                        payload_sha256=sha(animation_raw), content=content))
                assert len(selected_names) == len(set(selected_names))
                assert wanted_names == set(selected_names), (
                    'Current split-name binding differs', index, actor['npcId'], wrapper_path,
                    len(wrapper['splitAnimationNames']), len(selected_names),
                    sorted(set(wrapper['splitAnimationNames']) - set(selected_names))[:6],
                    sorted(set(selected_names) - set(wrapper['splitAnimationNames']))[:6])
                split_proof = dict(identity=record(split_obj), fields=split_fields, inputs=animation_inputs,
                    historical_input=dict(path=old_path, sha256=inputs[old_path], source=prior_split),
                    selection='Only split names already present in the complete installed packet and referenced by its wrapper; do not convert new unused split assets')
            atlas_obj = pointer(obj, fields['atlasAssets'][0])
            atlas = schemas.read(atlas_obj)
            text_obj = pointer(atlas_obj, atlas['atlasFile'])
            assert text_obj.type.name == 'TextAsset'
            text = text_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            regions = atlas_regions(text.decode('utf-8'))
            consumer_manifest, npc_id, scale, blocks = unpack(raw, b'ZJCSPNUI')
            assert consumer_manifest == data['manifest'] == historical['manifest']
            assert npc_id == actor['npcId'] and scale == actor['scale'] == fields['scale']
            if packet_observer is not None:
                packet_observer(dict(path=path, raw=raw, meta=meta, actor_index=index, actor=actor,
                    current_raw=current_raw,
                    wrapper_path=wrapper_path, wrapper=wrapper, consumer_manifest=consumer_manifest,
                    npc_id=npc_id, scale=scale, blocks=blocks, skeleton=skeleton, regions=regions,
                    skeleton_data=dict(identity=record(obj), fields=fields),
                    skeleton_source=dict(identity=record(binary_obj), payload_sha256=sha(binary)),
                    atlas_source=dict(identity=record(atlas_obj), fields=atlas,
                        text_identity=record(text_obj), payload_sha256=sha(text)), split_animations=split_proof))
            if blocks != [skeleton, regions] or raw != current_raw:
                pending.append(dict(path=path, actor=index, npc_id=npc_id, reason='Complete current skeleton or atlas-region contents differ'))
                inputs.pop(path)
                continue
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                npc_id=npc_id, consumer_manifest=consumer_manifest,
                skeleton_data=dict(identity=record(obj), fields=fields),
                skeleton=dict(identity=record(binary_obj), payload_sha256=sha(binary)),
                split_animations=split_proof,
                atlas=dict(identity=record(atlas_obj), fields=atlas, text_identity=record(text_obj), payload_sha256=sha(text)),
                historical=dict(receipt=HISTORY, actor_pointer='/actor_data/actors/' + str(index), actor=actor,
                    output_pointer='/installed_output_sha256/' + path.replace('~', '~0').replace('/', '~1')),
                wrapper=dict(path=wrapper_path, sha256=sha(wrapper_raw), guid=binding['guid']),
                format='Existing complete version-1 UI packet, selected animation inputs, local GUID and consumer compatibility tag retained'))
            inputs.pop(path)
        for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
            read(path.relative_to(ROOT).as_posix())
        for path in ('code-manifest.json', 'official-code/global-metadata.dat'):
            read((source.prepared_path / path).relative_to(ROOT).as_posix())
    for path in ('scripts/bind_current_partner_detail_packets.py', 'scripts/bind_current_monster_skeleton_packets.py',
            'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/convert_official_skeletons.py', 'scripts/prepare_native_character_geometry.py',
            'scripts/prepare_current_partner_native.py', 'scripts/official_manifest.py'):
        read(path)
    assert outputs or packet_observer is not None
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, sources=sources, pending=pending, schemas=schemas.records,
        split_animation_scope=split_animations,
        additional_wrapper_scope=additional_bindings,
        operation='Bind only existing partner-detail packets in the selected split/unsplit scope. Follow the historical actual bundle/object identity, check current SkeletonDataAsset type/name and the installed wrapper-to-payload GUID, then consume the entire current skeleton and atlas and compare both full packet blocks plus scale. For split packets, authenticate the actual shared historical table and decode its complete layout; select the split animations present in the complete installed packet and referenced by its wrapper, then consume every selected current binary with the current string pool. Require every selected name to exist exactly once in the current configuration; new unused split entries are not converted. Resolve actual GUIDs through the pinned current catalog plus the selected latest APK catalog. Retain identical payloads, local GUIDs and consumer compatibility tags, with current official provenance recorded separately. Other wrapper fields and rendering dependencies require their own bindings. Same contents/format: no runtime validation or unused resource conversion.')
    (ROOT / receipt_path).write_bytes(encode(result))
    print('Bound complete existing partner-detail packets:', len(outputs), 'pending:', len(pending), flush=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--split-animations', action='store_true')
    parser.add_argument('--additional-bindings', action='store_true')
    args = parser.parse_args()
    bind(args.work.resolve(), split_animations=args.split_animations, additional_bindings=args.additional_bindings)
