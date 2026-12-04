"""Stage current APK-first settlement chest skeletons, complete textures and catalog."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_battle_hud import identity, work_directory
from prepare_current_dungeon_route_resources import DungeonResources, open_current_recovery
from prepare_current_partner_native import pointer
from prepare_native_character_geometry import atlas_regions
from prepare_partner_native_battle import package
from convert_official_skeletons import reader_type
from prepare_partner_card_native import guid
from prepare_current_dungeon_window import native_bytes


def stage(work):
    work = work_directory(work)
    folder = work / 'current-dungeon-chests'
    folder.mkdir(exist_ok=True)
    recovery, recovered = open_current_recovery(work)
    try:
        apk = recovery.apk
        table = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        by_path = {row['path']: row for row in table}
        inputs = {}
        outputs = []

        def record(obj):
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            inputs[key] = dict(source=apk.provenance(obj), object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
            return obj

        def locate(address):
            row = by_path[address]
            return record(apk.asset(row['bundle'], row['path']))

        def text(obj):
            return record(obj).read(check_read=False).m_Script.encode('utf8', 'surrogateescape')

        def write(relative, raw, *, importer, token=None, main_id=None):
            token = token or uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:current-dungeon-chests:' + relative).hex
            meta = 'fileFormatVersion: 2\nguid: ' + token + '\n' + importer + ':\n  externalObjects: {}\n'
            if main_id is not None:
                meta += '  mainObjectFileID: ' + str(main_id) + '\n'
            for suffix, value in (('', raw), ('.meta', meta.encode())):
                target = ROOT / (relative + suffix)
                staged = folder / 'staged' / (relative + suffix)
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(value)
                outputs.append(dict(path=relative + suffix, previous=identity(target) if target.is_file() else None, staged=identity(staged)))
            return token

        settings_obj = locate('Assets/ScriptableConfig/Modules/DailyDungeon/DailyDungeonSettings.asset')
        settings = recovery.fields(settings_obj)
        grades = [dict(grade=row['GradeType'], chestId=row['ChestId']) for row in settings['GradeDatas']]
        chest_ids = sorted({row['chestId'] for row in grades})
        if not chest_ids or any(not isinstance(value, int) or value <= 0 for value in chest_ids):
            raise ValueError('Review current official result chest membership')
        binding = DungeonResources(work, recovery=recovery, allow_checkpoint=True)
        reader_class, _ = reader_type()
        skeleton_script = ROOT / 'unity/Assets/Game/Runtime/Offline/PartnersUI/PartnerNativeUiSkeletonAsset.cs'
        old_root = ROOT / 'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Native/Chests'
        resource_root = 'unity/Assets/Game/Resources/Dungeons/Chests/'
        rows = []
        textures = []
        for chest in chest_ids:
            name = 'map_baoXiang_0' + str(chest)
            address = 'Assets/AppearanceAssets/Map/' + name + '/' + name + '_SkeletonData.asset'
            asset = locate(address)
            fields = recovery.fields(asset)
            if fields['skeletonDataModifiers'] or fields['fromAnimation'] or fields['toAnimation'] or fields['duration']:
                raise ValueError('Port the current chest skeleton modifiers/mixes before conversion')
            binary = text(pointer(fields['skeletonJSON'], asset))
            reader = reader_class()
            data = reader.convert(binary)
            if reader.inp.index != len(binary):
                raise ValueError('Unconsumed current chest skeleton bytes: ' + name)
            atlas_ref, = fields['atlasAssets']
            atlas = record(pointer(atlas_ref, asset))
            atlas_fields = recovery.fields(atlas)
            if atlas_fields['textureLoadingMode'] or atlas_fields['onDemandTextureLoader']['m_PathID']:
                raise ValueError('Resolve the current chest on-demand atlas mapping first')
            regions = atlas_regions(text(pointer(atlas_fields['atlasFile'], atlas)).decode('utf8'))
            reference_folder = folder / 'reference'
            reference_folder.mkdir(exist_ok=True)
            binary_path = reference_folder / (name + '.skel.bytes')
            atlas_path = reference_folder / (name + '.atlas.txt')
            binary_path.write_bytes(binary)
            atlas_path.write_bytes(text(pointer(atlas_fields['atlasFile'], atlas)))
            materials = [record(pointer(value, atlas)) for value in atlas_fields['materials']]
            pages = []
            for page in dict.fromkeys(value['page'] for value in regions):
                candidates = [record(env.m_Texture.deref()) for material in materials
                              for prop, env in material.read().m_SavedProperties.m_TexEnvs
                              if prop == '_MainTex' and env.m_Texture.path_id]
                texture, = [obj for obj in candidates if obj.read().m_Name == page]
                key = texture.assets_file.name.lower() + ':' + str(texture.path_id)
                source_token = hashlib.md5(('zjcs:current-dungeon-chest-texture:' + key).encode()).hexdigest()
                binding.objects[source_token] = texture
                texture_pointer = binding.load(source_token)
                relative, converted_token, raw = binding.queue[-1]
                if converted_token != texture_pointer['guid'] or not isinstance(raw, bytes) or relative.suffix != '.asset':
                    raise ValueError('Use the verified complete Windows Texture2D payload')
                old_meta = old_root / (page + '.png.meta')
                token = guid(old_meta) if old_meta.is_file() else texture_pointer['guid']
                target = 'unity/Assets/Official/Dungeons/Chests/Textures/' + page + '.asset'
                write(target, raw, importer='NativeFormatImporter', token=token, main_id=2800000)
                pages.append(dict(Name=page, Placeholder=dict(fileID=2800000, guid=token, type=2)))
                tex = texture.read()
                textures.append(dict(chestId=chest, source=inputs[key], output=target, width=tex.m_Width, height=tex.m_Height,
                                     mips=tex.m_MipCount, windows=binding.textures[key], previous_meta=identity(old_meta) if old_meta.is_file() else None))
            payload = b'ZJCSPNUI' + package(0, fields['scale'],
                json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode(),
                json.dumps(regions, separators=(',', ':'), allow_nan=False).encode())[8:]
            old_payload_meta = old_root / (name + '.bytes.meta')
            payload_guid = write(resource_root + name + '.bytes', payload, importer='TextScriptImporter',
                                 token=guid(old_payload_meta) if old_payload_meta.is_file() else None)
            # PNUI keeps the original atlas page names; complete Texture2D assets
            # replace the platform-specific compressed pages without resampling.
            page_text = ''.join('  - Name: ' + row['Name'] + '\n    Placeholder: {fileID: 2800000, guid: ' + row['Placeholder']['guid'] + ', type: 2}\n' for row in pages)
            asset_text = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
                '  m_ObjectHideFlags: 0\n  m_Script: {fileID: 11500000, guid: ' + guid(Path(str(skeleton_script)+'.meta')) + ', type: 3}\n'
                '  m_Name: ' + name + '_SkeletonData\n  payload: {fileID: 4900000, guid: ' + payload_guid + ', type: 3}\n'
                '  npcId: 0\n  combineSkins: []\n  defaultMix: ' + str(fields['defaultMix']) + '\n  pages:\n' + page_text + '  splitAnimationNames: []\n')
            old_asset_meta = old_root / (name + '.asset.meta')
            asset_guid = write(resource_root + name + '.asset', asset_text.encode(), importer='NativeFormatImporter', main_id=11400000,
                               token=guid(old_asset_meta) if old_asset_meta.is_file() else None)
            rows.append(dict(chestId=chest, resource='Dungeons/Chests/' + name, source=address, guid=asset_guid,
                             animations=list(data['animations']), binary_sha256=hashlib.sha256(binary).hexdigest(), scale=fields['scale'], defaultMix=fields['defaultMix'],
                             bones=len(data['bones']), slots=len(data['slots']),
                             reference_binary=identity(binary_path), reference_atlas=identity(atlas_path)))
            print('Staged current chest:', chest, rows[-1]['animations'], flush=True)

        selection, = [row for row in recovered['prefabs'] if row['name']=='DailyDungeonEndPanelItem']
        row_source = work / 'current-dungeon-native' / selection['output']
        if identity(row_source)['sha256'] != selection['output_sha256']:
            raise ValueError('Current recovered settlement row changed')
        native = json.loads(row_source.read_bytes())
        docs = native['documents']
        row, = [docs[str(item['nativeFileID'])]['MonoBehaviour'] for item in native['scripts'] if item['type']=='DailyDungeonEndPanelItem']
        transforms = {str(key): next(iter(doc.values())) for key, doc in docs.items() if next(iter(doc)) in ('Transform', 'RectTransform')}
        root, = [key for key, value in transforms.items() if value['m_GameObject']['fileID']==native['root']]
        target = str(row['mAwardSlotRoot']['fileID'])
        path = []
        while target != root:
            parent = str(transforms[target]['m_Father']['fileID'])
            path.append(next(index for index, child in enumerate(transforms[parent]['m_Children']) if str(child['fileID'])==target))
            target = parent
        row_config = dict(awardRoot='/'.join(map(str, reversed(path))), showInterval=row['mAwardShowInterval'],
                          scrollMinCount=row['mAwardScrollMinCount'], defaultSlotScale=row['mDefaultAwardSlotScale'])
        previous_catalog = json.loads((old_root/'catalog.json').read_bytes())
        if previous_catalog['row'] != row_config:
            raise ValueError('Migrate the current complete settlement-row host before changing its layout/interval contract')
        catalog = dict(manifest=apk.version, chests=[{key: value for key, value in row.items() if key in ('chestId','resource','source','guid','animations')} for row in rows],
                       grades=grades, row=row_config)
        write(resource_root+'catalog.json', (json.dumps(catalog,ensure_ascii=False,indent=2)+'\n').encode(), importer='TextScriptImporter',
              token=guid(old_root/'catalog.json.meta'))
        sequence, = [docs[str(item['nativeFileID'])]['MonoBehaviour'] for item in native['scripts'] if item['type']=='SkeletonGraphicAnimSequence']
        graphic = docs[str(sequence['mSkeletonGraphic']['fileID'])]['MonoBehaviour']
        material_guid = graphic['m_Material']['guid']
        original, = [key for key, value in native['external'].items() if value['guid']==material_guid]
        material_obj = binding.original(original)
        binding.objects[material_guid] = material_obj
        material_start = len(binding.queue)
        binding.load(material_guid)
        cursor = material_start
        while cursor < len(binding.queue):
            value = binding.queue[cursor][2]
            cursor += 1
            if isinstance(value,dict): binding.replace(value)
        canonical = {}
        for receipt in (ROOT/'assets/reference/dungeon-ui').glob('current-*-source-manifest.json'):
            document=json.loads(receipt.read_bytes())
            if document.get('manifest')!=apk.version:continue
            for value in document.get('installed_outputs',[]):
                meta=ROOT/value['path']
                if meta.suffix=='.meta' and meta.with_suffix('').is_file():canonical[guid(meta)]=meta.with_suffix('')
        aliases=[]
        old_material=ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/Materials/Spine/SkeletonGraphicDefault.mat'
        for relative, token, value in binding.queue[material_start:]:
            raw=native_bytes(binding.replace(value)) if isinstance(value,dict) else value
            if binding.objects[material_guid].type.name!='Material':raise ValueError('Bind the original chest UI material')
            if token==binding.redirects[material_guid]['guid']:
                write(resource_root+'Materials/SkeletonGraphicDefault.mat',raw,importer='NativeFormatImporter',main_id=2100000,token=guid(Path(str(old_material)+'.meta')))
            elif token in canonical:
                target=canonical[token]
                if target.read_bytes()!=raw:raise ValueError('Current shared chest renderer dependency differs: '+str(target))
                aliases.append(dict(guid=token,canonical=identity(target),meta=identity(Path(str(target)+'.meta'))))
            else:
                kind,={value['type'] for value in binding.proof.values() if value.get('guid')==token}
                file_id={'Shader':4800000,'Texture2D':2800000,'Material':2100000}.get(kind)
                if file_id is None:raise ValueError('Declare the current chest renderer dependency: '+kind)
                write('unity/Assets/Official/Dungeons/Chests/Dependencies/'+relative.as_posix(),raw,
                      importer='ShaderImporter' if kind=='Shader' else 'NativeFormatImporter',main_id=None if kind=='Shader' else file_id,token=token)
        helpers = ['scripts/prepare_current_dungeon_chests.py','scripts/convert_official_skeletons.py','scripts/prepare_partner_native_battle.py',
                   'scripts/prepare_native_character_geometry.py','scripts/prepare_partner_card_native.py','scripts/prepare_current_dungeon_route_resources.py']
        runtime = [ROOT/'unity/Assets/Game/Runtime'/path for path in (
            'Presentation/Home/DailyDungeonChestCatalog.cs', 'Presentation/Home/DailyDungeonResultPlayerRowAdapter.cs',
            'Offline/PartnersUI/PartnerNativeUiPose.cs', 'Offline/PartnersUI/NativeUiAnimationPose.cs',
            'Offline/PartnersUI/PartnerNativeUiActor.cs',
            'Offline/PartnersUI/PartnerNativeUiSkeletonAsset.cs', 'Offline/ProfessionUI/ProfessionNativeUiGraphic.cs',
            'Official/PartnersUI/Detail/SkeletonGraphicAnimSequence.cs')]
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, generator=identity(Path(__file__).resolve()),
                     converters=[identity(ROOT/path) for path in helpers[1:]], inputs=inputs, chests=rows, textures=textures,
                     windows_inputs=binding.inputs, windows_dependencies=binding.proof, current_row=identity(row_source), row_contract=row_config,
                     skeleton_runtime=identity(skeleton_script), outputs=outputs,
                     sequence=sequence, runtime=[identity(path) for path in runtime],
                     renderer_source=inputs.get(original) or dict(source=apk.provenance(material_obj),object_sha256=hashlib.sha256(material_obj.get_raw_data()).hexdigest()),
                     aliases=aliases,previous_folder_meta=identity(Path(str(old_root)+'.meta')),
                     retire=[identity(path) for path in sorted(old_root.iterdir()) if path.is_file()]+[identity(Path(str(old_root)+'.meta')),identity(old_material),identity(Path(str(old_material)+'.meta'))],
                     scope='Current APK-first chest data and verified complete Windows textures staged at generic paths. Exact current row layout/interval compatibility is checked; actor import, original animation sequence, rendering and installation remain pending.')
        (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current chest catalog:',len(rows),'chests;',len(outputs),'files.',flush=True)
    finally:
        recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
