"""Recover current complete native ChatMsgTip and PlayerBubbleChat prefabs."""
import argparse,hashlib,json
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_island_npc_views import IslandNpcRecovery
from prepare_current_chat_emoji_assets import EmojiBinding
from home_native_prefab_references import NativePrefabReferenceBinding
from home_native_prefab import register_script,bind_prefab
from home_native_assets import write_staged_assets,verify_staged_asset_references,install_staged_assets
from native_spine_assets import sha
from npc_travel_language import language
from prepare_treasure_icon_native import TreasureIconBinding
from native_spine_assets import identity

RECEIPT=ROOT/'assets/reference/official-map/current-chat-tip-assets-source-manifest.json'
DEST=ROOT/'unity/Assets/Official/World/Shared/ChatTipsNativeCurrent'

class ChatBinding(NativePrefabReferenceBinding,EmojiBinding):
    def original_asset(self,obj):
        key=identity(obj)
        if key in self.original_refs:return self.original_refs[key]
        if obj.type.name not in ('MonoBehaviour','MonoScript'):
            # The shared resolver validates Sprite render keys and maps other
            # external native objects through their already learned identity.
            return TreasureIconBinding.original_asset(self,obj)
        return super().original_asset(obj)
    def register_scripts(self):
        super().register_scripts();runtime=ROOT/'unity/Assets/Game/Runtime';self.prefab_selections={}
        for name in ('ChatMsgTip','ChatHyperLinkClickListener'):register_script(self,name,runtime/'Official/ChatTips'/(name+'.cs'))
        for name in ('ITips','AnimationFinishedEvent'):register_script(self,name,runtime/'Official/UiTips'/(name+'.cs'))
        register_script(self,'PlayerBubbleChat',runtime/'Official/PlayerBubbles/PlayerBubbleChat.cs')
        register_script(self,'AutoAlignForSingleMultiLineText',runtime/'Official/WorldUI/WorldAutoAlignForSingleMultiLineText.cs')
        register_script(self,'AttachToObjUI',runtime/'Official/StoryBubbles/AttachToObjUI.cs')
        register_script(self,'PreviewTool',runtime/'Official/WorldUI/WorldPreviewTool.cs')

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned chat-tip workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ui_tips.bundle');binding=ChatBinding(work,recovery=recovery,allow_checkpoint=True);apk=recovery.apk
    try:
        rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));selected=[]
        for name,path in (('ChatMsgTip','Assets/Prefabs/UI/Tips/ChatMsgTip.prefab'),('PlayerBubbleChat','Assets/Prefabs/UI/Bubble/PlayerBubbleChat.prefab')):
            row,=[r for r in rows if r['path']==path]
            _,_,pointer,selection=bind_prefab(binding,row['bundle'],path.removeprefix('Assets/'),name,'zjcs:chat-tips-current',register_root=True)
            binding.prefab_selections[selection['root']]=dict(pointer=pointer,selection=selection)
            idx,=[i for i,(_,token,_) in enumerate(binding.queue) if token==pointer['guid']];_,token,data=binding.queue[idx];relative=Path('Resources/ChatTips')/(name+'.prefab');binding.queue[idx]=(relative,token,data)
            selected.append(dict(asset=row,pointer=pointer,selection=selection,resource=relative.with_suffix('').relative_to('Resources').as_posix()))
        settings_row,=[r for r in rows if r['path']=='Assets/ScriptableConfig/Modules/Chat/ChatSettings.asset']
        settings,=[p.deref() for path,p in apk.container(settings_row['bundle']) if path.casefold()==settings_row['path'].casefold() and p.deref().type.name=='MonoBehaviour'];fields=recovery.fields(settings)
        script=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeChatTips/NativeChatTipAssets.cs';register_script(binding,'Zjcs.Offline.World.NativeChatTips.NativeChatTipAssets',script)
        token=hashlib.md5(b'zjcs:chat-tips-current:catalog').hexdigest();binding.script_guids.add(token);binding.queue.append((Path('Resources/ChatTips/Assets.asset'),token,{11400000:{'MonoBehaviour':dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},m_GameObject={'fileID':0},m_Enabled=1,m_EditorHideFlags=0,m_Script=binding.scripts['Zjcs.Offline.World.NativeChatTips.NativeChatTipAssets'],m_Name='Assets',m_EditorClassIdentifier='',ChatTip=selected[0]['pointer'],ChatBubble=selected[1]['pointer'],ChatMentionColor=fields['ChatMentionColor'])}}))
        texts,language_sources=language(['ui_chat_player_change_skill','ui_red_packet','ui_common_you'],apk.source)
        if len(texts)!=3:raise ValueError('Resolve original chat-tip labels')
        token=hashlib.md5(b'zjcs:chat-tips-current:texts').hexdigest();binding.script_guids.add(token);binding.queue.append((Path('Resources/ChatTips/texts.json'),token,(json.dumps(dict(texts=[dict(key=k,text=v) for k,v in sorted(texts.items())]),ensure_ascii=False,indent=2)+'\n').encode('utf8')))
        binding.resolve_all();remap={token:hashlib.md5(('zjcs:chat-tips-current:'+apk.version+':'+token).encode()).hexdigest() for _,token,_ in binding.queue}
        def rewrite(v):
            if isinstance(v,dict):return {k:remap.get(x,x) if k=='guid' and isinstance(x,str) else rewrite(x) for k,x in v.items()}
            if isinstance(v,list):return [rewrite(x) for x in v]
            return v
        binding.queue=[(p,remap[t],rewrite(d)) for p,t,d in binding.queue];selected=rewrite(selected);binding.proof=rewrite(binding.proof)
        staged=work/'chat-tip-assets';outputs=write_staged_assets(binding.queue,staged);refs=verify_staged_asset_references(staged,outputs,binding.script_sources)
        for p in (Path(__file__),ROOT/'scripts/home_native_prefab_references.py',ROOT/'scripts/prepare_current_chat_emoji_assets.py'):
            binding.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        proof=dict(manifest=apk.version,inputs=binding.inputs,native_scripts=binding.script_sources,selections=selected,resources=binding.proof,recovery=recovery.proof,component_references=getattr(binding,'prefab_component_references',{}),identical_dependencies=binding.identical_dependencies,language_sources=language_sources,staged_outputs=outputs,references=refs,scope='Complete original chat-tip and player chat-bubble native hierarchy and component references, with original animation, text/backgrounds, emoji item, hyperlink listener, follower and attachment. Original shared message data and local-system rule binding are injected before activation; real-player chat is excluded by offline policy. Scene/player handler ownership remains required.')
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Staged complete current native chat tips',len(outputs),flush=True)
    finally:apk.close()

def install(work):
    proof=json.loads((work/RECEIPT.name).read_bytes())
    for rel,digest in proof['inputs'].items():
        if sha((ROOT/rel).read_bytes())!=digest:raise ValueError('Changed chat tip input '+rel)
    for row in proof['native_scripts'].values():
        p=ROOT/row['path']
        if sha(p.read_bytes())!=row['sha256'] or sha(Path(str(p)+'.meta').read_bytes())!=row['meta_sha256']:raise ValueError('Changed chat tip native script '+str(p))
    previous=json.loads(RECEIPT.read_bytes()).get('installed_outputs',{}) if RECEIPT.exists() else {}
    proof['installed_outputs']=install_staged_assets(work,work/'chat-tip-assets',proof['staged_outputs'],DEST,'chat-tips',previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Installed complete native chat tips',len(proof['installed_outputs']),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);p.add_argument('--install',action='store_true');a=p.parse_args();(install if a.install else prepare)(a.workspace)
