"""Stage exact current static dependencies of the recovered dungeon route prefabs."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid

from official_apk import Apk,ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from prepare_current_battle_hud import identity,work_directory
from prepare_current_partner_native import PartnerNativeRecovery,documents
from prepare_partner_card_native import PartnerCardBinding,Dumper,guid as asset_meta_guid,script_id
from UnityPy.enums import ClassIDType
from UnityPy.classes.PPtr import PPtr
import yaml


class DungeonResources(PartnerCardBinding):
    def __init__(self,*args,runtime_scripts=None,**kwargs):
        self.runtime_scripts=runtime_scripts or {};super().__init__(*args,**kwargs)
    def replace(self,value):
        result=super().replace(value)
        if isinstance(result,dict):
            for key in ('m_Name','m_EditorClassIdentifier'):
                if key in result and result[key]is None:result[key]=''
        if isinstance(result,dict)and 'Material'in result:
            material=result['Material'];properties=material['m_SavedProperties']
            for key in ('m_TexEnvs','m_Ints','m_Floats','m_Colors'):
                if isinstance(properties.get(key),dict):properties[key]=[{name:entry}for name,entry in properties[key].items()]
            if material.get('m_LockedProperties')is None:material['m_LockedProperties']=''
        return result

    def register_scripts(self):
        super().register_scripts()
        for name in ('SkeletonDataAsset','SpineAtlasAsset'):
            path=ROOT/'unity/Assets/Spine/Runtime/spine-unity/Asset Types'/(name+'.cs')
            pointer=dict(fileID=11500000,guid=asset_meta_guid(Path(str(path)+'.meta')),type=3)
            full='Spine.Unity.'+name;self.scripts[full]=pointer;self.class_ids[script_id('Spine.Unity',name)]=pointer
            self.script_guids.add(pointer['guid'])
            self.script_sources[full]=dict(path=path.relative_to(ROOT).as_posix(),pointer=pointer,
                sha256=identity(path)['sha256'],meta_sha256=identity(Path(str(path)+'.meta'))['sha256'])
        aliases={'SpineAnimationSplitBinarySO':ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/SpineAnimationSplitBinarySO.cs'}
        aliases.update(self.runtime_scripts)
        for full,path in aliases.items():
            namespace,_,name=full.rpartition('.');pointer=dict(fileID=11500000,guid=asset_meta_guid(Path(str(path)+'.meta')),type=3)
            self.scripts[full]=pointer;self.class_ids[script_id(namespace,name)]=pointer;self.script_guids.add(pointer['guid'])
            self.script_sources[full]=dict(path=path.relative_to(ROOT).as_posix(),pointer=pointer,sha256=identity(path)['sha256'],
                meta_sha256=identity(Path(str(path)+'.meta'))['sha256'])

    def asset_guid(self,source_guid):
        return hashlib.md5(('zjcs:dungeon-current:'+source_guid).encode()).hexdigest()

    def bind_high_atlas_textures(self):
        """Apply the original High loader's exact material assignments locally."""
        apk=self.recovery.apk
        assets=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive))
        def locate(path):
            row,=[r for r in assets if r['path']==path]
            return apk.asset(row['bundle'],row['path'])
        config_row,=[r for r in assets if r['path'].endswith('/AppearanceConfig.asset')]
        config_obj=locate(config_row['path']);config=self.recovery.fields(config_obj)
        base,=[r['Path']for r in config['mAppearanceSkeletonPaths']if r['SkeletonName']=='npc_middle_model']
        loader_path=base+'/npc_middle_model_TextureLoader_High.asset'
        loader_obj=locate(loader_path);loader=self.recovery.fields(loader_obj)
        if loader['LevelOfResolution']!=2:raise ValueError('Current route requires original High UI textures')
        mappings={};by_guid={r['guid']:r for r in assets if r['guid']}
        for row in loader['placeholderMap']:
            obj=PPtr(**row['placeholderTexture'],assetsfile=loader_obj.assets_file).deref()
            key=obj.assets_file.name.lower()+':'+str(obj.path_id)
            if key in mappings:raise ValueError('Duplicate current atlas placeholder mapping')
            mappings[key]=row
        material_proof=[]
        material_rows=[(key,row)for key,row in self.proof.items()if row['type']=='Material'and'npc_middle_model/Materials/'in row.get('output','')]
        for key,record in material_rows:
            obj=self.original(key);source=self.recovery.fields(obj)
            environments=source['m_SavedProperties']['m_TexEnvs']
            if isinstance(environments,list):environments=dict(environments)
            main=environments['_MainTex']['m_Texture']
            placeholder=PPtr(**main,assetsfile=obj.assets_file).deref()
            placeholder_key=placeholder.assets_file.name.lower()+':'+str(placeholder.path_id)
            mapping=mappings[placeholder_key]
            _,_,docs=next(item for item in self.queue if item[0].as_posix()==record['output'])
            material=next(iter(docs.values()))['Material'];properties=material['m_SavedProperties']['m_TexEnvs']
            if isinstance(properties,list):properties={k:v for r in properties for k,v in r.items()}
            assignments=[]
            for field,property_name in (('targetTextureReference','_MainTex'),('dyeTextureReference','_DyeTex')):
                guid=mapping[field]['AssetReference']['mAssetGuid']
                if not guid:continue
                row=by_guid[guid];target=locate(row['path'])
                if target.type.name!='Texture2D':raise ValueError('Original High atlas target is not a texture')
                self.objects[guid]=target;pointer=self.load(guid);self.script_guids.add(pointer['guid'])
                environment=properties.setdefault(property_name,dict(m_Texture=dict(fileID=0),m_Scale=dict(x=1,y=1),m_Offset=dict(x=0,y=0)))
                environment['m_Texture']=pointer
                assignments.append(dict(property=property_name,asset_guid=guid,address=row['path'],source=apk.provenance(target),
                    object_sha256=hashlib.sha256(target.get_raw_data()).hexdigest(),pointer=pointer))
            material['m_SavedProperties']['m_TexEnvs']=properties
            material_proof.append(dict(material=key,placeholder=placeholder_key,assignments=assignments))
        if len(material_proof)!=len(mappings):raise ValueError('Complete current atlas High texture membership: '+str(len(material_proof))+' materials / '+str(len(mappings))+' mappings')
        return dict(config=dict(source=apk.provenance(config_obj),fields=config),loader=dict(address=loader_path,
            source=apk.provenance(loader_obj),object_sha256=hashlib.sha256(loader_obj.get_raw_data()).hexdigest(),fields=loader),materials=material_proof,
            operation='Apply the original High loader CreateTextureRequest assignments eagerly for local UI atlas materials; preserve all original texture bytes, properties and source GUID mappings.')

    def load(self,source_guid):
        if source_guid in self.redirects:return self.redirects[source_guid]
        obj=self.objects.get(source_guid)
        if obj is not None and obj.type.name=='AnimatorController':return self.controller(source_guid,obj)
        if obj is None or obj.type.name!='TextAsset':return super().load(source_guid)
        path=self.native_path(source_guid,obj);raw=path.read_bytes();relative=path.relative_to(self.cache/self.recovery.export_name).as_posix()
        meta=Path(str(path)+'.meta')
        if identity(path)['sha256']!=self.checked[relative]or identity(meta)['sha256']!=self.checked[relative+'.meta']or asset_meta_guid(meta)!=source_guid:
            raise ValueError('Current route TextAsset export changed')
        original=obj.read(check_read=False).m_Script.encode('utf-8','surrogateescape')
        if raw!=original:raise ValueError('Current route TextAsset bytes differ from original: '+str(path))
        pointer=dict(fileID=4900000,guid=self.asset_guid(source_guid),type=3)
        self.redirects[source_guid]=pointer;target=path.relative_to(self.native)
        key=obj.assets_file.name.lower()+':'+str(obj.path_id)
        self.inputs[path.relative_to(ROOT).as_posix()]=identity(path)['sha256']
        self.proof[key]=dict(source=self.recovery.apk.provenance(obj),type='TextAsset',original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            native_path=path.relative_to(ROOT).as_posix(),output=target.as_posix(),guid=pointer['guid'],payload_sha256=hashlib.sha256(raw).hexdigest())
        self.queue.append((target,pointer['guid'],raw));return pointer

    def controller(self,source_guid,obj):
        path=self.native_path(source_guid,obj);relative=path.relative_to(self.cache/self.recovery.export_name).as_posix()
        meta=Path(str(path)+'.meta')
        if identity(path)['sha256']!=self.checked[relative]or identity(meta)['sha256']!=self.checked[relative+'.meta']or asset_meta_guid(meta)!=source_guid:
            raise ValueError('Current route controller export changed')
        docs=documents(path.read_text('utf-8-sig'));root,=[id for id,doc in docs.items()if 'AnimatorController'in doc]
        mapped={}
        def visit(owner,id):
            key=owner.assets_file.name.lower()+':'+str(owner.path_id)
            if key in mapped:
                if mapped[key]!=id:raise ValueError('One original controller object maps to different native objects')
                return
            mapped[key]=id;body=docs[id]
            if owner.type.name!=next(iter(body)):raise ValueError('Current native controller object type differs')
            fields=self.recovery.fields(owner);native=next(iter(body.values()));self.learn(fields,native,owner)
            def walk(left,right):
                if isinstance(left,dict)and 'm_PathID'in left and 'm_FileID'in left:
                    if left['m_PathID']and isinstance(right,dict)and not right.get('guid'):
                        target=right.get('fileID',0)
                        if target not in docs:raise ValueError('Unresolved original controller internal pointer')
                        visit(PPtr(**left,assetsfile=owner.assets_file).deref(),target)
                elif isinstance(left,dict)and isinstance(right,dict):
                    for field in left.keys()&right.keys():walk(left[field],right[field])
                elif isinstance(left,list)and isinstance(right,list):
                    if len(left)!=len(right):raise ValueError('Current controller array fields differ')
                    for a,b in zip(left,right):walk(a,b)
            walk(fields,native)
        visit(obj,root)
        remaining=set(docs)-{100100000}-set(mapped.values());derived=[]
        if remaining:
            fields=self.recovery.fields(obj);constant=fields['m_Controller'];layers=constant['m_LayerArray'];machines=constant['m_StateMachineArray']
            if (len(layers)!=1 or len(machines)!=1 or len(remaining)!=1 or fields['m_AnimationClips']or fields['m_StateMachineBehaviours']
                or constant['m_Values']['data']['m_ValueArray']):raise ValueError('Map this nonempty original controller graph')
            layer=layers[0]['data'];machine=machines[0]['data'];id,=remaining;editor=docs[id].get('AnimatorStateMachine')
            names=dict(fields['m_TOS']);name=names[layer['m_Binding']]
            if (machine['m_StateConstantArray']or machine['m_AnyStateTransitionConstantArray']or editor is None
                or editor['m_Name']!=name or editor['m_ChildStates']or editor['m_ChildStateMachines']
                or editor['m_AnyStateTransitions']or editor['m_EntryTransitions']or editor['m_StateMachineBehaviours']
                or editor['m_DefaultState']['fileID']):raise ValueError('Current empty controller editor reconstruction differs')
            selectors=machine['m_SelectorStateConstantArray']
            if len(selectors)!=2 or any(row['data']['m_FullPathID']!=layer['m_Binding']
                or len(row['data']['m_TransitionConstantArray'])!=1
                or row['data']['m_TransitionConstantArray'][0]['data']['m_ConditionConstantArray']for row in selectors):
                raise ValueError('Resolve original controller selector conditions')
            derived.append(dict(native_id=id,type='AnimatorStateMachine',layer=name,
                operation='AssetRipper reconstructs this editor-only empty state machine from the verified original runtime controller constant; the APK has no separate source object for it.',source_constant=constant))
        pointer=dict(fileID=root,guid=self.asset_guid(source_guid),type=2);self.redirects[source_guid]=pointer
        target=path.relative_to(self.native);key=obj.assets_file.name.lower()+':'+str(obj.path_id)
        self.inputs[path.relative_to(ROOT).as_posix()]=identity(path)['sha256']
        self.proof[key]=dict(source=self.recovery.apk.provenance(obj),type='AnimatorController',original_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),
            native_path=path.relative_to(ROOT).as_posix(),output=target.as_posix(),guid=pointer['guid'],object_map=mapped,derived_editor_objects=derived)
        self.queue.append((target,pointer['guid'],docs));return pointer

    def sound(self,payload,owner):
        pointer=super().sound(payload,owner)
        if not pointer.get('guid'):return pointer
        key,= [key for key,row in self.audio_proof.items()if row['pointer']==pointer]
        previous=pointer['guid'];value=hashlib.md5(('zjcs:dungeon-current-sound:'+key).encode()).hexdigest()
        pointer['guid']=value;self.script_guids.add(value)
        for path,(guid,raw)in list(self.audio_outputs.items()):
            if guid==previous:self.audio_outputs[path]=(value,raw)
        return pointer


