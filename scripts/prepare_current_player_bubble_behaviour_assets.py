"""Recover the exact current status-bubble hierarchy, state art and follower prefab."""
from official_source import current_version
import argparse,hashlib,json,re
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from native_spine_assets import NativeSpineBinding,sha,identity
from prepare_current_island_npc_views import IslandNpcRecovery
from home_native_prefab import register_script,load_controller,restore_original_empty_values
from home_native_assets import write_staged_assets,verify_staged_asset_references,install_staged_assets
from prepare_unity_story_playable_requests import method
from prepare_current_partner_native import documents
from prepare_partner_card_native import guid

RECEIPT=ROOT/'assets/reference/official-map/current-player-bubble-behaviour-assets-source-manifest.json'
DEST=ROOT/'unity/Assets/Official/World/Shared/NativePlayerBubblesCurrent'

class BehaviourBinding(NativeSpineBinding):
    def bind_prefab(self,row):
        result=super().bind_prefab(row)
        docs,=[data for _,token,data in self.queue if token==result['pointer']['guid']]
        bridges={value['MonoBehaviour']['source']['fileID']:file_id for file_id,value in docs.items()
            if value.get('MonoBehaviour',{}).get('m_Script')==self.scripts['Zjcs.Offline.NativeSpine.NativeSpineAppearanceAdapter']}
        for script in result['scripts']:
            if script['type']!='AttachmentFollower':continue
            fields=docs[script['nativeFileID']]['MonoBehaviour'];renderer=fields['SkeletonRenderer']['fileID']
            if renderer:
                if renderer not in bridges:raise ValueError('Bind original bubble attachment to its native renderer adapter')
                fields['SkeletonRenderer']=dict(fileID=bridges[renderer])
        return result

    def cooking_icons(self,records):
        catalog=ROOT/'unity/Assets/StreamingAssets/Cooking/cooking.json'
        receipt=ROOT/'assets/reference/current-cooking-data-source-manifest.json'
        data=json.loads(catalog.read_text('utf-8-sig'));proof=json.loads(receipt.read_text('utf-8-sig'))
        row,=[r for r in proof['outputs'] if r['path']==catalog.relative_to(ROOT).as_posix()]
        if data['manifest']!=self.recovery.apk.version or proof['manifest']!=data['manifest'] or sha(catalog.read_bytes())!=row['sha256']:
            raise ValueError('Current cooking item source differs')
        for p in (catalog,receipt):self.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        loader=self.recovery.apk.source.prepared_path/'official-code/framework-firstpass-source/ResourceLoaderExtensions.cs'
        self.inputs.update(self.recovery.apk.source.verify_code_files([loader]))
        if '"Assets/Image/" + spriteName' not in loader.read_text('utf-8-sig'):raise ValueError('Source sprite address changed')
        items=[i for i in data['items'] if i['id'] in {r['id'] for r in data['recipes']}]
        if len(items)!=len(data['recipes']):raise ValueError('Incomplete original cooking output items')
        entries=[];bindings=[]
        for item in items:
            address=item['icon'];full='Assets/Image/'+address
            record,=[r for r in records if r['address']==full or r['path']==full+'.png']
            obj,=[ptr.deref() for path,ptr in self.recovery.apk.container(record['bundle']) if path.casefold()==record['path'].casefold() and ptr.deref().type.name=='Sprite']
            source_key,source_id=self.recovery.fields(obj)['m_RenderDataKey']
            render_guid=''.join(format(source_key['data['+str(i)+']'],'08x')[::-1] for i in range(4))
            if render_guid!=record['guid']:raise ValueError('Cooking Sprite differs from original manifest '+address)
            name=self.name_key(obj.read(check_read=False).m_Name);matches=[]
            for key in [name]+[name+str(i) for i in range(100)]:
                for candidate in self.by_name.get(key,[]):
                    if candidate.suffix!='.asset':continue
                    docs=documents(candidate.read_text('utf8'))
                    if len(docs)==1 and next(iter(docs.values())).get('Sprite',{}).get('m_RenderDataKey')=={render_guid:source_id}:matches.append(candidate)
            candidate,=matches;source_guid=guid(Path(str(candidate)+'.meta'))
            if source_guid in self.objects and identity(self.objects[source_guid])!=identity(obj):raise ValueError('Cooking Sprite identity collision')
            self.objects[source_guid]=obj;pointer=self.load(source_guid)
            entries.append(dict(Path=address,AssetGuid=record['guid'],Asset=pointer))
            bindings.append(dict(item_id=item['id'],address=address,pointer=pointer,manifest_asset=record,original=identity(obj),original_sha256=sha(obj.get_raw_data()),source=self.recovery.apk.provenance(obj)))
        script=ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'
        register_script(self,'Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog',script)
        script_guid=guid(Path(str(script)+'.meta'))
        token=hashlib.md5(b'zjcs:current-player-bubble-cooking-icon-catalog').hexdigest()
        self.queue.append((Path('Resources/PlayerBubbles/Behaviour/CookingIcons.asset'),token,{11400000:{'MonoBehaviour':dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},m_GameObject={'fileID':0},m_Enabled=1,m_EditorHideFlags=0,m_Script=dict(fileID=11500000,guid=script_guid,type=3),m_Name='CookingIcons',m_EditorClassIdentifier='',Entries=entries)}}))
        self.script_guids.add(token)
        return bindings

    def load(self,source_guid):
        already=source_guid in self.redirects
        obj=self.objects.get(source_guid)
        if source_guid not in self.redirects and obj is not None and obj.type.name=='AnimatorController':
            result=load_controller(self,source_guid,obj);self.script_guids.add(result['guid']);return result
        result=super().load(source_guid)
        if not already and obj is not None and obj.type.name=='AnimationClip' and obj.read(check_read=False).m_Name in ('BehaviourStatusBubbleShow','BehaviourStatusBubbleHide'):
            data,=[data for _,token,data in self.queue if token==result['guid']]
            original=self.recovery.fields(obj)
            if not original.get('m_Legacy'):raise ValueError('Review changed source legacy status-bubble clip')
            restored=restore_original_empty_values(original,data[result['fileID']]['AnimationClip'])
            self.proof[identity(obj)]['restored_authoring_empty_values']=restored
        return result
    def register_scripts(self):
        super().register_scripts();runtime=ROOT/'unity/Assets/Game/Runtime'
        mapping={
            **{name:runtime/'Official/PlayerBubbles'/(name+'.cs') for name in ('PlayerBubbleBehaviour','BehaviourStatusData','PlayerBubbleEatCookingHelper','EatCookingBehaviourEffect')},
            **{name:runtime/'Official/WorldToUI'/(name+'.cs') for name in ('WorldToUIFollower','WorldToUIFollowerAttachment')},
            'Spine.Unity.SkeletonGraphic':ROOT/'unity/Assets/Spine/Runtime/spine-unity/Components/SkeletonGraphic.cs',
            'AppearanceSystem.SkeletonGraphicAnimSequence':runtime/'Official/PartnersUI/Detail/SkeletonGraphicAnimSequence.cs',
            'AttachmentFollower':runtime/'Official/BattleSpinePlayables/AttachmentFollower.cs',
        }
        for name,path in mapping.items():register_script(self,name,path)
        shared=runtime/'Official/PartnersUI'
        assembly,=shared.glob('*.asmdef');self.state_animator_assembly=json.loads(assembly.read_text())['name']
        code=self.recovery.apk.source.prepared_path/'official-code/framework-source'
        for name in ('StateAnimatorConfig','StateAnimatorData'):
            original=code/(name+'.cs');actual=shared/(name+'.cs')
            self.inputs.update(self.recovery.apk.source.verify_code_files([original]))
            expected=method(original.read_text('utf-8-sig'),'public class '+name).replace('IStateConfig','IWorldStateConfig').replace('StateConfigValue','WorldStateConfigValue').replace('switch (parameterType - 1)','switch ((int)parameterType - 1)')
            installed=method(actual.read_text('utf8'),'public class '+name)
            def norm(s):return re.sub(r'\s+','',re.sub(r'//[^\n]*','',s))
            if norm(expected)!=norm(installed):raise ValueError('Shared animator-state class differs from current source '+name)
            self.inputs[actual.relative_to(ROOT).as_posix()]=sha(actual.read_bytes())
        self.inputs[assembly.relative_to(ROOT).as_posix()]=sha(assembly.read_bytes())

    def replace(self,value):
        if isinstance(value,dict):
            mapped=dict(**{'class':'StateAnimatorConfig'},ns='Zjcs.Official.PartnersUI',asm=self.state_animator_assembly)
            if value==dict(**{'class':'StateAnimatorConfig'},ns='',asm='Framework') or value==mapped:return mapped
            if value==dict(**{'class':'WorldStateGameObjectConfig'},ns='Zjcs.Official.WorldUI',asm='Zjcs.Official.WorldUI'):return value
        return super().replace(value)

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ui_bubble.bundle')
    binding=BehaviourBinding(work,recovery=recovery,allow_checkpoint=True);apk=recovery.apk
    rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive))
    names=('PlayerBubbleBehaviour','BehaviourStatusBattle','BehaviourStatusChangeSkill','BehaviourStatusChat','BehaviourStatusCure','BehaviourStatusEatCooking','BehaviourStatusSpectating','WorldToUIFollower')
    selected=[]
    try:
        for name in names:
            prefix='Assets/Prefabs/UI/HeadUpDiaplay/' if name=='WorldToUIFollower' else 'Assets/Prefabs/UI/Bubble/'
            row,=[r for r in rows if r['path']==prefix+name+'.prefab']
            try:result=binding.bind_prefab(row)
            except ValueError:
                panel=recovery.outputs[-1][2]
                print('Remaining original bubble scripts',sorted({s['type'] for s in panel['scripts']}),flush=True)
                print('Unresolved original bubble objects',panel['unresolved'],flush=True);raise
            i,=[i for i,(_,token,_) in enumerate(binding.queue) if token==result['pointer']['guid']]
            _,token,data=binding.queue[i];path=Path('Resources/PlayerBubbles/Behaviour')/(name+'.prefab');binding.queue[i]=(path,token,data)
            result['resource']=path.with_suffix('').relative_to('Resources').as_posix();selected.append(result)
        cooking=binding.cooking_icons(rows)
        binding.resolve_all()
        remap={token:hashlib.md5(('zjcs:current-player-bubbles:'+apk.version+':'+token).encode()).hexdigest() for _,token,_ in binding.queue}
        def rewrite(v):
            if isinstance(v,dict):return {k:remap.get(x,x) if k=='guid' and isinstance(x,str) else rewrite(x) for k,x in v.items()}
            if isinstance(v,list):return [rewrite(x) for x in v]
            return v
        binding.queue=[(p,remap[t],rewrite(d)) for p,t,d in binding.queue];selected=rewrite(selected);binding.proof=rewrite(binding.proof);cooking=rewrite(cooking)
        staged=work/'player-bubble-behaviour-assets';outputs=write_staged_assets(binding.queue,staged)
        refs=verify_staged_asset_references(staged,outputs,binding.script_sources)
        for p in (Path(__file__),ROOT/'scripts/native_spine_assets.py',ROOT/'scripts/home_native_assets.py',ROOT/'scripts/home_native_prefab.py',ROOT/'scripts/partner_gift_animator_binding.py'):
            binding.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        proof=dict(manifest=apk.version,inputs=binding.inputs,native_scripts=binding.script_sources,selections=selected,
            resources=binding.proof,recovery=recovery.proof,cooking_icons=cooking,staged_outputs=outputs,references=refs,
            scope='Exact current status-bubble root, six original state prefabs and world-to-UI follower, retaining native hierarchy, fields, animations, Spine and resource identity. Source sequence/appearance/renderer service injection, full player hierarchy and runtime verification remain required.')
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
        print('Staged complete original status-bubble assets',len(outputs),flush=True)
    finally:apk.close()

def install(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    proof=json.loads((work/RECEIPT.name).read_text('utf8'))
    if proof['manifest']!=current_version():raise ValueError('Pinned current status-bubble assets required')
    for relative,digest in proof['inputs'].items():
        if sha((ROOT/relative).read_bytes())!=digest:raise ValueError('Changed current status-bubble input '+relative)
    for value in proof['native_scripts'].values():
        p=ROOT/value['path']
        if sha(p.read_bytes())!=value['sha256'] or sha(Path(str(p)+'.meta').read_bytes())!=value['meta_sha256']:raise ValueError('Changed current status-bubble script '+str(p))
    previous=json.loads(RECEIPT.read_text('utf8'))['outputs'] if RECEIPT.is_file() else {}
    proof['outputs']=install_staged_assets(work,work/'player-bubble-behaviour-assets',proof['staged_outputs'],DEST,'player-bubble-behaviour',previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
    print('Installed exact current status-bubble assets',len(proof['outputs']),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);p.add_argument('--install',action='store_true');args=p.parse_args()
    if args.install:install(args.workspace)
    else:prepare(args.workspace)
