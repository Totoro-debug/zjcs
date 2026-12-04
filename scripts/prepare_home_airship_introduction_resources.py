"""Stage the complete original season-100 introduction and its native dependencies."""
import argparse,inspect
import sys, json, hashlib, uuid, subprocess, shutil
from pathlib import Path
from official_apk import Apk,ROOT
from official_source import OfficialSource
from current_native_ui_recovery import recover_roots
from prepare_current_partner_native import PartnerNativeRecovery
from prepare_current_battle_hud import identity
from native_spine_assets import NativeSpineBinding
from prepare_current_npc_skill_icons import SkillIconResources
from home_native_prefab import register_script
from official_manifest import read_asset_manifest
from prepare_partner_card_native import guid
from prepare_current_partner_native import identity as object_identity, documents
from npc_travel_language import language
from UnityPy.classes.PPtr import PPtr
import prepare_current_dungeon_controls as controls
from home_native_assets import install_staged_assets

RECEIPT=ROOT/'assets/reference/home-airship-introductions-source-manifest.json'
DESTINATIONS=(ROOT/'unity/Assets/Official/Home/Airship/Introductions',
 ROOT/'unity/Assets/Game/Resources/HomeAirship/Introductions')
RESOURCE_PARENT=DESTINATIONS[1].parent

