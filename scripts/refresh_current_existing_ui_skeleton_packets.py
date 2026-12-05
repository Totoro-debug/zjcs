"""Refresh only the five installed activity/rank/fast-hangup UI skeleton packets."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess

from bind_current_partner_detail_packets import (
    ROOT, OfficialSource, CurrentSchemas, CurrentNativeApk, PPtr,
    reader_type, TOOL_ROOT, WHEEL_SHA256, read_asset_manifest, atlas_regions,
    documents, unpack, encode, sha,
)
from inventory_resource_source_versions import records
from replace_current_partner_detail_packets import packet_bytes, spine_schema
from stage_current_npc_skeleton_data import schema_inputs

RECEIPT = 'assets/reference/current-existing-ui-skeleton-packets-source-manifest.json'
PLAN = 'current-existing-ui-skeleton-packets-plan.json'
PROFILES = [
    ('DailyChallenges/UI/Activity/ActorData/', 'assets/reference/daily-challenges/activity-page-native-source-manifest.json'),
    ('DailyChallenges/UI/Rank/ActorData/', 'assets/reference/daily-challenges/activity-rank-native-source-manifest.json'),
    ('Home/UI/FastHangUpProgress/ActorData/', 'assets/reference/home-fast-hangup-progress-native-source-manifest.json'),
]


def owned(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    os.utime(work, None)


def stage(work):
    owned(work)
    assert not (work / PLAN).exists()
    source, schemas = OfficialSource(), CurrentSchemas()
    Reader, BinaryInput = reader_type()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, sources, outputs = {}, {}, []

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    wheel = (TOOL_ROOT / 'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel)) == WHEEL_SHA256
    for row in schema_inputs(source):
        assert sha(read(row['path'])) == row['sha256']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        locations = {}
        for raw in (apk.archive.read('assets/yoo/DefaultPackage/PackageManifest_DefaultPackage_' + source.apk_version + '.v3.bytes'),
                    source.manifest_bytes('DefaultPackage', apk.archive)):
            locations.update({r['guid']: r for r in read_asset_manifest(raw) if r['guid']})

        def record(obj):
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            sources[key] = dict(type=obj.type.name, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            return key

        def pointer(owner, value):
            obj = PPtr(assetsfile=owner.assets_file, **value).deref()
            record(obj)
            return obj

        def original(origin):
            return next(o for o in apk.objects(origin['bundle']) if str(o.path_id) == str(origin['path_id']))

        for prefix, history_path in PROFILES:
            history = json.loads(read(history_path))
            if 'actor_payloads' in history:
                actors = list(history['actor_payloads'].values())
                old_sources = history['actor_original_sources']
            else:
                actors = history['native_skeleton_inputs']['actors']
                old_sources = history['native_skeleton_inputs']['sources']
            for actor in actors:
                leaf = sha(actor['source'].encode())[:16]
                path = 'unity/Assets/Official/' + prefix + leaf + '.bytes'
                # These are the only installed native UI actors in this scope.
                assert leaf in ('4c9efe1c068b3d89', 'e213859aac02cf67', '09819bb8ccc67e9d')
                raw, meta = read(path), read(path + '.meta')
                installed = [r[3] for r in records(history) if r[0] == path and r[1] == sha(raw)]
                assert installed, ('Historical installed packet hash', path)
                manifest, npc_id, scale, blocks = unpack(raw, b'ZJCSPNUI')
                assert manifest == history['manifest'] == '884_156692'
                assert npc_id == actor['npcId'] and scale == actor['scale']
                assert set(blocks[0]['animations']) == set(actor['animationNames'])
                wrapper_path = path[:-6] + '.asset'
                wrapper_raw = read(wrapper_path)
                wrapper = documents(wrapper_raw.decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                assert wrapper['payload'] == dict(fileID=4900000, guid=guid, type=3)
                assert wrapper['npcId'] == npc_id
                obj = original(old_sources[actor['source']]['source'])
                script = obj.read(check_read=False).m_Script.read()
                assert (script.m_Namespace, script.m_ClassName) == ('Spine.Unity', 'SkeletonDataAsset')
                fields = schemas.read(obj)
                assert fields['m_Name'] == wrapper['m_Name'] and fields['scale'] == scale
                assert len(fields['atlasAssets']) == 1
                binary_obj = pointer(obj, fields['skeletonJSON'])
                binary = binary_obj.read().m_Script.encode('utf-8', 'surrogateescape')
                reader = Reader()
                skeleton = reader.convert(binary)
                assert reader.inp.index == len(binary)
                split_proof = None
                if actor['splitSource']:
                    split_obj = original(old_sources[actor['splitSource']]['source'])
                    split = schemas.read(split_obj)
                    wanted = {name for name in actor['animationNames'] if name.startswith('npc_' + str(npc_id) + '/')}
                    assert wanted and wanted <= set(wrapper['splitAnimationNames'])
                    selected = [r for r in split['ListAnimationContent'] if r['ContentName'] in wanted]
                    assert {r['ContentName'] for r in selected} == wanted and len(selected) == len(wanted)
                    animation_inputs = []
                    for row in selected:
                        loc = locations[row['TextAsset']['mAssetGuid']]
                        animation_obj = apk.asset(loc['bundle'], loc['path'])
                        payload = animation_obj.read().m_Script.encode('utf-8', 'surrogateescape')
                        reader.inp = BinaryInput(payload)
                        reader.inp.strings = split['StringArray']
                        assert reader.inp.read_string() == row['ContentName']
                        skeleton['animations'][row['ContentName']] = reader._read_animation()
                        assert reader.inp.index == len(payload)
                        animation_inputs.append(dict(identity=record(animation_obj), payload_sha256=sha(payload), original_asset=loc, content=row))
                    split_proof = dict(identity=record(split_obj), fields=split, inputs=animation_inputs)
                assert set(skeleton['animations']) == set(actor['animationNames']), 'Do not add unused split animations'
                atlas_obj = pointer(obj, fields['atlasAssets'][0])
                atlas_fields = schemas.read(atlas_obj)
                proxy = None
                if 'mSourceAtlasAsset' in atlas_fields:
                    loc = locations[atlas_fields['mSourceAtlasAsset']['mAssetGuid']]
                    proxy = dict(identity=record(atlas_obj), fields=atlas_fields, source_asset=loc)
                    atlas_obj = apk.asset(loc['bundle'], loc['path'])
                    atlas_fields = schemas.read(atlas_obj)
                text_obj = pointer(atlas_obj, atlas_fields['atlasFile'])
                text = text_obj.read().m_Script.encode('utf-8', 'surrogateescape')
                regions = atlas_regions(text.decode('utf-8-sig'))
                old_schema, new_schema = spine_schema(blocks[0]), spine_schema(skeleton)
                def region_schema(regions):
                    return sorted({tuple(sorted((k, type(v).__name__) for k, v in row.items())) for row in regions})
                schema_changed = old_schema != new_schema or region_schema(blocks[1]) != region_schema(regions)
                schema_changed |= blocks[0]['skeleton']['spine'] != skeleton['skeleton']['spine']
                payload = raw if blocks == [skeleton, regions] else packet_bytes(raw, skeleton, regions)
                assert unpack(payload, b'ZJCSPNUI') == (manifest, npc_id, scale, [skeleton, regions])
                staged = work / 'staged' / path
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(payload)
                outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                    staged=staged.relative_to(ROOT).as_posix(), npc_id=npc_id, consumer_manifest=manifest,
                    format_change=schema_changed, added_schema=sorted(new_schema - old_schema), removed_schema=sorted(old_schema - new_schema),
                    additional_master_atlas_pages=sorted({r['page'] for r in regions} - {p['Name'] for p in wrapper['pages']}),
                    source_binding=dict(skeleton_data=dict(identity=record(obj), fields=fields),
                        skeleton=dict(identity=record(binary_obj), payload_sha256=sha(binary)),
                        atlas=dict(identity=record(atlas_obj), fields=atlas_fields, proxy=proxy, text_identity=record(text_obj), payload_sha256=sha(text)),
                        split_animations=split_proof),
                    historical=dict(receipt=history_path, installed_output_pointers=installed, actor=actor),
                    source_proofs=dict(wrapper=dict(path=wrapper_path, sha256=sha(wrapper_raw)))))
                inputs.pop(path)
                print('Staged', path, 'format change:', schema_changed, 'bytes changed:', raw != payload, flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for helper in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                   'scripts/official_apk.py', 'scripts/official_unity_schema.py', 'scripts/official_manifest.py',
                   'scripts/convert_official_skeletons.py', 'scripts/prepare_native_character_geometry.py',
                   'scripts/stage_current_npc_skeleton_data.py', 'scripts/bind_current_partner_detail_packets.py',
                   'scripts/replace_current_partner_detail_packets.py', 'scripts/inventory_resource_source_versions.py',
                   Path(__file__).relative_to(ROOT).as_posix()):
        read(helper)
    assert len(outputs) == 5
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    (work / PLAN).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, sources=sources, schemas=schemas.records,
        operation='Consume complete current skeletons and atlases for only five already-installed UI packets; select only existing NPC 8402 split animations. Keep local GUIDs, consumer identities and compatibility tags. Source-proof wrapper anchors do not certify wrapper migration. Do not convert unused split assets or atlas textures, and do not retain old payload backups.')))


def install(work):
    owned(work)
    assert not (ROOT / RECEIPT).exists()
    plan_raw = (work / PLAN).read_bytes()
    plan = json.loads(plan_raw)
    preparation = json.loads((work / 'ui-skeleton-validation-preparation.json').read_bytes())
    result = json.loads((work / 'ui-skeleton-unity-result.json').read_bytes())
    exit_info = json.loads((work / 'ui-skeleton-unity-exit.json').read_text(encoding='utf-8-sig'))
    review = json.loads((work / 'ui-skeleton-visual-review.json').read_bytes())
    assert preparation['plan_sha256'] == result['plan_sha256'] == sha(plan_raw)
    assert result['passed'] and not result['error'] and exit_info['exit_code'] == 0
    assert Path(exit_info['project']).resolve() == (ROOT / preparation['project']).resolve()
    changed = {r['source_proofs']['wrapper']['path'].removeprefix('unity/'): r for r in plan['outputs'] if r['format_change']}
    assert set(changed) == {r['wrapper'] for r in result['observations']}
    assert len(result['observations']) == 6
    screenshots = []
    for row in result['observations']:
        expected = changed[row['wrapper']]
        assert row['sha256'] == expected['sha256'] and row['animations_sampled'] == len(expected['historical']['actor']['animationNames'])
        assert row['vertices'] > 0 and row['bones'] > 0
        path = work / row['screenshot']
        screenshots.append(dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path.read_bytes())))
    assert review['completed'] and review['screenshots'] == screenshots
    assert sha((work / 'ui-skeleton-validation-cases.json').read_bytes()) == preparation['cases_sha256']
    for path, digest in preparation['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for path, digest in preparation['installed'].items():
        assert sha((ROOT / preparation['project'] / path).read_bytes()) == digest, path
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((ROOT / row['staged']).read_bytes()) == row['sha256']
    for row in plan['outputs']:
        if row['previous_sha256'] != row['sha256']:
            (ROOT / row['path']).write_bytes((ROOT / row['staged']).read_bytes())
        row.pop('staged')
    plan['validation'] = dict(completed=True, changed_packets=len(changed), result=result, exit=exit_info,
        screenshots=screenshots, visual_review=review, inputs=preparation['inputs'],
        preparation_sha256=sha((work / 'ui-skeleton-validation-preparation.json').read_bytes()),
        log_sha256=sha((work / 'ui-skeleton-unity.log').read_bytes()),
        scope='Actual Unity import, original weapon prefabs and original NPC graphic descendants from each page; every installed selected animation parsed and sampled, finite ordered constraints and generated geometry, camera renders and original texture release. Page controllers, ranking gameplay and saves are outside this payload-only change. Same-format unchanged bubble payload requires no runtime validation.')
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current existing UI skeleton packets:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
