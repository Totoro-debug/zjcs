"""Bind the six existing embedded 3205 Mecanim resource carriers to current inputs."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

from UnityPy.classes import PPtr
from bind_current_pointer_adapter_catalogs import SYSTEM_FIELDS
from bind_current_material_fields import compare as compare_material
from current_component_schemas import CurrentSchemas
from current_installed_output_proofs import InstalledOutputs
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_battle_game_animators import documents as animator_documents, verify_graph
from prepare_battle_live_monsters import verify_monster_motion
from refresh_current_weapon_meshes import same_native_fields

BASE = 'unity/Assets/Official/Combat/EmbeddedMonsterMecanim/'
HISTORY = 'assets/reference/battle-animation/embedded-mecanim-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-embedded-mecanim-catalogs-source-manifest.json'
NAMES = ('inventory.json', 'atlas.asset', 'monster_3205_TextureLoader_Low.asset', 'native-assets.asset',
    'texture-resources.asset', 'Resources/Combat/EmbeddedMonsterMecanim/catalog.asset')


def bind(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(work, source)
    installed.add_receipt('assets/reference/current-weapon-resource-catalogs-source-manifest.json')
    installed.add_receipt('assets/reference/battle-animation/skill-native-graph-assets-source-manifest.json')
    history, _ = installed.owner(HISTORY)
    assert history['manifest'] == '884_156692'
    original = history['source']
    outputs = [installed.historical(BASE + name, HISTORY) for name in NAMES]
    output_paths = {row['path'] for row in outputs}
    inventory = json.loads(installed.read(BASE + 'inventory.json'))
    assert inventory['manifest'] == history['manifest'] and len(inventory['models']) == 1
    model, = inventory['models']
    catalog = installed.body(BASE + NAMES[-1])
    native_assets = installed.body(BASE + 'native-assets.asset')
    atlas = installed.body(BASE + 'atlas.asset')
    loader = installed.body(BASE + 'monster_3205_TextureLoader_Low.asset')
    textures = installed.body(BASE + 'texture-resources.asset')
    for fields, names in [(catalog, {'sourcePrefab', 'skeletonPath', 'modelId', 'nativeAssets', 'textureResources'}),
            (native_assets, {'inventory', 'shader', 'shaderBindings', 'bindings'}),
            (atlas, {'sourcePath', 'sourceGuid', 'originalMetadata', 'materials'}),
            (loader, {'maxPlaceholderSize', 'unloadAfterSecondsUnused', 'LevelOfResolution', 'PlaceholderPath',
                'TargetTexturePath', 'DyeTexturePath', 'atlasAsset', 'skeletonDataAsset', 'placeholderMap'}),
            (textures, {'loaderPath', 'loaderGuid', 'loader', 'atlas', 'managerConfig', 'textures', 'additionalLoaders'})]:
        assert set(fields) - SYSTEM_FIELDS == names
    for name, script in [('native-assets.asset', 'BattleNativeMonsterAssets'), ('atlas.asset', 'ProfessionNativeTextureAtlas'),
            ('monster_3205_TextureLoader_Low.asset', 'YooAssetTextureLoader'), ('texture-resources.asset', 'ProfessionNativeWeaponTextureResources'),
            (NAMES[-1], 'EmbeddedMonsterMecanimCatalog')]:
        fields = installed.body(BASE + name)
        path = 'unity/Assets/Game/Runtime/' + ('Official' if script == 'YooAssetTextureLoader' else 'Offline') + '/ProfessionUI/' + script + '.cs'
        assert fields['m_Script'] == installed.reference(path, 11500000, 3)
    code, _ = installed.owner((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix())
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(installed.read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    routes = {r['path']: r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage'))}
    by_guid = {r['guid']: r for r in routes.values() if r['guid']}
    native_sources, selections = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(installed.read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']

        def record(obj):
            key = obj.assets_file.name + ':' + str(obj.path_id)
            native_sources[key] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), type=obj.type.name)
            return key

        def deref(value, parent):
            obj = PPtr(**value, assetsfile=parent.assets_file).deref()
            record(obj)
            return obj

        def dependency(ref, native=None):
            name = installed.path(ref)
            if name in output_paths:
                assert ref == installed.reference(name, 4900000 if name.endswith('.json') else 11400000,
                    3 if name.endswith('.json') else 2)
                return name
            return installed.dependency(ref, native=native, apk=apk)

        objects = apk.objects(original['bundle'])
        root, = [obj for obj in objects if obj.type.name == 'GameObject' and obj.peek_name() == 'playable_16040_SourceToHit']
        nodes = []

        def walk(go, path=''):
            record(go)
            components = [ref.component.deref() for ref in go.read().m_Component]
            transform, = [obj for obj in components if obj.type.name in ('Transform', 'RectTransform')]
            record(transform)
            nodes.append((go, path, components))
            for child in transform.read().m_Children:
                target = child.read().m_GameObject.deref()
                walk(target, path + '/' + target.peek_name() if path else target.peek_name())

        walk(root)
        assert {path: bool(go.read().m_IsActive) for go, path, _ in nodes} == original['authored_active']
        renderer_nodes = [(go, path, components, obj) for go, path, components in nodes for obj in components
            if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName == 'SkeletonMecanim']
        go, renderer_path, components, renderer = renderer_nodes.pop()
        assert not renderer_nodes and renderer_path == catalog['skeletonPath'] == model['embeddedPrefab']['path']
        renderer_fields = schemas.read(renderer)
        projected_renderer = {key: deepcopy(value) for key, value in renderer_fields.items() if key not in {'m_GameObject', 'm_Script', 'm_Name'}}
        factor = projected_renderer['physicsPositionInheritanceFactor']
        projected_renderer['physicsPositionInheritanceFactor'] = [factor['x'], factor['y']]
        same_native_fields(projected_renderer, model['renderer'])
        same_native_fields(model['renderer'], projected_renderer)
        data_obj = deref(renderer_fields['skeletonDataAsset'], renderer)
        data = schemas.read(data_obj)
        same_native_fields(data, model['skeletonData'])
        assert data_obj.peek_name() == 'monster_3205_SkeletonData'
        assert model['entityId'] == catalog['modelId'] == 3205 and model['skeletonName'] == 'monster_3205'
        assert model['rendererKind'] == 'SkeletonMecanim' and model['skins'] == [renderer_fields['initialSkinName'] or 'default']
        assert not model['transforms'] and not model['textures']
        mesh, = [obj for obj in components if obj.type.name == 'MeshRenderer']
        animator, = [obj for obj in components if obj.type.name == 'Animator']
        same_native_fields(json.loads(json.dumps(mesh.read_typetree())), model['meshRenderer'])
        same_native_fields(json.loads(json.dumps(animator.read_typetree())), model['animator'])
        appearance, = [obj for obj in components if obj.type.name == 'MonoBehaviour' and
            obj.read(check_read=False).m_Script.read().m_ClassName == 'AppearanceRendererLite']
        appearance_fields = schemas.read(appearance)
        same_native_fields(appearance_fields, original['appearance_fields'][0]['fields'])
        for obj in (renderer, mesh, animator, appearance):
            record(obj)
        assert catalog['sourcePrefab'] == installed.reference(installed.path(catalog['sourcePrefab']), catalog['sourcePrefab']['fileID'], 3)
        dependency(catalog['sourcePrefab'], root)
        assert dependency(catalog['nativeAssets']) == BASE + 'native-assets.asset'
        assert dependency(catalog['textureResources']) == BASE + 'texture-resources.asset'
        assert not native_assets['shaderBindings']
        assert dependency(native_assets['inventory']) == BASE + 'inventory.json'
        assert [row['File'] for row in native_assets['bindings']] == [model['package'], model['nativeController']]
        package_path = dependency(native_assets['bindings'][0]['Asset'])
        assert package_path == BASE + model['package']
        controller = deref(animator.read_typetree()['m_Controller'], animator)
        controller_path = dependency(native_assets['bindings'][1]['Asset'])
        controller_raw = installed.read(controller_path)
        controller_key = record(controller)
        assert sha(controller.get_raw_data()) == original['sources'][controller_key]['object_sha256']
        clip_names = {}
        native_clips = {pointer.read().m_Name: pointer.deref() for pointer in controller.read().m_AnimationClips}
        for guid in set(re.findall(rb'guid: ([a-f0-9]{32})', controller_raw)):
            guid = guid.decode()
            path, = installed.lookup[guid]
            if not path.endswith('.anim'):
                continue
            clip = installed.read(path)
            fields = animator_documents(clip)[7400000]
            native_clip = native_clips[fields['m_Name']]
            original_clip, = [row for row in original['clips'] if row['name'] == fields['m_Name']]
            assert sha(native_clip.get_raw_data()) == original_clip['object_sha256']
            record(native_clip)
            dependency(installed.reference(path, 7400000))
            installed.dependencies[path].update(source=apk.provenance(native_clip), object_sha256=sha(native_clip.get_raw_data()))
            clip_names[guid] = fields['m_Name']
        controller_graph = verify_graph(controller, animator_documents(controller_raw), clip_names, verify_monster_motion)
        installed.dependencies[controller_path].update(source=apk.provenance(controller), object_sha256=sha(controller.get_raw_data()), graph=controller_graph)
        atlas_obj = deref(data['atlasAssets'][0], data_obj)
        atlas_fields = schemas.read(atlas_obj)
        assert atlas['m_Name'] == atlas_fields['m_Name'] and atlas_fields['textureLoadingMode'] == 0
        assert not atlas_fields['onDemandTextureLoader']['m_PathID']
        location = routes[atlas['sourcePath']]
        assert atlas['sourceGuid'] == location['guid']
        assert apk.asset(location['bundle'], location['path']).path_id == atlas_obj.path_id
        metadata = deref(atlas_fields['atlasFile'], atlas_obj)
        metadata_path = dependency(atlas['originalMetadata'])
        assert installed.read(metadata_path) == metadata.read().m_Script.encode('utf-8', 'surrogateescape')
        installed.dependencies[metadata_path].update(source=apk.provenance(metadata), object_sha256=sha(metadata.get_raw_data()))
        assert len(atlas['materials']) == len(model['materials']) == len(atlas_fields['materials']) == 1
        material_obj = deref(atlas_fields['materials'][0], atlas_obj)
        same_native_fields(json.loads(json.dumps(material_obj.read_typetree())), model['materials'][0]['fields'])
        material_path = dependency(atlas['materials'][0])
        dependency(native_assets['shader'], deref(material_obj.read_typetree()['m_Shader'], material_obj))
        location = routes[textures['loaderPath']]
        loader_obj = apk.asset(location['bundle'], location['path'])
        record(loader_obj)
        loader_fields = schemas.read(loader_obj)
        assert loader_fields['LevelOfResolution'] == appearance_fields['LevelOfResolution'] == 1
        for key in ('maxPlaceholderSize', 'unloadAfterSecondsUnused', 'LevelOfResolution', 'PlaceholderPath', 'TargetTexturePath', 'DyeTexturePath'):
            same_native_fields(loader_fields[key], loader[key])
        assert dependency(loader['atlasAsset']) == BASE + 'atlas.asset'
        assert loader['skeletonDataAsset'] == dict(fileID=0) and not loader_fields['skeletonDataAsset']['m_PathID']
        assert deref(loader_fields['atlasAsset'], loader_obj).path_id == atlas_obj.path_id
        assert len(loader['placeholderMap']) == len(loader_fields['placeholderMap']) == 1
        mapping, = loader['placeholderMap']
        native_mapping, = loader_fields['placeholderMap']
        for key in ('targetTextureReference', 'dyeTextureReference'):
            same_native_fields(native_mapping[key], mapping[key])
        placeholder = deref(native_mapping['placeholderTexture'], loader_obj)
        dependency(mapping['placeholderTexture'], placeholder)
        from prepare_current_partner_native import documents
        material = documents(installed.read(material_path).decode('utf-8-sig').replace('\r\n', '\n'))[2100000]['Material']
        envs = material['m_SavedProperties']['m_TexEnvs']
        material_fields = material_obj.read_typetree()
        guid_sources = {}
        pairs = [(material_fields['m_Shader'], material['m_Shader'])]
        for key, value in material_fields['m_SavedProperties']['m_TexEnvs']:
            target = envs[key] if isinstance(envs, dict) else next(row[key] for row in envs if key in row)
            pairs.append((value['m_Texture'], target['m_Texture']))
        for native_pointer, local_pointer in pairs:
            if not native_pointer['m_PathID']:
                assert local_pointer == dict(fileID=0)
                continue
            target = deref(native_pointer, material_obj)
            dependency(local_pointer, target)
            guid_sources[local_pointer['guid']] = dict(source=apk.provenance(target))
        material_references = []
        compare_material(material_fields, material, material_obj, apk, guid_sources, material_references, 'Material')
        installed.dependencies[material_path].update(source=apk.provenance(material_obj), object_sha256=sha(material_obj.get_raw_data()), references=material_references)
        main = envs['_MainTex']['m_Texture'] if isinstance(envs, dict) else next(v['_MainTex']['m_Texture'] for v in envs if '_MainTex' in v)
        assert main == mapping['placeholderTexture']
        assert dependency(textures['loader']) == BASE + 'monster_3205_TextureLoader_Low.asset'
        assert dependency(textures['atlas']) == BASE + 'atlas.asset'
        assert textures['loaderGuid'] == textures['loader']['guid'] and not textures['additionalLoaders']
        dependency(textures['managerConfig'])
        texture_row, = textures['textures']
        assert texture_row['Texture'] == dict(fileID=0)
        assert texture_row['Guid'] == native_mapping['targetTextureReference']['AssetReference']['mAssetGuid']
        location = by_guid[texture_row['Guid']]
        texture = apk.asset(location['bundle'], location['path'])
        resource = texture_row['Resource']
        texture_path, = [p for p in installed.covered if p.endswith('/Resources/' + resource + '.asset')]
        dependency(installed.reference(texture_path, 2800000), texture)
        selections.update(renderer_path=renderer_path, renderer=renderer_fields, skeleton_data=data,
            appearance=appearance_fields, atlas=atlas_fields, loader=loader_fields, controller=record(controller),
            package=package_path, controller_path=controller_path, low_texture=texture_path,
            controller_graph=controller_graph, consumer_manifest=inventory['manifest'],
            preserved_historical_prefab_provenance=model['embeddedPrefab'])
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/current_installed_output_proofs.py',
            'scripts/bind_current_material_fields.py', 'scripts/prepare_battle_game_animators.py',
            'scripts/prepare_battle_live_monsters.py', 'scripts/prepare_partner_native_battle_animators.py',
            'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
            'scripts/bind_current_existing_font_copies.py', 'scripts/inventory_resource_source_versions.py'):
        installed.read(name)
    installed.verify()
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs, outputs=outputs,
        dependencies=list(installed.dependencies.values()), native_sources=native_sources, selections=selections, format_changed=False,
        operation='Bind only the six installed embedded 3205 Mecanim inventory/atlas/Low loader/native-assets/texture-resource/catalog carriers. Compare complete current renderer, skeleton, animator, mesh, material and appearance fields, original active hierarchy and selected path. Verify all actual current native dependencies and complete current installed outputs, including dynamic Low texture lookup and identical material/loader placeholder identity. The inventory consumer tag and embedded historical provenance remain compatibility metadata; actual current source is recorded here. Preserve all resource bytes, GUIDs and scope; no unused conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound current existing embedded Mecanim carriers:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
