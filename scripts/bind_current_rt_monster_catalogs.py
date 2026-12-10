"""Bind only existing demon/activity RT inventory and native asset catalogs."""
import argparse
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

from UnityPy.classes.PPtr import PPtr

from bind_current_monster_skeleton_packets import unpack
from bind_current_reindexed_control_subtrees import exact_numbers
from current_component_schemas import CurrentSchemas
from current_installed_output_proofs import InstalledOutputs
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_native_character_geometry import atlas_regions

RECEIPT = 'assets/reference/battle-animation/current-rt-monster-catalogs-source-manifest.json'
SCOPES = (
    (3803, 'unity/Assets/Official/Combat/DemonResultRtModels/', 'Combat/DemonResultRtModels/catalog.asset',
        'assets/reference/battle-animation/demon-result-rt-model-source-manifest.json'),
    (3706, 'unity/Assets/Official/DailyChallenges/ActivityRtMonsters/', 'DailyChallenges/ActivityRtMonsters/catalog.asset',
        'assets/reference/daily-challenges/activity-rt-monster-assets-source-manifest.json'),
)


def same(a, b):
    assert exact_numbers(json.loads(json.dumps(a))) == exact_numbers(json.loads(json.dumps(b)))


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(work, source)
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    code = json.loads(installed.read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    for name, row in code['assemblies'].items():
        assert sha(installed.read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(installed.read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    routes = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
    by_path = {r['path']: r for r in routes}
    by_guid = {r['guid']: r for r in routes if r['guid']}
    native_sources, selections, outputs = {}, [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(installed.read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']

        def record(obj):
            key = obj.assets_file.name + ':' + str(obj.path_id)
            native_sources[key] = dict(type=obj.type.name, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            return key

        def deref(value, owner):
            obj = PPtr(**value, assetsfile=owner.assets_file).deref()
            record(obj)
            return obj

        for entity, base, resource, receipt in SCOPES:
            history, _ = installed.owner(receipt)
            assert history['manifest'] == '884_156692'
            inventory_path, catalog_path = base + 'inventory.json', base + 'Resources/' + resource
            outputs.extend(installed.historical(p, receipt) for p in (inventory_path, catalog_path))
            inventory = json.loads(installed.read(inventory_path))
            assert inventory['manifest'] == history['manifest'] and len(inventory['models']) == 1
            model, = inventory['models']
            assert model['entityId'] == entity and model['skeletonName'] == 'monster_' + str(entity)
            catalog = installed.body(catalog_path)
            assert catalog['m_Script'] == installed.reference('unity/Assets/Game/Runtime/Offline/ProfessionUI/BattleNativeMonsterAssets.cs', 11500000, 3)
            assert catalog['inventory'] == installed.reference(inventory_path, 4900000, 3)
            files = {}
            for row in catalog['bindings']:
                name = installed.dependency(row['Asset'])
                assert name == base + row['File'] and row['File'] not in files
                files[row['File']] = name
            shader_paths = {None: installed.dependency(catalog['shader'])}
            for row in catalog['shaderBindings']:
                assert row['Name'] not in shader_paths
                shader_paths[row['Name']] = installed.dependency(row['Asset'])
            origin = model['rtPrefab']['source']
            root = apk.asset(origin['bundle'], model['rtPrefab']['path'])
            assert root.type.name == 'GameObject' and record(root) == model['rtPrefab']['original']
            assert sha(root.get_raw_data()) == model['rtPrefab']['sha256']
            pending, objects = [root], []
            while pending:
                go = pending.pop()
                record(go)
                for ref in go.read().m_Component:
                    obj = ref.component.deref()
                    record(obj)
                    objects.append(obj)
                    if obj.type.name in ('Transform', 'RectTransform'):
                        pending.extend(ref.read().m_GameObject.deref() for ref in obj.read().m_Children)
            components = {}
            for obj in objects:
                if obj.type.name == 'MonoBehaviour':
                    components.setdefault(obj.read(check_read=False).m_Script.read().m_ClassName, []).append(obj)
            renderer, = components['SkeletonMecanim']
            assert model['rendererKind'] == 'SkeletonMecanim'
            fields = schemas.read(renderer)
            assert fields['m_Enabled'] == 1
            projected = {k: deepcopy(v) for k, v in fields.items() if k not in {'m_GameObject', 'm_Script', 'm_Name', 'm_Enabled'}}
            v = projected['physicsPositionInheritanceFactor']
            projected['physicsPositionInheritanceFactor'] = [v['x'], v['y']]
            same(projected, model['renderer'])
            data_obj = deref(fields['skeletonDataAsset'], renderer)
            data = schemas.read(data_obj)
            same(data, model['skeletonData'])
            assert data['m_Name'] == model['skeletonName'] + '_SkeletonData' and data['scale'] == model['scale']
            atlas_obj = deref(data['atlasAssets'][0], data_obj)
            atlas = schemas.read(atlas_obj)
            atlas_text = deref(atlas['atlasFile'], atlas_obj).read().m_Script.encode('utf-8', 'surrogateescape')
            regions = atlas_regions(atlas_text.decode('utf-8'))
            assert model['package'] in files
            consumer_tag, entity_id, scale, blocks = unpack(installed.read(files[model['package']]), b'ZJCSMNST')
            assert consumer_tag == inventory['manifest'] and entity_id == entity and scale == data['scale']
            skeleton, package_regions = blocks
            assert package_regions == regions
            assert model['counts'] == {k: len(skeleton.get(k, [])) for k in ('bones', 'slots', 'skins', 'animations', 'ik', 'transform', 'path', 'physics')}
            assert model['attachmentTypes'] == dict(Counter(a.get('type', 'region') for skin in skeleton['skins']
                for entries in skin.get('attachments', {}).values() for a in entries.values()))
            assert model['atlasPages'] == list(dict.fromkeys(r['page'] for r in regions))
            skins = schemas.read(components['AppearanceCombineSkin'][0])['CombineSkins'] if 'AppearanceCombineSkin' in components else [fields['initialSkinName'] or 'default']
            assert skins == model['skins']
            go = renderer.read(check_read=False).m_GameObject.deref()
            transform = go.read().m_Component[0].component.deref()
            transforms = []
            while True:
                pose, node = transform.read(), transform.read().m_GameObject.read()
                transforms.append(dict(name=node.m_Name, active=node.m_IsActive, layer=node.m_Layer,
                    position={k: getattr(pose.m_LocalPosition, k) for k in 'xyz'},
                    rotation={k: getattr(pose.m_LocalRotation, k) for k in 'xyzw'},
                    scale={k: getattr(pose.m_LocalScale, k) for k in 'xyz'}))
                if not pose.m_Father.path_id:
                    break
                transform = pose.m_Father.deref()
            same(list(reversed(transforms)), model['transforms'])
            mesh, = [o for o in objects if o.type.name == 'MeshRenderer' and o.read().m_GameObject.path_id == go.path_id]
            animator, = [o for o in objects if o.type.name == 'Animator' and o.read().m_GameObject.path_id == go.path_id]
            same(mesh.read_typetree(check_read=True), model['meshRenderer'])
            same(animator.read_typetree(check_read=True), model['animator'])
            controller = animator.read().m_Controller.deref()
            record(controller)
            clips = [dict(name=r.read().m_Name, duration=r.read().m_MuscleClip.m_StopTime, source=record(r.deref()))
                for r in controller.read().m_AnimationClips]
            same(clips, model['clips'])
            assert model['nativeController'] in files
            installed.dependency(installed.reference(files[model['nativeController']], 9100000), native=controller, apk=apk)
            assert model['controller'] == str(entity) + '/controller.json'
            for field in ('skeleton', 'regions', 'atlas'):
                assert model[field] == str(entity) + '/' + field + ('.txt' if field == 'atlas' else '.json')
            appearance = components.get('AppearanceRendererLite', [])
            if appearance:
                appearance, = appearance
                appearance_fields = schemas.read(appearance)
                same(appearance_fields, model['rtPrefab']['appearance'])
                config_obj = apk.asset('scriptableconfig_modules_appearance', '/AppearanceConfig.asset')
                record(config_obj)
                config = schemas.read(config_obj)
                directory, = [r['Path'] for r in config['mAppearanceSkeletonPaths'] if r['SkeletonName'] == model['skeletonName']]
                location = by_path[directory + '/' + model['skeletonName'] + '_TextureLoader_Low.asset']
                assert location == model['rtPrefab']['textureLoader'] and appearance_fields['LevelOfResolution'] == 1
                loader_obj = apk.asset(location['bundle'], location['path'])
                record(loader_obj)
                loader = schemas.read(loader_obj)
                assert deref(loader['atlasAsset'], loader_obj).path_id == atlas_obj.path_id
                mappings = {record(deref(r['placeholderTexture'], loader_obj)): r for r in loader['placeholderMap']}
            else:
                assert model['rtPrefab']['appearance'] is None and model['rtPrefab']['textureLoader'] is None
                mappings = {}
            materials, indices = [], {}
            textures = {}

            def material(obj):
                key = record(obj)
                if key in indices:
                    return indices[key]
                fields = obj.read_typetree(check_read=True)
                shader = deref(fields['m_Shader'], obj)
                shader_name = shader.read().m_ParsedForm.m_Name
                assert shader_name in shader_paths or shader_name == 'Universal Render Pipeline/Spine/SkeletonEffect-2D'
                shader_path = shader_paths.get(shader_name, shader_paths[None])
                installed.dependency(installed.reference(shader_path, 4800000, 3), native=shader, apk=apk)
                bindings = []
                for prop, env in obj.read().m_SavedProperties.m_TexEnvs:
                    if not env.m_Texture.path_id:
                        continue
                    placeholder = env.m_Texture.deref()
                    placeholder_key = record(placeholder)
                    selected = [(prop, placeholder)]
                    if prop == '_MainTex' and mappings:
                        selected = []
                        for field, target in (('targetTextureReference', '_MainTex'), ('dyeTextureReference', '_DyeTex')):
                            guid = mappings[placeholder_key][field]['AssetReference']['mAssetGuid']
                            if guid:
                                route = by_guid[guid]
                                selected.append((target, apk.asset(route['bundle'], route['path'])))
                    for target, texture_obj in selected:
                        texture = texture_obj.read()
                        identity = record(texture_obj)
                        path = model['textures'][identity]['file']
                        assert path in files
                        installed.dependency(installed.reference(files[path], 2800000), native=texture_obj, apk=apk)
                        textures[identity] = dict(name=texture.m_Name, width=texture.m_Width, height=texture.m_Height,
                            mipCount=texture.m_MipCount, colorSpace=texture.m_ColorSpace,
                            settings=texture_obj.read_typetree(check_read=True)['m_TextureSettings'],
                            format=int(texture.m_TextureFormat), file=path)
                        bindings.append(dict(property=target, texture=identity, placeholder=placeholder_key))
                indices[key] = len(materials)
                materials.append(dict(fields=fields, shader=shader_name, shaderSource=record(shader), textures=bindings))
                return indices[key]

            for ref in atlas['materials']:
                material(deref(ref, atlas_obj))
            mesh_copies = []
            for obj in components.get('CustomRenderExistingMesh', []):
                fields = schemas.read(obj)
                assert record(deref(fields['ReferenceRenderer'], obj)) == record(mesh)
                copy_go = obj.read(check_read=False).m_GameObject.deref()
                parts = [r.component.deref() for r in copy_go.read().m_Component]
                pose, = [o for o in parts if o.type.name == 'Transform']
                render, = [o for o in parts if o.type.name == 'MeshRenderer']
                replacements = [dict(original=material(deref(r['Key'], obj)), replacement=material(deref(r['Value'], obj)))
                    for r in fields['ReplacementMaterialDict']['mSerializeBuffer']]
                mesh_copies.append(dict(transform=record(pose), fields=fields, renderer=render.read_typetree(check_read=True), replacements=replacements))
            same(mesh_copies, model.get('meshCopies', []))
            same(materials, model['materials'])
            same(textures, model['textures'])
            # Every non-config/shader source object used by the original extraction
            # must still have its full original bytes. Shared changing config and
            # shader inputs were resolved above and use current installed outputs.
            compared = []
            source_objects = {}
            for key, old in history['source_extraction']['sources'].items():
                origin = old['source']
                if origin['bundle'] not in source_objects:
                    source_objects[origin['bundle']] = {str(o.path_id): o for o in apk.objects(origin['bundle'])}
                obj = source_objects[origin['bundle']][origin['path_id']]
                actual = record(obj)
                assert actual == key
                changed = sha(obj.get_raw_data()) != old['payload_sha256']
                if changed:
                    assert obj.type.name == 'Shader' or (obj.type.name == 'MonoBehaviour' and obj.peek_name() == 'AppearanceConfig')
                compared.append(dict(identity=actual, previous_sha256=old['payload_sha256'], sha256=sha(obj.get_raw_data()), shared_changed_input=changed))
            selections.append(dict(entity_id=entity, root=record(root), package=files[model['package']],
                controller=record(controller), renderer=record(renderer), skeleton_data=record(data_obj),
                atlas=record(atlas_obj), shader_bindings=shader_paths, compared_sources=compared,
                retained_consumer_tag=consumer_tag, historical_prefab=model['rtPrefab']))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_installed_output_proofs.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/bind_current_monster_skeleton_packets.py',
                 'scripts/bind_current_reindexed_control_subtrees.py', 'scripts/prepare_native_character_geometry.py',
                 'scripts/official_manifest.py', 'scripts/prepare_current_partner_native.py'):
        installed.read(name)
    installed.verify()
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs, outputs=outputs,
        dependencies=list(installed.dependencies.values()), native_sources=native_sources, selections=selections,
        format_changed=False, operation='Bind only the two existing RT monster inventories and asset catalogs. Compare all renderer/skeleton/transform/animator/mesh-copy/material/texture selections with current strict native fields and actual references; derive counts/attachments/atlas pages from the complete already-current packet blocks. Authenticate every catalog binding through complete current installed output receipts. Shared AppearanceConfig selects only the existing Low loader; shader programs use their separate current output receipts. Retain historical consumer tags and source metadata separately from actual current inputs. Preserve all installed bytes/GUIDs and scope; no unused resource conversion or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound four existing RT inventory/catalog carriers; current dependencies:', len(installed.dependencies), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection-work', type=Path, required=True)
    bind(parser.parse_args().selection_work.resolve())