class IntroductionResources(NativeSpineBinding,SkillIconResources):
 def original_asset(self,obj):
  key=object_identity(obj)
  if key in self.original_refs:return self.original_refs[key]
  result=super().original_asset(obj)
  old=result['guid']
  token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:home-airship-native-introduction:original:'+old).hex
  result['guid']=token
  self.queue=[(path,token if guid==old else guid,data)for path,guid,data in self.queue]
  self.proof[key]['guid']=token
  self.script_guids.discard(old);self.script_guids.add(token)
  return result
 def load(self,source_guid):
  obj=self.objects.get(source_guid)
  if obj is not None and obj.type.name=='AnimatorController':return super(NativeSpineBinding,self).load(source_guid)
  return super().load(source_guid)
 def register_scripts(self):
  super().register_scripts()
  mapping={
   'Zjcs.Offline.HomeAirshipUI.OfflineHomeAirshipIntroductionAssets':ROOT/'scripts/templates/home_airship_introductions/OfflineHomeAirshipIntroductionAssets.cs',
   'Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog':ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs',
   'Zjcs.Offline.NativeSpine.NativeSpineAppearanceCatalog':ROOT/'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineAppearanceCatalog.cs',
   'Zjcs.Offline.NativeSpine.NativeSpineUiGraphicAdapter':ROOT/'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineUiGraphicAdapter.cs',
   'MultiLanguageImage':ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageImage.cs',
   'MultiLanguageUIMesh':ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/WorldMultiLanguageUIMesh.cs',
   'UIMesh':ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/UIMesh.cs',
   'Spine.Unity.SkeletonGraphic':ROOT/'unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonGraphic.cs',
   'AppearanceSystem.AppearanceUILite':ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/AppearanceUILite.cs',
   'ItemListTypeMultiText':ROOT/'unity/Assets/Game/Runtime/Official/ItemFilterListUI/ItemListTypeMultiText.cs',
   'UGUIJszx.VerticalLayoutGroupJSZX':ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/VerticalLayoutGroupJSZX.cs'}
  for name,path in mapping.items():register_script(self,name,path)
 def prepare_documents(self,docs,data):
  next_id=max(map(int,docs))+1
  if next_id+len(data['scripts'])>=2**63:raise ValueError('Native UI adapter IDs exceed Unity serialized IDs')
  self.native_adaptations=getattr(self,'native_adaptations',[])
  apk=self.recovery.apk
  manifest=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive))
  config_row,=[entry for entry in manifest if entry['path'].endswith('/AppearanceConfig.asset')]
  config_obj=apk.asset(config_row['bundle'],config_row['path'])
  skeleton_paths=self.recovery.fields(config_obj)['mAppearanceSkeletonPaths']
  self.appearance_config=self.original_asset(config_obj)
  self.appearance_loaders={}
  self.appearance_textures={}
  self.add_texture_cache(self.cache)
  for row in data['scripts']:
   if row['type']!='AppearanceUILite':continue
   fields=docs[str(row['nativeFileID'])]['MonoBehaviour']
   graphic=docs[str(fields['SkeletonGraphic']['fileID'])]['MonoBehaviour']
   asset=self.objects[graphic['skeletonDataAsset']['guid']]
   native_path=self.native_path(graphic['skeletonDataAsset']['guid'],asset)
   config_entry,=[entry for entry in skeleton_paths if entry['Path']+'/'+entry['SkeletonName']+'_SkeletonData.asset'=='Assets/'+native_path.relative_to(self.native).as_posix()]
   name=config_entry['SkeletonName']
   resolution={0:'None',1:'Low',2:'High'}[fields['LevelOfResolution']]
   loader_path=config_entry['Path']+'/'+name+'_TextureLoader_'+resolution+'.asset'
   if loader_path not in self.appearance_loaders:
    loader_row,=[entry for entry in manifest if entry['path']==loader_path]
    loader=apk.asset(loader_row['bundle'],loader_row['path'])
    loader_native=self.native/loader_path.removeprefix('Assets/')
    loader_guid=guid(Path(str(loader_native)+'.meta'))
    self.objects[loader_guid]=loader
    loader_pointer=self.load(loader_guid)
    loader_data=next(value for _,token,value in self.queue if token==loader_pointer['guid'])
    self.replace(loader_data)
    loader_fields=self.recovery.fields(loader)
    atlas=PPtr(**loader_fields['atlasAsset'],assetsfile=loader.assets_file).deref()
    atlas_proof=self.proof[object_identity(atlas)]
    self.appearance_loaders[loader_path]=dict(Path=loader_path,Asset=loader_pointer,atlas=dict(fileID=11400000,guid=atlas_proof['guid'],type=2))
    for mapping in loader_fields['placeholderMap']:
     for field_name in ('targetTextureReference','dyeTextureReference'):
      ref=mapping[field_name].get('AssetReference')
      texture_guid=ref.get('mAssetGuid') if ref else None
      if not texture_guid or texture_guid in self.appearance_textures:continue
      texture_row,=[entry for entry in manifest if entry['guid']==texture_guid]
      texture_obj=apk.asset(texture_row['bundle'],texture_row['path'])
      self.objects[texture_guid]=texture_obj
      pointer=self.load(texture_guid)
      queue_index,=[index for index,(_,token,_)in enumerate(self.queue)if token==pointer['guid']]
      old,token,payload=self.queue[queue_index]
      target=Path('Resources/HomeAirship/IntroductionTextures')/old.name
      self.queue[queue_index]=(target,token,payload)
      self.proof[object_identity(texture_obj)]['output']=target.as_posix()
      self.appearance_textures[texture_guid]=dict(Guid=texture_guid,Resource='HomeAirship/IntroductionTextures/'+target.stem)

   owner=graphic['m_GameObject']['fileID']
   docs[str(next_id)]={'MonoBehaviour':dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},
    m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},m_GameObject={'fileID':owner},m_Enabled=1,
    m_EditorHideFlags=0,m_Script=self.scripts['Zjcs.Offline.NativeSpine.NativeSpineUiGraphicAdapter'],
    m_Name='',m_EditorClassIdentifier='',source=dict(fields['SkeletonGraphic']),skeletonDataName=name)}
   docs[str(owner)]['GameObject']['m_Component'].append({'component':{'fileID':next_id}})
   self.native_adaptations.append(dict(operation='Bind the original native SkeletonGraphic through its application interface.',
    appearance=row['nativeFileID'],original_graphic=fields['SkeletonGraphic'],adapter=next_id,skeleton_name=name))
   fields['SkeletonGraphic']={'fileID':next_id};next_id+=1
  catalog_script=ROOT/'unity/Assets/Game/Runtime/Offline/NativeSpine/NativeSpineAppearanceCatalog.cs'
  catalog_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:home-airship-native-introduction:appearance-catalog').hex
  catalog_fields=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},
   m_GameObject={'fileID':0},m_Enabled=1,m_EditorHideFlags=0,m_Script=dict(fileID=11500000,guid=guid(Path(str(catalog_script)+'.meta')),type=3),
   m_Name='AirshipIntroductionAppearanceCatalog',m_EditorClassIdentifier='',Config=self.appearance_config,
   Assets=[dict(Path=value['Path'],Asset=value['Asset'])for value in self.appearance_loaders.values()],
   Textures=list(self.appearance_textures.values()),Atlases=[value['atlas']for value in self.appearance_loaders.values()])
  self.queue.append((Path('Resources/HomeAirship/IntroductionAppearance.asset'),catalog_guid,{11400000:{'MonoBehaviour':catalog_fields}}))
  self.script_guids.add(catalog_guid)
  self.proof['airship-introduction-appearance-catalog']=dict(type='MonoBehaviour',guid=catalog_guid,output='Resources/HomeAirship/IntroductionAppearance.asset')


  image_entries=[];aliases=[];self.language_sprite_sources=[]
  keys={docs[str(row['nativeFileID'])]['MonoBehaviour']['mKey'] for row in data['scripts'] if row['type']in('MultiLanguageImage','MultiLanguageUIMesh')}
  for key in sorted(keys):
   address='Language/zh_CN/'+key
   asset_row,=[entry for entry in manifest if entry['address']==address]
   sprite,=[pointer.deref() for path,pointer in apk.container(asset_row['bundle']) if path==asset_row['path'] and pointer.deref().type.name=='Sprite']
   render_key,render_id=self.recovery.fields(sprite)['m_RenderDataKey']
   render_guid=''.join(format(render_key['data['+str(index)+']'],'08x')[::-1] for index in range(4))
   if render_guid!=asset_row['guid']:raise ValueError('Original language sprite identity differs from its current manifest')
   name_key=self.name_key(sprite.read(check_read=False).m_Name)
   candidates=[]
   for name in [name_key]+[name_key+str(index)for index in range(100)]:
    for candidate in self.by_name.get(name,[]):
     if candidate.suffix!='.asset':continue
     exported=documents(candidate.read_text('utf8'))
     if len(exported)==1 and next(iter(exported.values())).get('Sprite',{}).get('m_RenderDataKey')=={render_guid:render_id}:candidates.append(candidate)
   native,=candidates
   source_guid=guid(Path(str(native)+'.meta'))
   if source_guid in self.objects and object_identity(self.objects[source_guid])!=object_identity(sprite):raise ValueError('Current language sprite alias conflicts')
   self.objects[source_guid]=sprite
   sprite_pointer=self.load(source_guid)
   image_entries.append(dict(Path=address,AssetGuid=asset_row['guid'],Asset=sprite_pointer))
   aliases.append(dict(Path=asset_row['path'],Address=address))
   self.language_sprite_sources.append(dict(manifest_asset=asset_row,source=apk.provenance(sprite),original=object_identity(sprite),pointer=sprite_pointer))
  image_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:home-airship-native-introduction:language-images').hex
  image_script=ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
  image_fields=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},
   m_GameObject={'fileID':0},m_Enabled=1,m_EditorHideFlags=0,m_Script=dict(fileID=11500000,guid=guid(Path(str(image_script)+'.meta')),type=3),
   m_Name='AirshipIntroductionLanguageImages',m_EditorClassIdentifier='',Entries=image_entries)
  self.queue.append((Path('IntroductionLanguageImages.asset'),image_guid,{11400000:{'MonoBehaviour':image_fields}}))
  self.script_guids.add(image_guid)
  self.proof['airship-introduction-language-images']=dict(type='MonoBehaviour',guid=image_guid,output='IntroductionLanguageImages.asset')
  text_keys={docs[str(row['nativeFileID'])]['MonoBehaviour']['myKey']for row in data['scripts']if row['type']=='MultiLanguageText'}-{'',None}
  text_keys.update(('ui_airship_billboard_repaired','activity_entry_LinkageActivityPreview_100_subTitle'))
  self.inputs.update(apk.source.verify_code_files([apk.source.prepared_path/'official-code'/path
   for path in ('common-source/Common/LanguageUtils.cs','client-source/AirShipBanner.cs')]))
  texts,text_inputs=language(text_keys,apk.source)
  missing=text_keys-texts.keys()
  if any(not key.isdecimal() for key in missing):raise ValueError('Recover original introduction text: '+str(missing))
  fallback_source=apk.source.prepared_path/'official-code/framework-firstpass-source/Framework/LocalizationTextService.cs'
  self.inputs.update(apk.source.verify_code_files([fallback_source]))
  self.native_adaptations.append(dict(operation='Preserve original numeric keys through LocalizationTextService.GetMissingKeyText.',keys=sorted(missing)))

  self.language_texts=texts;self.language_text_sources=text_inputs
  self.native_adaptations.append(dict(operation='Bind current native introduction language text and sprites.',sprites=self.language_sprite_sources,text_sources=text_inputs))
  assets_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:home-airship-native-introduction:assets').hex
  prefab_guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:home-airship-native-introduction:FirstSeasonPreviewPanel').hex
  self.script_guids.add(prefab_guid)
  page=dict(ActivityId=100,Prefab=dict(fileID=data['root'],guid=prefab_guid,type=3),Appearance=dict(fileID=11400000,guid=catalog_guid,type=2),
   Images=dict(fileID=11400000,guid=image_guid,type=2),Aliases=aliases,Texts=[dict(Key=key,Value=value)for key,value in sorted(texts.items())])
  assets_fields=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},
   m_GameObject={'fileID':0},m_Enabled=1,m_EditorHideFlags=0,m_Script=self.scripts['Zjcs.Offline.HomeAirshipUI.OfflineHomeAirshipIntroductionAssets'],
   m_Name='AirshipIntroductionAssets',m_EditorClassIdentifier='',Manifest=apk.version,Pages=[page])
  self.queue.append((Path('Resources/HomeAirship/IntroductionAssets.asset'),assets_guid,{11400000:{'MonoBehaviour':assets_fields}}))
  self.script_guids.add(assets_guid)
  self.proof['airship-introduction-assets']=dict(type='MonoBehaviour',guid=assets_guid,output='Resources/HomeAirship/IntroductionAssets.asset')
 def new_prefab_metadata(self,name,data):
  return ('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:home-airship-native-introduction:'+name).hex+'\nPrefabImporter:\n  externalObjects: {}\n').encode()
 def asset_guid(self,source_guid):return uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:home-airship-native-introduction:'+source_guid).hex


