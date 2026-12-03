"""Stage current route fields using the existing strict UI mapping and native images."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk,ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity,work_directory
from prepare_dungeon_ui_bindings import prefab_bindings,route_settings
from recover_current_component_fields import decode_fields
from UnityPy.classes.PPtr import PPtr
from current_component_records import ComponentRecords


def stage(work,discover=False,image_receipt=None):
    work=work_directory(work);source=OfficialSource();cache=source.prepared_path/'native-conversion'
    index=json.loads((work/'current-dungeon-component-index.json').read_bytes())
    if index['manifest']!=source.version or index['source']!=identity(cache/'component-fields-all/source-manifest.json'):
        raise ValueError('Recover current dungeon component selection first')
    records={r['cab'].lower()+':'+r['path_id']:r for r in index['records']};used={};missing={};image_inputs={}
    extra_path=work/'current-dungeon-route-component-index.json'
    extra=json.loads(extra_path.read_bytes())if extra_path.exists()else None
    if not extra or extra['source']!=index['source']:
        reader=ComponentRecords(cache/'component-fields-all/source-manifest.json')
        selected=list(reader.selected(lambda name:name=='DailyDungeonSettings'))
        if reader.metadata['manifest']!=source.version:raise ValueError('Current route settings source differs')
        extra=dict(source=index['source'],records=selected)
        extra_path.write_text(json.dumps(extra,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    records.update({r['cab'].lower()+':'+r['path_id']:r for r in extra['records']})
    class Fields:
        def read(self,obj):
            key=obj.assets_file.name.lower()+':'+str(obj.path_id);row=records[key]
            path=cache/'component-fields-all'/row['fields'];raw=path.read_bytes()
            if hashlib.sha256(raw).hexdigest()!=row['sha256']or hashlib.sha256(obj.get_raw_data()).hexdigest()!=row['raw_sha256']:
                raise ValueError('Current route component changed: '+key)
            used[key]=row
            return decode_fields(json.loads(raw))
    image_path=ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json'if image_receipt is None else Path(image_receipt).resolve()
    if image_receipt is not None and not image_path.is_relative_to(work):raise ValueError('Staged image receipt must be in the owned workspace')
    images=json.loads(image_path.read_bytes())
    if images['manifest']!=source.version:raise ValueError('Current dungeon native images are not installed')
    sprites={r['identity'].lower():r for r in images['sprites']}
    bindings={r['original'].lower():r for r in images['bindings']}
    staged_images={r['path']:ROOT/r['staged']for r in images['outputs']if 'staged'in r}
    def image_binding(_,owner,file_id,path_id):
        obj=PPtr(m_FileID=file_id,m_PathID=path_id,assetsfile=owner).deref()
        key=obj.assets_file.name.lower()+':'+str(obj.path_id)
        if key not in sprites or key not in bindings:
            if not discover:raise ValueError('Recover additional current native route Sprite: '+key)
            missing[key]=dict(original=key,name=obj.read().m_Name,source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
            return dict(pendingOriginal=key)
        sprite=sprites[key];binding=bindings[key]
        payload=staged_images.get(sprite['path'],ROOT/sprite['path'])
        if identity(payload)['sha256']!=sprite['sha256']or hashlib.sha256(obj.get_raw_data()).hexdigest()!=sprite['object_sha256']:
            raise ValueError('Current native route Sprite differs: '+key)
        image_inputs[key]=dict(identity=key,source=sprite['source'],object_sha256=sprite['object_sha256'],payload=identity(payload))
        # Existing logical image keys are stable aliases of the verified current
        # native assets; the path does not identify a historical source payload.
        expected=sprite['expected'];rect=expected['rect']
        return dict(file=binding['key'],sha256=binding['sha256'],guid=binding['guid'],name=expected['name'],
            pixelsPerUnit=expected['ppu'],pivot=[expected['pivot']['x']/rect['width'],expected['pivot']['y']/rect['height']],
            border=[expected['border'][axis]for axis in 'xyzw'],
            source=dict(binding['source'],kind='Sprite',object_sha256=sprite['object_sha256']))
    folder=work/'current-dungeon-route';folder.mkdir(parents=True,exist_ok=True);prefabs=[];inputs=[]
    with Apk.current()as apk:
        for name in ('DailyDungeonBigMapDialog','DailyDungeonBigMapRoomItem','DailyDungeonGradeItem'):
            data,original=prefab_bindings(apk,Fields(),None,name,'prefabs_ui_dailydungeon','/'+name+'.prefab',sprite_resolver=image_binding)
            data['manifest']=source.version;prefabs.append(data);inputs.append(dict(name=name,source=original))
            print('Staged current route fields:',name,len(data['transforms']),'transforms,',len(data['images']),'images.',flush=True)
        recovery_path=work/'current-dungeon-data/source-manifest.json';recovery=json.loads(recovery_path.read_bytes())
        installed=json.loads((ROOT/'assets/reference/dungeons-runtime-source-manifest.json').read_bytes())
        if recovery['manifest']!=source.version or installed['recovery']!=recovery:raise ValueError('Use the verified installed dungeon entrance fields')
        template={r['type'].removeprefix('Common.'):r['fields']for f in recovery['entry_fragments']for r in f['components']if r['entity']==6103}
        binding_path=ROOT/'unity/Assets/StreamingAssets/Dungeons/UI/official-bindings.json'
        installed_bindings=json.loads(binding_path.read_bytes())
        private_dialog,=[p for p in installed_bindings['prefabs'] if p['name']=='DailyDungeonDialogPrivateMap']
        styles,style_source=route_settings(apk,Fields(),None,[*prefabs,private_dialog],sprite_resolver=image_binding,
            code_root=source.prepared_path/'official-code',display_template=template,display_source=dict(recovery=identity(recovery_path),entity=6103))
    output=folder/'bindings.json';output.write_text(json.dumps(dict(manifest=source.version,prefabs=prefabs,routeStyles=styles),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    code=source.prepared_path/'official-code'
    code_inputs=[code/'client-source'/(name+'.cs')for name in ('DailyDungeonBigMapDialog','DailyDungeonBigMapRoomItem',
        'DailyDungeonRoomItem','DailyDungeonGradeItem','DailyDungeonBigMapDialogGradeGrid','DailyDungeonSettings')]
    code_inputs.extend(code/'common-source/Common'/(name+'.cs')for name in ('BattleResultGradeType','DailyDungeonDifficulty'))
    source.verify_code_files(code_inputs)
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,components=list(used.values()),
        image_catalog=identity(staged_images.get('unity/Assets/Official/Dungeons/Resources/Dungeons/Images/catalog.json',
            ROOT/'unity/Assets/Official/Dungeons/Resources/Dungeons/Images/catalog.json')),
        image_source_manifest=image_path.relative_to(ROOT).as_posix(),image_inputs=list(image_inputs.values()),
        output=identity(output),generator=identity(Path(__file__).resolve()),
        mapper=identity(ROOT/'scripts/prepare_dungeon_ui_bindings.py'),
        route_styles=style_source,missing_sprites=list(missing.values()),complete=not missing,
        official_code=[identity(path)for path in code_inputs],
        scope='Current route component fields staged only. Native hierarchy, referenced resources, route styles, original behaviour comparison and actual UI validation must pass before installation.')
    (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return proof


def package_appearance(work):
    work=work_directory(work);proof=stage(work);folder=work/'current-dungeon-route'
    data=json.loads((folder/'bindings.json').read_bytes())
    if not proof['complete']:raise ValueError('Recover all current appearance images first')
    outputs=[]
    def write(target,text):
        staged=folder/'appearance-staged'/target.relative_to(ROOT)
        staged.parent.mkdir(parents=True,exist_ok=True)
        staged.write_bytes(text.replace('\r\n','\n').replace('\n','\r\n').encode())
        outputs.append(dict(path=target.relative_to(ROOT).as_posix(),previous=identity(target),staged=identity(staged)))
    target=ROOT/'unity/Assets/StreamingAssets/Dungeons/UI/official-bindings.json'
    document=json.loads(target.read_bytes());document['routeStyles']=data['routeStyles']
    document['artwork']=data['routeStyles']['artwork']
    document['routeStylesManifest']=document['artworkManifest']=data['manifest']
    write(target,json.dumps(document,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    target=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonUiBindingModule.cs'
    text=target.read_text('utf-8-sig')
    before='            if (document.artwork != null) artwork = document.artwork;'
    after='''            if (document.artwork != null)
            {
                if (document.artworkManifest != "911_156995")
                    throw new FormatException("Official dungeon artwork source differs.");
                artwork = document.artwork;
            }'''
    if before not in text and after not in text:raise ValueError('Review independently changed dungeon artwork loader')
    text=text.replace(before,after).replace('public string manifest, imagesManifest;','public string manifest, imagesManifest, artworkManifest;')
    write(target,text)
    target=ROOT/'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonUiBindingRuntime.cs'
    text=target.read_text('utf-8-sig').replace('public string manifest, imagesManifest;','public string manifest, imagesManifest, routeStylesManifest;')
    before='document?.manifest != "884_156692" || document.imagesManifest != "911_156995"'
    after=before+' || document.routeStylesManifest != "911_156995"'
    if before not in text:raise ValueError('Review independently changed route style loader')
    if after not in text:text=text.replace(before,after)
    write(target,text)
    result=dict(manifest=data['manifest'],apk_sha256=proof['apk_sha256'],preparation=proof,outputs=outputs,
        generator=identity(Path(__file__).resolve()),
        scope='Current original appearance/style configuration and source guards only. Retained prefab layout/behaviour source manifests remain unchanged.')
    (folder/'appearance-source-manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged current appearance configuration for',len(document['artwork']),'dungeons and exact production source guards.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--discover',action='store_true');parser.add_argument('--image-receipt',type=Path)
    parser.add_argument('--package-appearance',action='store_true');args=parser.parse_args()
    if args.package_appearance:package_appearance(args.work.resolve())
    else:stage(args.work.resolve(),args.discover,args.image_receipt)
