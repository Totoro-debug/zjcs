"""Restore shared NPC Mecanim/application/material bindings from pinned official inputs."""
from official_source import current_version
import hashlib
import json
from pathlib import Path
from PIL import Image
from io import BytesIO
import re
import sys
import subprocess

from official_apk import Apk, ROOT
from current_component_schemas import CurrentSchemas
from official_manifest import read_asset_manifest
from official_spine_binary_reader import parse_split_binary_object
from prepare_battle_game_animators import documents, verify_graph
from prepare_unity_profession_character_resources import asset, guid, meta

sys.path.insert(0, str(ROOT / '.tools/python-packages'))
from UnityPy.classes import PPtr

VERSION = current_version()
DEST = ROOT / 'unity/Assets/Official/Combat/NpcMecanim'
RESOURCE = DEST / 'Resources/Combat/NpcMecanim'
GUID = re.compile(r'guid: ([a-f0-9]{32})')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def identity(path):
    return dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path.read_bytes()))


def write(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    if path.is_relative_to(ROOT / 'unity') and not Path(str(path) + '.meta').exists():
        meta(path)


def build():
    cache = ROOT / '.tools/source-packages/current' / VERSION / 'native-conversion'
    receipt_path = cache / 'native-export-source-manifest.json'
    receipt = json.loads(receipt_path.read_bytes())
    assert receipt['manifest'] == VERSION
    export = cache / receipt['export_directory']
    checked = {row['path']: row['sha256'] for row in receipt['outputs']}
    # Check each selected asset independently; unrelated export failures are not accepted as evidence.
    prefixes = ('ExportedProject/Assets/AppearanceAssets/Npc/npc_middle_model/Anim/',
                'ExportedProject/Assets/AppearanceAssets/Character/Model/Female_1/Anim/')
    candidates = [export / path for path in checked if path.startswith(prefixes)
                  and path.endswith(('.controller', '.overrideController', '.anim'))]
    by_guid, names = {}, {}
    for path in candidates:
        metadata = Path(str(path) + '.meta')
        if metadata.relative_to(export).as_posix() not in checked:
            continue
        assert sha(metadata.read_bytes()) == checked[metadata.relative_to(export).as_posix()]
        key = GUID.search(metadata.read_text('utf-8'))[1]
        by_guid[key] = path
    apk, schemas = Apk(VERSION, reuse_current_cache=True), CurrentSchemas()
    sources, entries, graph_proofs, outputs = {}, [], {}, []
    fighters = {row['classId']: row for row in json.loads((ROOT/'unity/Assets/Official/Combat/NpcFighters/fighters.json').read_bytes())['fighters']}
    manifest_rows = [row for package in apk.source.manifests
        for row in read_asset_manifest(apk.source.manifest_bytes(package, apk.archive))]
    manifest_assets = {row['guid']: row for row in manifest_rows if row['guid']}
    skeleton_cache = ROOT/'.tools/source-packages/current'/VERSION/'shared-npc-skeletons'
    skeleton_cache.mkdir(parents=True, exist_ok=True)

    def record(obj):
        sources[obj.assets_file.name + ':' + str(obj.path_id)] = dict(
            source=apk.provenance(obj), sha256=sha(obj.get_raw_data()))
        return obj

    def pointer(owner, value):
        return record(PPtr(**value, assetsfile=owner.assets_file).deref())

    def location(obj):
        go = obj.read(check_read=False).m_GameObject.deref() if obj.type.name != 'GameObject' else obj
        node = next(ref.component.deref() for ref in go.read().m_Component if ref.component.type.name == 'Transform')
        transform = record(node).read()
        prefix = location(transform.m_Father.read().m_GameObject.deref()) + '/' if transform.m_Father.path_id else ''
        return prefix + record(go).read().m_Name

    shader = ROOT / 'unity/Assets/Official/Combat/FrenzyTotemActor/OriginalSkeletonEffect.shader'
    shader_proof = ROOT / 'assets/reference/battle-animation/frenzy-totem-current-actor-source-manifest.json'
    shader_receipt = json.loads(shader_proof.read_bytes())
    assert '5b58820bf7feefdd9797bd48c51926d5adf1d5ff3ea9438c5c2084be9708970e' in json.dumps(shader_receipt)
    assert sha(shader.read_bytes()) in json.dumps(shader_receipt)
    try:
        for npc_id, entity_id in ((8401, 4201), (8402, 4202)):
            objects = apk.objects(f'defaultpackage_assets_prefabs_ecentity_fight_fightnpc_{entity_id}.bundle')
            selected = {}
            for obj in objects:
                if obj.type.name != 'MonoBehaviour':
                    continue
                name = obj.read(check_read=False).m_Script.read().m_ClassName
                if name in ('SkeletonMecanim', 'AnimationController', 'MeshMaterialProperty', 'SpineLazyAnimLoad', 'AppearanceCombineSkin'):
                    assert name not in selected
                    selected[name] = record(obj)
            mecanim, application, material_property = (schemas.read(selected[key]) for key in
                ('SkeletonMecanim', 'AnimationController', 'MeshMaterialProperty'))
            animator = pointer(selected['AnimationController'], application['myAnimator'])
            original_controller = record(animator.read().m_Controller.deref())
            native, = [path for path in candidates if path.name == original_controller.read().m_Name + '.overrideController']
            closure, pending = set(), [native]
            while pending:
                path = pending.pop()
                if path in closure:
                    continue
                assert sha(path.read_bytes()) == checked[path.relative_to(export).as_posix()], path
                closure.add(path)
                pending.extend(by_guid[key] for key in GUID.findall(path.read_text('utf-8')))
            for path in closure:
                key = GUID.search(Path(str(path) + '.meta').read_text('utf-8'))[1]
                names[key] = next(iter(documents(path.read_bytes()).values()))['m_Name']
            override = next(iter(documents(native.read_bytes()).values()))
            source_override = original_controller.read()
            assert names[override['m_Controller']['guid']] == source_override.m_Controller.read().m_Name
            assert len(override['m_Clips']) == len(source_override.m_Clips)
            for source, converted in zip(source_override.m_Clips, override['m_Clips']):
                for field in ('m_OriginalClip', 'm_OverrideClip'):
                    reference = getattr(source, field)
                    assert reference.path_id and names[converted[field]['guid']] == reference.read().m_Name
            base = record(source_override.m_Controller.deref())
            graph_proofs[str(npc_id)] = verify_graph(base, documents(by_guid[override['m_Controller']['guid']].read_bytes()), names)
            original_clips = {ptr.read().m_Name: record(ptr.deref()) for ptr in base.read().m_AnimationClips}
            for pair in source_override.m_Clips:
                for field in ('m_OriginalClip', 'm_OverrideClip'):
                    ptr = getattr(pair, field)
                    original_clips[ptr.read().m_Name] = record(ptr.deref())
            remap = {GUID.search(Path(str(path) + '.meta').read_text('utf-8'))[1]:
                sha(('zjcs:shared-npc-mecanim:' + path.relative_to(export).as_posix()).encode())[:32] for path in closure}
            for path in sorted(closure):
                fields = next(iter(documents(path.read_bytes()).values()))
                if path.suffix == '.anim':
                    source = original_clips[fields['m_Name']]
                    assert abs(fields['m_AnimationClipSettings']['m_StopTime'] - source.read().m_MuscleClip.m_StopTime) < 1e-6
                target = RESOURCE / 'Animators' / path.relative_to(export / 'ExportedProject/Assets')
                for first, last in ((path, target), (Path(str(path) + '.meta'), Path(str(target) + '.meta'))):
                    raw = GUID.sub(lambda match: 'guid: ' + remap[match[1]], first.read_text('utf-8')).encode()
                    last.parent.mkdir(parents=True, exist_ok=True); last.write_bytes(raw); outputs.append(last)
            renderer_object = pointer(selected['MeshMaterialProperty'], material_property['MeshRenderer'])
            renderer_fields = renderer_object.read_typetree()
            renderer_path = location(renderer_object)
            assert renderer_path.startswith(str(entity_id) + '/')
            renderer_path = renderer_path.split('/', 1)[1]
            assert location(selected['AnimationController']) == str(entity_id)
            assert location(selected['MeshMaterialProperty']) == str(entity_id)
            skeleton_data = pointer(selected['SkeletonMecanim'], mecanim['skeletonDataAsset'])
            skeleton_fields = schemas.read(skeleton_data)
            fighter = fighters[npc_id]
            skins = schemas.read(selected['AppearanceCombineSkin'])['CombineSkins']
            assert skins == fighter['skins'] and abs(skeleton_fields['scale'] - fighter['scale']) < 1e-7
            # The old shared rig retained only a subset of lazy timelines. Repack every
            # original timeline; the existing repacker preserves skin and timeline bytes.
            lazy = schemas.read(selected['SpineLazyAnimLoad'])
            definition = parse_split_binary_object(pointer(selected['SpineLazyAnimLoad'], lazy['mSplitBinarySo']).get_raw_data())
            def cache_text(obj, suffix):
                raw = record(obj).read().m_Script.encode('utf-8', 'surrogateescape')
                target = skeleton_cache/(sha(raw)+suffix); target.write_bytes(raw)
                return str(target)
            original_binary = pointer(skeleton_data, skeleton_fields['skeletonJSON'])
            atlas_source = pointer(skeleton_data, skeleton_fields['atlasAssets'][0])
            original_atlas = pointer(atlas_source, schemas.read(atlas_source)['atlasFile'])
            split = {}
            for row in definition['animations']:
                source = manifest_assets[row['asset_guid']]
                split[row['name']] = cache_text(apk.asset(source['bundle'], '/' + source['path'].rsplit('/',1)[-1]), '.bytes')
            binary_target = RESOURCE/f'{npc_id}.skel.bytes'
            atlas_target = skeleton_cache/f'{npc_id}.atlas.txt'
            job = dict(skeleton=cache_text(original_binary,'.skel.bytes'), atlas=cache_text(original_atlas,'.atlas.txt'),
                split_animations=split, string_table=definition['strings'], keep_skins=skins,
                output=str(binary_target), output_atlas=str(atlas_target))
            job_path = skeleton_cache/f'{npc_id}-jobs.json'; job_path.write_bytes(json.dumps({str(npc_id):job}).encode())
            result_path = skeleton_cache/f'{npc_id}-results.json'
            subprocess.run(['node', str(ROOT/'scripts/repack_battle_spine.mjs'),str(job_path),str(result_path)],check=True,
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            legacy = ROOT/'unity/Assets/Official/Combat/NpcFighters'
            atlas_output = RESOURCE/f'{npc_id}.atlas.txt'; write(atlas_output,atlas_target.read_bytes())
            repacked = json.loads(result_path.read_bytes())[str(npc_id)]
            atlas_materials = []
            atlas_name = original_atlas.read().m_Name.removesuffix('.atlas')
            for page in repacked['pages']:
                path = f'Assets/AppearanceAssets/Npc/{atlas_name}/Atlas/High/{page}'
                source_row, = [row for row in manifest_rows if row['path'] == path]
                texture = record(apk.asset(source_row['bundle'],'/'+page))
                image = texture.read().image.convert('RGBA')
                original_page = legacy/page
                if original_page.is_file() and Image.open(original_page).convert('RGBA').tobytes() == image.tobytes():
                    texture_path = original_page
                else:
                    texture_path = RESOURCE/'Textures'/page
                    buffer = BytesIO(); image.save(buffer,format='PNG'); write(texture_path,buffer.getvalue())
                    template = (legacy/(fighter['pages'][0]['file']+'.meta')).read_text('utf-8')
                    Path(str(texture_path)+'.meta').write_bytes(re.sub(r'(?m)^guid: [a-f0-9]{32}',
                        'guid: '+guid(texture_path),template).encode())
                    outputs += [texture_path,Path(str(texture_path)+'.meta')]
                mat = RESOURCE/'Materials'/(Path(page).stem+'.mat')
                template_path = legacy/(Path(page).stem+'.mat')
                if not template_path.exists(): template_path=legacy/(Path(fighter['pages'][0]['file']).stem+'.mat')
                value = template_path.read_text('utf-8')
                value = re.sub(r'(m_Texture: .*guid: )[a-f0-9]{32}',lambda match: match[1]+guid(texture_path),value)
                write(mat,value.encode()); outputs += [mat,Path(str(mat)+'.meta')]
                atlas_materials.append(guid(mat))
            atlas_asset = RESOURCE/f'{npc_id}_Atlas.asset'
            atlas_value = (legacy/(fighter['stem']+'_Atlas.asset')).read_text('utf-8')
            atlas_value = re.sub(r'(atlasFile: .*guid: )[a-f0-9]{32}',lambda match: match[1]+guid(atlas_output),atlas_value)
            atlas_value = re.sub(r'  materials:\n(?:  - .*\n)+','  materials:\n'+''.join('  - {fileID: 2100000, guid: '+key+', type: 2}\n' for key in atlas_materials),atlas_value)
            write(atlas_asset,atlas_value.encode())
            outputs += [atlas_output,Path(str(atlas_output)+'.meta'),atlas_asset,Path(str(atlas_asset)+'.meta')]
            meta(binary_target)
            data_target = RESOURCE/f'{npc_id}_SkeletonData.asset'
            data = (legacy/(fighter['stem']+'_SkeletonData.asset')).read_text('utf-8')
            data = re.sub(r'(skeletonJSON: .*guid: )[a-f0-9]{32}',lambda match: match[1]+guid(binary_target),data)
            data = re.sub(r'(atlasAssets:\n  - .*guid: )[a-f0-9]{32}',lambda match: match[1]+guid(atlas_asset),data)
            write(data_target,data.encode())
            outputs += [binary_target,Path(str(binary_target)+'.meta'),data_target,Path(str(data_target)+'.meta')]
            graph_proofs[str(npc_id)]['spine_timelines'] = len(definition['animations'])
            print('Restored complete native NPC timelines',npc_id,len(split),flush=True)
            atlas = pointer(skeleton_data, schemas.read(skeleton_data)['atlasAssets'][0])
            materials = [pointer(atlas, value) for value in schemas.read(atlas)['materials']]
            # All selected atlas pages share the original material contract; their already resolved
            # local textures remain owned by the formal NPC skeleton catalog.
            material_settings = []
            for source in materials:
                value = source.read(); source_shader = record(value.m_Shader.deref())
                assert sha(source_shader.get_raw_data()) == '5b58820bf7feefdd9797bd48c51926d5adf1d5ff3ea9438c5c2084be9708970e'
                assert all(key == '_MainTex' or not texture.m_Texture.path_id for key, texture in value.m_SavedProperties.m_TexEnvs)
                material_settings.append(dict(
                    floats=[dict(name=key, value=number) for key, number in value.m_SavedProperties.m_Floats],
                    colors=[dict(name=key, value={axis: getattr(color, axis) for axis in 'rgba'}) for key, color in value.m_SavedProperties.m_Colors],
                    keywords=value.m_ShaderKeywords.split() if value.m_ShaderKeywords is not None else list(value.m_ValidKeywords or []), renderQueue=value.m_CustomRenderQueue))
            assert all(value == material_settings[0] for value in material_settings)
            booleans = ('initialFlipX', 'initialFlipY', 'useClipping', 'immutableTriangles', 'pmaVertexColors',
                'clearStateOnDisable', 'tintBlack', 'singleSubmesh', 'fixDrawOrder', 'addNormals', 'calculateTangents', 'disableRenderingOnOverride')
            settings = {key: bool(value) if key in booleans else value for key, value in mecanim.items()
                if key not in ('m_GameObject', 'm_Enabled', 'm_Script', 'm_Name', 'skeletonDataAsset')}
            settings['translator']['autoReset'] = bool(settings['translator']['autoReset'])
            settings['translator']['useCustomMixMode'] = bool(settings['translator']['useCustomMixMode'])
            data = dict(renderer=renderer_path, mecanim=json.dumps(settings),
                sortingLayerId=renderer_fields["m_SortingLayerID"], sortingOrder=renderer_fields["m_SortingOrder"],
                castShadows=renderer_fields["m_CastShadows"], receiveShadows=bool(renderer_fields["m_ReceiveShadows"]),
                **{key: bool(application[key]) for key in ('InitOnAwake', 'CreateOverrideController', 'NotCreateGraph', 'mResetAnimatorInitedOnDisable')},
                **material_settings[0])
            target = RESOURCE / f'{npc_id}.json'; write(target, (json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()); outputs += [target,Path(str(target)+'.meta')]
            entries.append(dict(NpcId=npc_id, EntityId=entity_id,
                Skeleton=dict(fileID=11400000,guid=guid(data_target),type=2),
                Controller=dict(fileID=22100000,guid=remap[GUID.search(Path(str(native)+'.meta').read_text('utf-8'))[1]],type=2),
                Settings=dict(fileID=4900000,guid=guid(target),type=3)))
            print('Verified original NPC controls', npc_id, len(closure), 'Animator assets', flush=True)
    finally:
        apk.close()
    runtime = ROOT/'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattleNpcMecanimCatalog.cs'
    meta(runtime)
    target = RESOURCE/'catalog.asset'
    asset(target, 'Shared original NPC Mecanim bindings', runtime, dict(Shader=dict(fileID=4800000,guid=guid(shader),type=3), Entries=entries))
    outputs += [target,Path(str(target)+'.meta')]
    for path in list(outputs):
        parent = path.parent
        while parent.is_relative_to(DEST):
            if not Path(str(parent)+'.meta').exists(): meta(parent,folder=True)
            parent = parent.parent
    proof = dict(manifest=VERSION, generator=identity(Path(__file__)), sources=sources, schemas=schemas.records,
        native_conversion=identity(receipt_path), controller_graphs=graph_proofs,
        reused_shader=[identity(shader),identity(shader_proof)],
        reused_skeleton_inputs=[identity(ROOT/'unity/Assets/Official/Combat/NpcFighters/fighters.json')],
        spine_repacker=identity(ROOT/'scripts/repack_battle_spine.mjs'),
        outputs=[identity(path) for path in sorted(set(outputs))],
        operation='Preserve original NPC controller/clip closure, root application and material properties, full renderer/translator settings and shader fields. GUIDs are scoped to the shared module; resolved skeleton atlas textures remain owned by the existing formal model catalog.')
    write(ROOT/'assets/reference/battle-animation/npc-mecanim-source-manifest.json', (json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())


if __name__ == '__main__':
    build()