def stage(work):
 source=OfficialSource();cache=source.prepared_path/'native-conversion'
 if not (work/'native-introductions/source-manifest.json').exists():recover_roots(work,[('FirstSeasonPreviewPanel','defaultpackage_assets_prefabs_ui_seasonactivity_season1.bundle','Prefabs/UI/SeasonActivity/Season1/Preview/FirstSeasonPreviewPanel.prefab')],folder_name='native-introductions')
 selected=json.loads((work/'native-introductions/component-index.json').read_bytes())
 assert selected['source']==identity(cache/'component-fields-all/source-manifest.json')
 r=object.__new__(PartnerNativeRecovery);r.apk=Apk.current();r.cache=cache
 r.native=cache/'native-export/ExportedProject/Assets';r.export_name='native-export'
 r.field_cache=cache/'component-fields-all';r.schema_managed=cache/'inputs/Managed'
 r.cached={row['cab'].lower()+':'+row['path_id']:row for row in selected['records']}
 r.typed={};r.schemas=None
 proof=json.loads((work/'native-introductions/source-manifest.json').read_bytes())
 font_proof=json.loads((ROOT/'assets/reference/dungeon-ui/current-leave-source-manifest.json').read_bytes())
 row,=[row for row in font_proof['installed_outputs'] if row['path'].endswith('/Confirmation/LanguageFont.asset')]
 digest=row['sha256'];font=(ROOT/row['path']).read_bytes()
 if hashlib.sha256(font).hexdigest()!=digest:
  git_dir=Path(subprocess.check_output(['git','rev-parse','--absolute-git-dir'],cwd=ROOT,text=True).strip())
  font=(git_dir/'lfs/objects'/digest[:2]/digest[2:4]/digest).read_bytes()
 assert hashlib.sha256(font).hexdigest()==digest
 controls.open_current_recovery=lambda _:(r,proof)
 arguments=dict(names=('FirstSeasonPreviewPanel',),folder_name='native-introduction-bindings',resources=IntroductionResources,
  recovered_folder='native-introductions',resource_folder='HomeAirship/Introductions',
  dependency_root='unity/Assets/Official/Home/Airship/Introductions')
 if hashlib.sha256((ROOT/row['path']).read_bytes()).hexdigest()!=digest:
  if 'font_source_bytes' not in inspect.signature(controls.stage).parameters:
   raise ValueError('The live font differs from its verified source; preserve it and stage against a clean source checkout.')
  arguments['font_source_bytes']=font
 controls.stage(work,**arguments)
 proof_path=work/'native-introduction-bindings/source-manifest.json'
 staged=json.loads(proof_path.read_bytes())
 staged['native_entry']=entry_sources()
 proof_path.write_text(json.dumps(staged,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')


def entry_sources():
 path=ROOT/'assets/reference/home-airship-native-source-manifest.json'
 furniture=json.loads(path.read_bytes());apk=Apk.current()
 try:
  if furniture['manifest']!=apk.version:raise ValueError('Use current native Airship bodies')
  bundle=furniture['recovery']['prefabs'][0]['originalSource']['bundle']
  objects={object_identity(obj):obj for obj in apk.objects(bundle)}
  skins=[]
  for prefab in furniture['prefabs']:
   native=ROOT/prefab['prefab']
   if hashlib.sha256(native.read_bytes()).hexdigest()!=furniture['outputs'][prefab['prefab']]:
    raise ValueError('Preserve changed native Airship body: '+prefab['prefab'])
   docs=documents(native.read_text('utf8'))
   mapped={str(file_id):key for key,file_id in furniture['selections'][prefab['name']]['objects'].items()}
   banners=[value['MonoBehaviour']for value in docs.values()if 'mBannerSlot'in value.get('MonoBehaviour',{})]
   targets=[]
   for banner in banners:
    for target in banner['mTouchList']:
     obj=objects[mapped[str(target['fileID'])]];original=obj.read(check_read=False)
     native_target=docs[target['fileID']]['GameObject']
     if original.m_IsActive or native_target['m_IsActive'] or original.m_Name!=native_target['m_Name']:
      raise ValueError('Recheck original Airship billboard touch activation')
     targets.append(dict(file_id=target['fileID'],original_active=False,source=apk.provenance(obj),
      object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest()))
   skins.append(dict(prefab=prefab['name'],banner_count=len(banners),targets=targets))
  return dict(furniture_source=identity(path),skins=skins,
   adaptation='For confirmed permanent introductions, enable the original inactive touch target only after repair and while a bound activity banner is displayed; preserve native geometry and click dispatch. Skins without an original banner keep that hierarchy.')
 finally:apk.close()


def install(work):
 work=controls.work_directory(work)
 folder=work/'native-introduction-bindings'
 proof=json.loads((folder/'source-manifest.json').read_bytes())
 source=OfficialSource()
 if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:
  raise ValueError('Install introductions from the selected official source')
 previous=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
 if previous and (previous['manifest']!=proof['manifest'] or previous['apk_sha256']!=proof['apk_sha256']):
  raise ValueError('Preserve introductions installed from another source')
 installed={}
 groups={destination:{}for destination in DESTINATIONS}
 # Check the whole stage before installing any of its resource groups.
 for row in proof['outputs']:
  path=(ROOT/row['path']).resolve();staged=ROOT/row['staged']['path']
  destination,=[base for base in DESTINATIONS if path.is_relative_to(base)]
  if not staged.resolve().is_relative_to(folder.resolve()):
   raise ValueError('Introduction staging escaped its owned folder')
  if hashlib.sha256(staged.read_bytes()).hexdigest()!=row['staged']['sha256']:
   raise ValueError('Staged introduction changed: '+row['path'])
  if path.exists() and path.read_bytes()!=staged.read_bytes():
   if hashlib.sha256(path.read_bytes()).hexdigest()!=previous.get('outputs',{}).get(row['path']):
    raise ValueError('Preserve different installed introduction: '+row['path'])
  relative=path.relative_to(destination).as_posix()
  groups[destination][relative]=row['staged']['sha256']
 if previous:
  backup=work/'previous-introduction-assets'/uuid.uuid4().hex
  for relative,expected in {**previous['outputs'],RECEIPT.relative_to(ROOT).as_posix():hashlib.sha256(RECEIPT.read_bytes()).hexdigest()}.items():
   path=ROOT/relative;target=backup/relative
   if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
    raise ValueError('Installed introduction changed before backup: '+relative)
   target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,target)
   if hashlib.sha256(target.read_bytes()).hexdigest()!=expected:
    raise ValueError('Introduction backup failed: '+relative)
 for destination,outputs in groups.items():
  # Both groups retain their staged relative paths; the shared installer checks
  # global GUID collisions and creates stable folder metadata.
  relative=destination.relative_to(ROOT)
  installed.update(install_staged_assets(work,folder/'staged'/relative,outputs,destination,
   'home-airship-introductions',previous_outputs=previous.get('outputs',{})))
 meta=Path(str(RESOURCE_PARENT)+'.meta')
 if not meta.exists():
  token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:home-airship-introductions:folder:'+RESOURCE_PARENT.relative_to(ROOT).as_posix()).hex
  meta.write_text('fileFormatVersion: 2\nguid: '+token+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n',encoding='utf8',newline='\n')
 installed[meta.relative_to(ROOT).as_posix()]=hashlib.sha256(meta.read_bytes()).hexdigest()
 attributes=DESTINATIONS[0]/'.gitattributes'
 raw=b'** -text\n'
 if attributes.exists() and attributes.read_bytes()!=raw:
  raise ValueError('Preserve changed introduction resource attributes')
 attributes.write_bytes(raw)
 installed[attributes.relative_to(ROOT).as_posix()]=hashlib.sha256(raw).hexdigest()
 proof['outputs']=installed
 for prefab in proof['prefabs']:
  prefab['source']={'sha256':prefab['source']['sha256']}
  for key in ('output','subtree'):prefab['selection'].pop(key,None)
 proof['generator']=identity(Path(__file__))
 proof['scope']='Original season-100 native introduction and resource closure; formal activities and other introduction pages remain separate.'
 RECEIPT.parent.mkdir(parents=True,exist_ok=True)
 RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
 verify()


def verify():
 proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
 if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:
  raise ValueError('Installed introductions use another official source')
 for relative,expected in proof['outputs'].items():
  path=ROOT/relative
  if path!=Path(str(RESOURCE_PARENT)+'.meta') and not any(path.is_relative_to(base) or path==Path(str(base)+'.meta') for base in DESTINATIONS):
   raise ValueError('Unexpected introduction output scope: '+relative)
  if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
   raise ValueError('Installed introduction changed: '+relative)
 for row in proof['images']:
  if identity(ROOT/row['path'])!=row:raise ValueError('Shared introduction image changed: '+row['path'])
 print('HOME_AIRSHIP_INTRODUCTIONS_VERIFIED:',len(proof['outputs']),'files',flush=True)


if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--work',type=Path)
 action=parser.add_mutually_exclusive_group()
 action.add_argument('--install',action='store_true')
 action.add_argument('--verify',action='store_true')
 args=parser.parse_args()
 if args.verify:verify()
 elif args.work is None:parser.error('--work is required to stage or install')
 elif args.install:install(args.work.resolve())
 else:stage(args.work.resolve())