def open_current_recovery(work):
    work=work_directory(work);source=OfficialSource();cache=source.prepared_path/'native-conversion'
    folder=work/'current-dungeon-route';native=work/'current-dungeon-native'
    proof=json.loads((native/'source-manifest.json').read_bytes())
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Recover the current native dungeon source first')
    selected=json.loads((work/'current-dungeon-component-index.json').read_bytes())
    if selected['source']!=identity(cache/'component-fields-all/source-manifest.json'):raise ValueError('Recover current dungeon component fields first')
    recovery=object.__new__(PartnerNativeRecovery);recovery.apk=Apk.current();recovery.cache=cache
    recovery.native=cache/'native-export/ExportedProject/Assets';recovery.export_name='native-export'
    recovery.field_cache=cache/'component-fields-all';recovery.schema_managed=cache/'inputs/Managed'
    recovery.cached={r['cab'].lower()+':'+r['path_id']:r for r in selected['records']}
    recovery.typed={};recovery.schemas=None
    return recovery,proof


def stage(work):
    work=work_directory(work);source=OfficialSource();folder=work/'current-dungeon-route';native=work/'current-dungeon-native'
    recovery,proof=open_current_recovery(work)
    try:
        modifier_source=source.prepared_path/'official-code/client-source/AppearanceSystem.SpineExt/LoadAllAnimationsSkeletonDataModifier.cs'
        source.verify_code_files([modifier_source]);text=modifier_source.read_text('utf-8-sig')
        namespace='namespace AppearanceSystem.SpineExt;'
        if text.count(namespace)!=1:raise ValueError('Review current original skeleton modifier namespace')
        runtime=folder/'runtime-staged';runtime.mkdir(parents=True,exist_ok=True)
        script=runtime/'LoadAllAnimationsSkeletonDataModifier.cs'
        script.write_bytes((text.replace(namespace,'namespace AppearanceSystem.SpineExt\n{')+'\n}\n').replace('\r\n','\n').replace('\n','\r\n').encode())
        guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-native-ui:LoadAllAnimationsSkeletonDataModifier').hex
        Path(str(script)+'.meta').write_text('fileFormatVersion: 2\nguid: '+guid+'\nMonoImporter:\n  externalObjects: {}\n  serializedVersion: 2\n  defaultReferences: []\n  executionOrder: 0\n',encoding='utf-8')
        definition=runtime/'Zjcs.Official.Dungeons.NativeUI.asmdef'
        definition.write_text(json.dumps(dict(name='Zjcs.Official.Dungeons.NativeUI',references=['spine-unity','spine-csharp']),indent=2)+'\n',encoding='utf-8')
        binding=DungeonResources(work,recovery=recovery,allow_checkpoint=True,
            runtime_scripts={'AppearanceSystem.SpineExt.LoadAllAnimationsSkeletonDataModifier':script})
        images=json.loads((ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json').read_bytes())
        sprites={r['identity'].lower():r for r in images['sprites']};dependencies={}
        by_name={r['name']:r for r in proof['prefabs']}
        for name in ('DailyDungeonBigMapDialog','DailyDungeonBigMapRoomItem','DailyDungeonGradeItem'):
            record=by_name[name];path=native/record['output']
            if identity(path)['sha256']!=record['output_sha256']:raise ValueError('Recovered current route hierarchy changed')
            data=json.loads(path.read_bytes())
            for original,pointer in data['external'].items():
                key=original.lower();obj=binding.original(key)
                if obj.type.name=='GameObject':continue
                binding.objects[pointer['guid']]=obj
                if key in sprites:
                    row=sprites[key]
                    if identity(ROOT/row['path'])['sha256']!=row['sha256']:raise ValueError('Current route image changed')
                    binding.redirects[pointer['guid']]=dict(fileID=21300000,guid=row['guid'],type=2)
                    binding.script_guids.add(row['guid'])
                else:dependencies[key]=pointer['guid']
        pending_audio=[]
        for key,guid in dependencies.items():
            print('Resolve current route dependency:',key,flush=True)
            obj=binding.objects[guid]
            if obj.type.name=='MonoBehaviour'and obj.read(check_read=False).m_Script.read().m_ClassName=='WwiseEventReference':
                clip=binding.sound(dict(idInternal=0,valueGuidInternal='',WwiseObjectReference=dict(m_FileID=0,m_PathID=obj.path_id)),obj)
                pending_audio.append(dict(identity=key,source_guid=guid,clip=clip,
                    scope='Original Wwise event converted to PCM; native prefab audio-field adaptation is not installed.'))
                (work/'partner-card-audio.json').write_text(json.dumps(binding.audio_proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            else:binding.load(guid)
        # Discover the complete original dependency graph before selecting its
        # atlas materials; nested resources are learned by replace on demand.
        cursor=0
        while cursor<len(binding.queue):
            data=binding.queue[cursor][2];cursor+=1
            if isinstance(data,dict):binding.replace(data)
        high_atlas=binding.bind_high_atlas_textures()
        outputs=[];index=0
        while index<len(binding.queue):
            relative,guid,data=binding.queue[index];index+=1
            if index%50==0:print('Bind current route resource fields:',index,'/',len(binding.queue),flush=True)
            if isinstance(data,dict):
                docs=binding.replace(data);text='%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n'
                for file_id,document in docs.items():
                    typ=next(iter(document));text+='--- !u!'+str(int(getattr(ClassIDType,typ)))+' &'+str(file_id)+'\n'+yaml.dump(document,Dumper=Dumper,sort_keys=False,allow_unicode=True,width=10000)
                raw=text.replace('\r\n','\n').replace('\n','\r\n').encode()
            else:raw=data
            path=folder/'resources-staged'/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
            outputs.append(dict(output=identity(path),guid=guid))
        for relative,(guid,raw)in binding.audio_outputs.items():
            path=folder/'resources-staged'/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
            outputs.append(dict(output=identity(path),guid=guid))
        result=dict(manifest=source.version,apk_sha256=source.apk_sha256,dependencies=binding.proof,inputs=binding.inputs,high_atlas=high_atlas,
            scripts=binding.script_sources,outputs=outputs,audio=binding.audio_proof,pending_audio_bindings=pending_audio,
            runtime_sources=dict(original=identity(modifier_source),files=[identity(script),identity(Path(str(script)+'.meta')),identity(definition)]),
            converter=identity(ROOT/'scripts/prepare_partner_card_native.py'),
            generator=identity(Path(__file__).resolve()),
            scope='Static current resource closure staged only. Native prefab script binding, import/render validation and installation remain pending.')
        (folder/'resources-source-manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged exact current route static dependencies:',len(outputs),flush=True)
    finally:recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    stage(parser.parse_args().work.resolve())
