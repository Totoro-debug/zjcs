"""Bind existing monster or partner atlas/loader wrappers to current native data."""
import json
from pathlib import Path
import re
import subprocess

from UnityPy.classes import PPtr
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import sha, encode
from refresh_current_weapon_meshes import same_native_fields


HISTORY = 'assets/reference/battle-animation/native-monster-appearance-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-monster-appearance-bindings-source-manifest.json'
DEST = 'unity/Assets/Official/Combat/NativeMonsterAppearance/'
NATIVE = 'unity/Assets/Official/Combat/NativeMonsters/'
CORE = {'m_GameObject', 'm_Enabled', 'm_Script', 'm_Name'}


def bind(*, partners=False):
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, native_objects, dependencies = {}, {}, {}, {}

    def read(path):
        assert path == 'scripts/bind_current_monster_appearance_bindings.py' or path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        digest = sha(raw)
        assert path not in inputs or inputs[path] == digest
        inputs[path] = digest
        return raw

    def guid(path):
        return re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(path + '.meta'))[1].decode()

    def ref(path, file_id=11400000, kind=2):
        read(path)
        return dict(fileID=file_id, guid=guid(path), type=kind)

    historical = json.loads(read(HISTORY))
    inventory = json.loads(read(NATIVE + ('catalog.json' if partners else 'inventory.json')))
    models = {} if partners else {r['entityId']: r for r in inventory['models']}
    native_parts = {p['textureLoader']['path']: p for m in inventory.get('fighters', []) for p in [m, *m['parts']]}
    selected_models = ([dict(p, entityId=m['entityId']) for m in historical['source_extraction']['models'] for p in m['parts']]
        if partners else historical['source_extraction']['models'])
    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        locations = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}
        by_guid = {r['guid']: r for r in locations.values() if r['guid']}

        def record(obj):
            key = obj.assets_file.name + ':' + str(obj.path_id)
            assert key in historical['source_extraction']['sources'], ('New native reference', key)
            value = dict(source=apk.provenance(obj), type=obj.type.name, name=obj.peek_name(),
                object_sha256=sha(obj.get_raw_data()), historical_source_key=key)
            assert key not in dependencies or dependencies[key] == value
            dependencies[key] = value
            return key

        def pointer(owner, value):
            assert value['m_PathID']
            obj = PPtr(assetsfile=owner.assets_file, **value).deref()
            record(obj)
            return obj

        def wrapper(path, expected_name, script, expected):
            raw = read(path)
            assert sha(raw.replace(b'\r\n', b'\n')) == historical['outputs'][path], path
            docs = documents(raw.decode())
            assert list(docs) == [11400000]
            body = docs[11400000]['MonoBehaviour']
            own = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
                'm_Enabled', 'm_EditorHideFlags', 'm_Name', 'm_EditorClassIdentifier', 'm_Script'}
            assert set(body) == own | expected.keys(), path
            assert body['m_Name'] == expected_name and body['m_Enabled'] == 1
            assert body['m_Script'] == ref('unity/Assets/Game/Runtime/' + script, 11500000, 3)
            actual = {k: body[k] for k in expected}
            same_native_fields(expected, actual)
            same_native_fields(actual, expected)
            meta_sha = sha(read(path + '.meta'))
            outputs[path] = dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=meta_sha,
                historical=dict(receipt=HISTORY, pointer='/outputs/' + path.replace('~', '~0').replace('/', '~1')),
                format='Existing wrapper fields, bytes, GUID and local ID retained; complete current native fields and actual bound references compared')

        done = set()
        for model in selected_models:
            if model['loader'] is None:
                continue
            name = model['atlas']['m_Name'].removesuffix('_Atlas')
            if name in done:
                continue
            done.add(name)
            atlas_path = DEST + 'Bindings/' + name + '-atlas.asset'
            installed_atlas = documents(read(atlas_path).decode())[11400000]['MonoBehaviour']
            original_path = installed_atlas['sourcePath']
            loader_original = original_path.replace('_Atlas.asset', '_TextureLoader_Low.asset')
            originals = {}
            for kind, path, expected_type in [('atlas', original_path, 'SpineAtlasAsset'),
                    ('loader', loader_original, 'YooAssetTextureLoader')]:
                location = locations[path]
                obj = apk.asset(location['bundle'], path)
                assert obj.read(check_read=False).m_Script.read().m_ClassName == expected_type
                fields = schemas.read(obj)
                same_native_fields(fields, model[kind])
                same_native_fields(model[kind], fields)
                key = record(obj)
                native_objects[key] = dict(**dependencies[key], fields=fields, original_path=path,
                    historical_model=model['entityId'], historical_field=kind)
                originals[kind] = (obj, fields)
            atlas_obj, atlas = originals['atlas']
            loader_obj, loader = originals['loader']
            assert set(atlas) == CORE | {'textureLoadingMode', 'onDemandTextureLoader', 'atlasFile', 'materials'}
            assert atlas['textureLoadingMode'] == 0 and not atlas['onDemandTextureLoader']['m_PathID']
            assert pointer(loader_obj, loader['atlasAsset']).path_id == atlas_obj.path_id
            assert not loader['skeletonDataAsset']['m_PathID']
            metadata = pointer(atlas_obj, atlas['atlasFile'])
            native_part = native_parts[loader_original] if partners else None
            metadata_path = NATIVE + native_part['atlas'] if partners else DEST + 'Bindings/' + name + '.atlas.txt'
            assert read(metadata_path) == metadata.read().m_Script.encode('utf-8', 'surrogateescape')
            materials = []
            for value in atlas['materials']:
                obj = pointer(atlas_obj, value)
                if partners:
                    key = obj.assets_file.name + ':' + str(obj.path_id)
                    filename = historical['source_extraction']['sources'][key]['payload_sha256']
                else:
                    filename = obj.peek_name()
                materials.append(ref(DEST + 'Materials/' + filename + '.mat', 2100000))
            assert materials == model['binding']['Materials']
            wrapper(atlas_path, atlas['m_Name'], 'Offline/ProfessionUI/ProfessionNativeTextureAtlas.cs',
                dict(sourcePath=original_path, sourceGuid=locations[original_path]['guid'],
                    originalMetadata=ref(metadata_path, 4900000, 3), materials=materials))
            mappings, targets = [], {}
            for mapping in loader['placeholderMap']:
                placeholder = pointer(loader_obj, mapping['placeholderTexture'])
                key = placeholder.assets_file.name + ':' + str(placeholder.path_id)
                placeholder_path = historical['placeholder_conversion'][key]['output']
                for field in ('targetTextureReference', 'dyeTextureReference'):
                    target_guid = mapping[field]['AssetReference']['mAssetGuid']
                    if not target_guid:
                        continue
                    assert partners or field == 'targetTextureReference'
                    location = by_guid[target_guid]
                    target = apk.asset(location['bundle'], location['path'])
                    target_key = record(target)
                    if partners:
                        runtime_textures = [r for m in json.loads(read(NATIVE + native_part['materials'])) for r in m['runtimeTextures']]
                        match, = [r for r in runtime_textures if r['guid'] == target_guid and r['placeholder'] == key]
                        assert match['source'] == target_key and match['path'] == location['path']
                        target_path, target_kind = NATIVE + match['file'], 3
                    else:
                        target_path, target_kind = NATIVE + models[model['entityId']]['textures'][target_key]['file'], 2
                    targets[target_guid] = dict(Guid=target_guid, Resource='', Texture=ref(target_path, 2800000, target_kind))
                mappings.append(dict(placeholderTexture=ref(placeholder_path, 2800000),
                    targetTextureReference=mapping['targetTextureReference'], dyeTextureReference=mapping['dyeTextureReference']))
            keep = {key: loader[key] for key in ('maxPlaceholderSize', 'unloadAfterSecondsUnused',
                'LevelOfResolution', 'PlaceholderPath', 'TargetTexturePath', 'DyeTexturePath')}
            assert set(loader) == CORE | keep.keys() | {'atlasAsset', 'skeletonDataAsset', 'placeholderMap'}
            loader_path = DEST + 'Bindings/' + name + '-loader-low.asset'
            wrapper(loader_path, loader['m_Name'], 'Official/ProfessionUI/YooAssetTextureLoader.cs',
                dict(**keep, atlasAsset=ref(atlas_path), skeletonDataAsset=dict(fileID=0), placeholderMap=mappings))
            wrapper(DEST + 'Bindings/' + name + '-textures.asset', name + (' original partner textures' if partners else ' original appearance textures'),
                'Offline/ProfessionUI/ProfessionNativeWeaponTextureResources.cs', dict(loaderPath=loader_original,
                    loaderGuid=guid(loader_path), loader=ref(loader_path), atlas=ref(atlas_path),
                    managerConfig=ref('unity/Assets/Official/ProfessionUI/WeaponTextureLoader/appearance-asset-manager-config.asset'),
                    textures=list(targets.values()), additionalLoaders=[]))
        for path in (source.prepared_path / 'native-conversion/changed-inputs/Managed').glob('*.dll'):
            read(path.relative_to(ROOT).as_posix())
        for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
            read((source.prepared_path / name).relative_to(ROOT).as_posix())
    for path in ('scripts/bind_current_monster_appearance_bindings.py', 'scripts/current_component_schemas.py',
            'scripts/official_unity_schema.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
            'scripts/prepare_battle_native_monster_appearance.py', 'scripts/prepare_current_partner_native.py',
            'scripts/refresh_current_weapon_meshes.py'):
        read(path)
    if partners:
        read('scripts/prepare_partner_native_battle_appearance.py')
    for path in outputs:
        inputs.pop(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs.values():
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        appearance_kind='partner' if partners else 'monster',
        outputs=list(outputs.values()), native_objects=native_objects, reference_identities=dependencies, schemas=schemas.records,
        operation='Compare complete current native SpineAtlasAsset/YooAssetTextureLoader fields against historical records and verify every existing atlas, loader and texture-catalog wrapper field and actual native reference/local GUID. Retain identical existing wrapper bytes; same format, no runtime validation. Referenced textures, materials, skeletons, manager configuration and runtime code are separate resource scopes.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Bound current existing appearance wrappers:', len(outputs), 'for', len(done), 'appearances', flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--partners', action='store_true')
    args = parser.parse_args()
    if args.partners:
        HISTORY = 'assets/reference/battle-animation/native-partner-appearance-source-manifest.json'
        RECEIPT = 'assets/reference/battle-animation/current-partner-appearance-bindings-source-manifest.json'
        DEST = 'unity/Assets/Official/Combat/NativePartnerAppearance/'
        NATIVE = 'unity/Assets/Official/Combat/NativePartners/'
    bind(partners=args.partners)
