"""Bind the seven installed old monster packets outside the shared monster inventory."""
import argparse
import json
import os
from pathlib import Path
import subprocess

from bind_current_monster_skeleton_packets import unpack
from convert_official_skeletons import reader_type, TOOL_ROOT, WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_manifest import read_asset_manifest
from official_source import ROOT, OfficialSource
from prepare_native_character_geometry import atlas_regions
from refresh_current_home_tip_source_objects import encode, sha
from stage_current_npc_skeleton_data import schema_inputs
from UnityPy.classes.PPtr import PPtr

RECEIPT = 'assets/reference/battle-animation/current-remaining-monster-packets-source-manifest.json'
EMBEDDED = 'unity/Assets/Official/Combat/EmbeddedMonsterSkeletons/Resources/Combat/EmbeddedMonsterSkeletons/'
TARGETS = {
    'unity/Assets/Official/Combat/DemonResultRtModels/3803/model.bytes': (3803, 'assets/reference/battle-animation/demon-result-rt-model-source-manifest.json'),
    'unity/Assets/Official/Combat/EmbeddedMonsterMecanim/monster_3205.native.bytes': (3205, 'assets/reference/battle-animation/embedded-mecanim-source-manifest.json'),
    **{EMBEDDED + 'monster_' + str(model) + '.bytes': (model, 'assets/reference/battle-animation/embedded-monster-skeletons-source-manifest.json')
       for model in (3331, 3481, 3620, 3636)},
    'unity/Assets/Official/DailyChallenges/ActivityRtMonsters/3706/model.bytes': (3706, 'assets/reference/daily-challenges/activity-rt-monster-assets-source-manifest.json'),
}


def native_records(value, pointer=''):
    if isinstance(value, dict):
        origin = value.get('source')
        digest = value.get('object_sha256', value.get('payload_sha256', value.get('original_sha256')))
        if isinstance(origin, dict) and origin.get('bundle') and 'path_id' in origin and digest:
            yield dict(source=origin, object_sha256=digest, pointer=pointer)
        for key, child in value.items():
            if isinstance(child, (dict, list)):
                yield from native_records(child, pointer + '/' + str(key).replace('~', '~0').replace('/', '~1'))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from native_records(child, pointer + '/' + str(index))


def bind(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    source, schemas = OfficialSource(), CurrentSchemas()
    Reader, _ = reader_type()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, historical, outputs, native = {}, {}, [], {}

    def read(path):
        assert path not in dirty, ('Concurrent packet input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    wheel = (TOOL_ROOT / 'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel)) == WHEEL_SHA256
    for row in schema_inputs(source):
        assert sha(read(row['path'])) == row['sha256']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        catalog_raw = source.manifest_bytes('DefaultPackage', apk.archive)
        catalog = read_asset_manifest(catalog_raw)

        def record(obj):
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            native[key] = dict(type=obj.type.name, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            return key

        def pointer(owner, value):
            obj = PPtr(**value, assetsfile=owner.assets_file).deref()
            record(obj)
            return obj

        for path, (model, history_path) in TARGETS.items():
            if history_path not in historical:
                document = json.loads(read(history_path))
                assert document['manifest'] == '884_156692'
                historical[history_path] = document, list(native_records(document))
            document, old_objects = historical[history_path]
            raw, metadata = read(path), read(path + '.meta')
            installed = [r[3] for r in records(document) if r[0] == path and r[1] == sha(raw)]
            assert installed, ('Recover authenticated historical packet', path)
            manifest, consumer_id, scale, blocks = unpack(raw)
            assert manifest == document['manifest']
            original_path = f'Assets/AppearanceAssets/Monster/monster_{model}/monster_{model}_SkeletonData.asset'
            location, = [r for r in catalog if r['path'] == original_path]
            obj = apk.asset(location['bundle'], location['path'])
            assert obj.type.name == 'MonoBehaviour'
            script = obj.read(check_read=False).m_Script.read()
            assert (script.m_Namespace, script.m_ClassName) == ('Spine.Unity', 'SkeletonDataAsset')
            origin = apk.provenance(obj)
            old = [r for r in old_objects if r['source']['bundle'] == origin['bundle']
                and str(r['source']['path_id']) == str(obj.path_id)]
            assert old and len({r['object_sha256'] for r in old}) == 1, 'Recover historical native skeleton identity'
            fields = schemas.read(obj)
            assert fields['m_Name'] == f'monster_{model}_SkeletonData' and fields['scale'] == scale
            assert len(fields['atlasAssets']) == 1
            assert not any(fields[k] for k in ('skeletonDataModifiers', 'fromAnimation', 'toAnimation', 'duration', 'zSlots'))
            binary_obj = pointer(obj, fields['skeletonJSON'])
            assert binary_obj.type.name == 'TextAsset'
            binary = binary_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            reader = Reader()
            skeleton = reader.convert(binary)
            assert reader.inp.index == len(binary), 'Consume the complete current monster skeleton'
            atlas = pointer(obj, fields['atlasAssets'][0])
            atlas_fields = schemas.read(atlas)
            text_obj = pointer(atlas, atlas_fields['atlasFile'])
            assert text_obj.type.name == 'TextAsset'
            text = text_obj.read().m_Script.encode('utf-8', 'surrogateescape')
            regions = atlas_regions(text.decode('utf-8-sig'))
            assert blocks == [skeleton, regions], ('Current complete packet contents differ', path)
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(metadata),
                model_id=model, consumer_id=consumer_id, consumer_manifest=manifest, original_asset=location,
                source_binding=dict(skeleton_data=dict(identity=record(obj), fields=fields),
                    skeleton=dict(identity=record(binary_obj), payload_sha256=sha(binary)),
                    atlas=dict(identity=record(atlas), fields=atlas_fields,
                        text_identity=record(text_obj), payload_sha256=sha(text))),
                historical=dict(receipt=history_path, installed_output_pointers=installed, native_objects=old),
                format_change=False))
            inputs.pop(path)
            print('Bound complete current installed monster packet:', model, flush=True)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for helper in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                   'scripts/official_apk.py', 'scripts/official_unity_schema.py', 'scripts/official_manifest.py',
                   'scripts/convert_official_skeletons.py', 'scripts/prepare_native_character_geometry.py',
                   'scripts/stage_current_npc_skeleton_data.py', 'scripts/bind_current_monster_skeleton_packets.py',
                   'scripts/inventory_resource_source_versions.py', 'scripts/refresh_current_home_tip_source_objects.py',
                   Path(__file__).relative_to(ROOT).as_posix()):
        read(helper)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        asset_manifest_sha256=sha(catalog_raw), outputs=outputs, sources=native, schemas=schemas.records,
        operation='Bind only the seven existing 884 monster packets outside the shared monster inventory. Require authenticated historical installed hashes and recorded native SkeletonDataAsset bundle/object identities, then resolve the exact current official catalog paths and consume every current skeleton byte. Compare both complete packet blocks, including every animation and atlas region, and native scale. Preserve packet bytes, Unity metadata, consumer IDs and reader compatibility tags; current source provenance is recorded separately. Other renderer/controller/material/texture and adapter resources retain separate sources. Same contents and format: no runtime validation, unused conversion or old payload backups.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Current remaining monster skeleton packets:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
