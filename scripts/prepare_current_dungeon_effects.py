"""Stage current settlement performance graphs, native dependencies and original audio."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import uuid
from UnityPy.classes.PPtr import PPtr
from official_apk import ROOT
from home_native_prefab import register_script,restore_original_empty_values
from official_manifest import read_asset_manifest
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_route_resources import DungeonResources,open_current_recovery
from prepare_current_dungeon_window import native_bytes
from prepare_daily_dungeon_result_playables import ResultPlayables
from prepare_partner_card_native import guid
from prepare_current_partner_native import identity as object_identity,pointer,documents
from verify_current_dungeon_effect_controllers import verify as verify_controllers


class CurrentEffects(DungeonResources,ResultPlayables):
    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'GameFramework.MyPlayableSequence':'Official/StoryPlayables/MyPlayableSequence.cs',
            'MyPlayableAttachToBone':'Official/StoryAttachment/MyPlayableAttachToBone.cs',
            'MyPlayableSound':'Official/StorySounds/MyPlayableSound.cs',
            'WwiseEventReference':'Official/ProfessionUI/WwiseEventReference.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime'/path)

    def prefab(self,obj,source_guid=None):
        key=object_identity(obj)
        if key in self.prefab_records:
            row=self.prefab_records[key];return dict(fileID=row['root'],guid=row['guid'],type=3)
        name=obj.read(check_read=False).m_Name
        candidates=[r for r in self.table if Path(r['path']).stem==name and r['path'].endswith('.prefab')]
        matches=[r for r in candidates if object_identity(self.recovery.apk.asset(r['bundle'],r['path']))==key]
        if matches:
            entry,=matches;source_guid=source_guid or entry['guid'];native=self.native_path(source_guid,obj);bundle=entry['bundle']
        else:
            native,=[path for path in self.by_name[self.name_key(name)] if path.suffix=='.prefab' and path.stem==name]
            native_guid=guid(Path(str(native)+'.meta'))
            if source_guid is not None and source_guid!=native_guid:raise ValueError('Current native effect GUID differs')
            source_guid=native_guid;bundle=self.recovery.apk.provenance(obj)['bundle']
        if any(row['name']==name for row in self.prefab_records.values()):raise ValueError('Declare distinct current effect resource addresses: '+name)
        template=documents(native.read_text('utf-8-sig'))
        native_root,=[key for key,row in template.items()if 'GameObject'in row and row['GameObject']['m_Name']==name
            and not next(iter(template[row['GameObject']['m_Component'][0]['component']['fileID']].values()))['m_Father']['fileID']]
        self.recovery.recover(name,self.folder/'native',bundle=bundle,native_relative=native.relative_to(self.native).as_posix(),source_root=obj,native_root_id=native_root)
        _,_,data,selection=self.recovery.outputs[-1]
        if any('TrailRenderer'in row for row in data['documents'].values()):
            raise ValueError('Review the shared pool trail-reset adaptation before binding an effect with trails')
        token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-effect:'+source_guid).hex
        self.prefab_records[key]=dict(name=name,resource='Dungeons/Effects/Prefabs/'+name,root=data['root'],guid=token,
            source=self.recovery.apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),selection=selection,
            no_trail_renderer=True)
        ref=dict(fileID=data['root'],guid=token,type=3);self.redirects[source_guid]=ref;self.script_guids.add(token)
        docs=copy.deepcopy(data['documents'])
        for original,value in data['external'].items():self.objects[value['guid']]=self.original(original)
        restored=[]
        for original,file_id in data['objectMap'].items():
            owner=self.original(original);fields=self.recovery.fields(owner);target=next(iter(docs[file_id].values()))
            self.learn(fields,target,owner)
            changes=restore_original_empty_values(fields,target)
            if changes:restored.append(dict(original=original,fields=changes))
        for row in data['scripts']:
            self.register(row['namespace'],row['type']);full='.'.join(filter(None,(row['namespace'],row['type'])))
            docs[row['nativeFileID']]['MonoBehaviour']['m_Script']=self.scripts[full]
            if row['type']=='MyPlayableSound':
                owner=self.original(row['original']);fields=self.recovery.fields(owner)
                for field in ('SoundEvent','StopSoundEvent'):
                    if fields[field]['WwiseObjectReference']['m_PathID']:self.sound(fields[field],owner)
        self.prefab_records[key]['restorations']=restored
        self.prefab_records[key]['fields']=[dict(file_id=row['nativeFileID'],type='.'.join(filter(None,(row['namespace'],row['type']))),
            names=[field for field in docs[row['nativeFileID']]['MonoBehaviour'] if field not in ('references','m_ObjectHideFlags','m_CorrespondingSourceObject','m_PrefabInstance','m_PrefabAsset','m_GameObject','m_Enabled','m_EditorHideFlags','m_Script','m_Name','m_EditorClassIdentifier')])for row in data['scripts']]
        self.queue.append((Path('Prefabs')/(name+'.prefab'),token,docs));resolved=self.replace(docs);docs.clear();docs.update(resolved)
        return ref

    def replace(self,value):
        result=super().replace(value)
        if isinstance(result,dict) and 'AnimationClip'in result:
            clip=result['AnimationClip'];key,=[k for k,r in self.proof.items() if r['type']=='AnimationClip'and Path(r['output']).stem==clip['m_Name']]
            source=self.recovery.fields(self.original(key));restored=[]
            for kind in ('m_RotationCurves','m_EulerCurves','m_PositionCurves','m_ScaleCurves','m_FloatCurves','m_PPtrCurves'):
                if len(clip[kind])!=len(source[kind]):raise ValueError('Current original effect curve membership differs')
                for index,(a,b)in enumerate(zip(source[kind],clip[kind])):
                    if b['path']is None and a['path']=='':b['path']='';restored.append(kind+'['+str(index)+'].path')
                    if a['path']!=b['path']:raise ValueError('Current original effect animation target differs')
            if restored:self.proof[key]['restored_original_empty_curve_paths']=restored
        return result


def stage(work):
    work=work_directory(work);folder=work/'current-dungeon-effects';folder.mkdir(exist_ok=True);recovery,_=open_current_recovery(work)
    try:
        compatibility=verify_controllers()
        binding=CurrentEffects(work,recovery=recovery,allow_checkpoint=True);binding.folder=folder;binding.prefab_records={}
        binding.table=read_asset_manifest(recovery.apk.source.manifest_bytes('DefaultPackage',recovery.apk.archive))
        recovery.outputs=[];recovery.bundle='';recovery.objects=[];recovery.native_verified=binding.checked
        recovery.proof=dict(manifest=recovery.apk.version,apk_sha256=recovery.apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),prefabs=[])
        entry,=[r for r in binding.table if r['path'].endswith('/DailyDungeonPlayableSettings.asset')]
        settings_obj=recovery.apk.asset(entry['bundle'],entry['path']);settings=recovery.fields(settings_obj)
        def prefab(ref,owner=settings_obj):
            if not ref['m_PathID']:return None
            obj=pointer(ref,owner);binding.prefab(obj);return binding.prefab_records[object_identity(obj)]['resource']
        catalog=dict(manifest=recovery.apk.version,
            grades=[dict(chestId=r['ChestId'],effect=prefab(r['ChestEffectObj']))for r in settings['GradeDatas']],
            openChest=prefab(settings['PlayableData']['MyOpenChestPlayablePrefab']),
            otherOpenChest=prefab(settings['PlayableData']['OtherOpenChestPlayablePrefab']),
            qualities=[dict(quality=r['Quality'],open=prefab(r['MyOpenEffectGo']),loopEquip=prefab(r['LoopEquipEffectGo']),loopPiece=prefab(r['LoopPieceEffectGo']))for r in settings['PlayableData']['ChestDatas']])
        window=json.loads((work/'current-dungeon-result-window-native/GameEndPanelDailyDungeon.json').read_bytes())
        row,=[r for r in window['scripts']if r['type']=='GameEndPanelDailyDungeon'];owner=binding.original(row['original']);fields=recovery.fields(owner)
        catalog['resultQualityChanges']=[dict(quality=r['Key'],effect=prefab(r['Value'],owner))for r in fields['mQuilityPlayable']['mSerializeBuffer']]
        catalog['defaultQualityChange']=prefab(fields['mDefaultQuilityPlayable'],owner)
        cursor=0
        while cursor<len(binding.queue):
            item=binding.queue[cursor][2];cursor+=1
            if isinstance(item,dict):resolved=binding.replace(item);item.clear();item.update(resolved)
        recovery.finalize();outputs=[]
        def write(relative,raw):
            target=ROOT/relative;staged=folder/'staged'/relative;staged.parent.mkdir(parents=True,exist_ok=True);staged.write_bytes(raw)
            outputs.append(dict(path=relative,previous=identity(target)if target.is_file()else None,staged=identity(staged)))
        def asset(relative,raw,token,importer,main_id=None):
            meta='fileFormatVersion: 2\nguid: '+token+'\n'+importer+':\n  externalObjects: {}\n'
            if main_id is not None:meta+='  mainObjectFileID: '+str(main_id)+'\n'
            if importer=='AudioImporter':
                meta+='  serializedVersion: 7\n  defaultSettings:\n    loadType: 0\n    sampleRateSetting: 0\n    compressionFormat: 0\n    quality: 1\n  forceToMono: 0\n  normalize: 0\n  preloadAudioData: 1\n  loadInBackground: 0\n  ambisonic: 0\n  3D: 0\n'
            write(relative,raw);write(relative+'.meta',meta.encode())
        for relative,token,item in binding.queue:
            is_prefab=relative.suffix=='.prefab';base='unity/Assets/Game/Resources/Dungeons/Effects/'if is_prefab else'unity/Assets/Official/Dungeons/Effects/'
            raw=native_bytes(item)if isinstance(item,dict)else item
            main_id=next(iter(item))if isinstance(item,dict)and len(item)==1 else None
            asset(base+relative.as_posix(),raw,token,'PrefabImporter'if is_prefab else'ShaderImporter'if relative.suffix=='.shader'else'NativeFormatImporter',main_id)
        audio=[]
        for relative,(token,raw)in binding.audio_outputs.items():
            asset('unity/Assets/Official/Dungeons/Effects/'+relative.as_posix(),raw,token,'AudioImporter')
            for row in binding.audio_proof.values():
                if row['pointer']['guid']==token:audio.append(dict(EventId=row['event']['id'],Clip=row['pointer'],TargetIds=[],StopTargetIds=[],StopSeconds=[],StopCurves=[],FadeInSeconds=0,FadeInCurve=0))
        script=ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionAudioCatalog.cs.meta'
        payload={11400000:dict(MonoBehaviour=dict(m_ObjectHideFlags=0,m_Script=dict(fileID=11500000,guid=guid(script),type=3),m_Name='Current dungeon result audio',Events=audio))}
        asset('unity/Assets/Game/Resources/Dungeons/Effects/AudioCatalog.asset',native_bytes(payload),uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-effects:audio').hex,'NativeFormatImporter',11400000)
        text='unity/Assets/Game/Resources/Dungeons/Effects/catalog.json';asset(text,(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n').encode(),uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-effects:catalog').hex,'TextScriptImporter')
        proof=dict(manifest=recovery.apk.version,apk_sha256=recovery.apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),
            converters=[identity(ROOT/'scripts'/name)for name in ('prepare_daily_dungeon_result_playables.py','prepare_current_dungeon_route_resources.py','prepare_partner_card_native.py')],
            settings=dict(source=recovery.apk.provenance(settings_obj),object_sha256=hashlib.sha256(settings_obj.get_raw_data()).hexdigest()),catalog=catalog,
            prefabs=list(binding.prefab_records.values()),dependencies=binding.proof,native_recovery=recovery.proof,runtime_scripts=binding.script_sources,
            native_inputs=binding.inputs,audio=binding.audio_proof,outputs=outputs,controller_compatibility=compatibility,
            scope='Current original settlement/chest/item performance graphs and result quality-change dependencies staged at generic paths. Native import, playback, rendering, decoded audio and installation remain pending.')
        (folder/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current settlement effects:',len(binding.prefab_records),'prefabs;',len(binding.queue),'native assets;',len(audio),'sound events.',flush=True)
    finally:recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);stage(parser.parse_args().work.resolve())
