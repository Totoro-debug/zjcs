"""Recover complete current native chat emoji prefab and subresource closure."""
import argparse,hashlib,json
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_island_npc_views import IslandNpcRecovery
from prepare_current_player_bubble_behaviour_assets import BehaviourBinding
from prepare_current_partner_native import documents
from home_native_prefab import register_script
from home_native_assets import write_staged_assets,verify_staged_asset_references,install_staged_assets
from prepare_partner_card_native import guid
from native_spine_assets import sha,identity
from prepare_treasure_icon_native import TreasureIconBinding
from npc_travel_language import language
from UnityPy.classes.PPtr import PPtr

RECEIPT=ROOT/'assets/reference/official-map/current-chat-emoji-assets-source-manifest.json'
DEST=ROOT/'unity/Assets/Official/World/Shared/ChatEmojiNativeCurrent'

class EmojiBinding(BehaviourBinding):
    verify_duplicate=TreasureIconBinding.verify_duplicate
    same_original_reference=TreasureIconBinding.same_original_reference
    def learn(self,source,native,owner):
        if isinstance(source,dict) and source.get('m_PathID') and 'm_FileID' in source and isinstance(native,dict) and native.get('guid'):
            old=self.objects.get(native['guid'])
            if old is not None:
                obj=PPtr(**source,assetsfile=owner.assets_file).deref()
                if identity(old)!=identity(obj):
                    self.verify_duplicate(old,obj);return
        return super().learn(source,native,owner)
    def register_scripts(self):
        super().register_scripts();self.identical_dependencies={};runtime=ROOT/'unity/Assets/Game/Runtime'
        for name in ('ChatEmojiUIStaticTMP','ChatEmojiUIStaticImg','ChatEmojiUIDynamic','ChatEmojiUIDynamicGif','ChatEmojiItem'):
            register_script(self,name,runtime/'Official/ChatEmoji'/(name+'.cs'))
        register_script(self,'CustomScaleByLanguageType',runtime/'Official/LanguageGraphics/CustomScaleByLanguageType.cs')

    def resource(self,row,expected):
        obj,=[ptr.deref() for path,ptr in self.recovery.apk.container(row['bundle']) if path.casefold()==row['path'].casefold() and ptr.deref().type.name==expected]
        if expected=='Sprite':
            source_key,source_id=self.recovery.fields(obj)['m_RenderDataKey'];render_guid=''.join(format(source_key['data['+str(i)+']'],'08x')[::-1] for i in range(4))
            if render_guid!=row['guid']:raise ValueError('Emoji Sprite differs from original manifest '+row['path'])
            name=self.name_key(obj.read(check_read=False).m_Name);matches=[]
            for key in [name]+[name+str(i) for i in range(100)]:
                for path in self.by_name.get(key,[]):
                    if path.suffix!='.asset':continue
                    docs=documents(path.read_text('utf8'))
                    if len(docs)==1 and next(iter(docs.values())).get('Sprite',{}).get('m_RenderDataKey')=={render_guid:source_id}:matches.append(path)
            native,=matches
        else:native=self.native/row['path'].removeprefix('Assets/')
        source_guid=guid(Path(str(native)+'.meta'))
        if source_guid in self.objects and identity(self.objects[source_guid])!=identity(obj):raise ValueError('Emoji source GUID collision')
        self.objects[source_guid]=obj;pointer=self.load(source_guid)
        return pointer,dict(asset=row,original=identity(obj),original_sha256=sha(obj.get_raw_data()),source=self.recovery.apk.provenance(obj),pointer=pointer)

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned emoji workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ui_chat.bundle');binding=EmojiBinding(work,recovery=recovery,allow_checkpoint=True);apk=recovery.apk
    try:
        rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));selected=[];entries=[];content=[]
        snapshot=work/'chat-emoji-config.json';config=json.loads(snapshot.read_bytes())
        if config['Manifest']!=apk.version or not config['Rows']:raise ValueError('Export current original emoji parsers before resource recovery')
        binding.inputs[snapshot.relative_to(ROOT).as_posix()]=sha(snapshot.read_bytes())
        paths=sorted(set('Assets/Prefabs/'+r['ResourcePath']+'.prefab' for r in config['Rows']))
        for full in paths:
            row,=[r for r in rows if r['path']==full];name=Path(full).stem
            result=binding.bind_prefab(row);idx,=[i for i,(_,t,_) in enumerate(binding.queue) if t==result['pointer']['guid']];_,token,data=binding.queue[idx]
            path=Path('Resources/ChatEmoji/Prefabs')/(name+'.prefab');binding.queue[idx]=(path,token,data);result['resource']=path.with_suffix('').relative_to('Resources').as_posix();selected.append(result)
            entries.append(dict(Path=full,AssetGuid=row['guid'],Asset=result['pointer']))
        requests={}
        for info in config['Rows']:
            prefab=info['ResourcePath'];kind='Sprite' if 'StaticImg' in prefab else 'MonoBehaviour' if 'Dynamic' in prefab and 'Gif' not in prefab else 'AnimationClip' if 'Gif' in prefab else None
            if kind is None:continue
            for sub in sorted(set([info['SubResourcePath']]+[r['Path'] for r in info['Languages']])):
                address='Assets/Image/'+sub if kind=='Sprite' else sub
                if address in requests and requests[address]!=kind:raise ValueError('Original emoji address has inconsistent asset types')
                requests[address]=kind
        unresolved=[]
        for address,kind in sorted(requests.items()):
            matches=[r for r in rows if r['address']==address or r['path']==address or kind=='Sprite' and r['path']==address+'.png']
            if not matches:
                native_matches=binding.by_name.get(binding.name_key(Path(address).name),[])
                if native_matches:raise ValueError('Resolve unaddressed original emoji objects before declaring a resource gap: '+address+' '+repr(native_matches))
                unresolved.append(dict(address=address,type=kind,reason='No current DefaultPackage asset record or exact exported object name; APK/cloud cache verification remains required.'))
                print('Unresolved original emoji address',address,flush=True);continue
            row,=matches
            pointer,proof=binding.resource(row,kind);proof['address']=address;content.append(proof);entries.append(dict(Path=address,AssetGuid=row['guid'],Asset=pointer))
        for row in rows:
            if not row['path'].startswith('Assets/TextMesh Pro/Assets/Sprite Assets/'):continue
            pointer,proof=binding.resource(row,'MonoBehaviour');proof['address']=row['address'];content.append(proof);entries.append(dict(Path=row['address'],AssetGuid=row['guid'],Asset=pointer))
        settings_row,=[r for r in rows if r['path']=='Assets/ScriptableConfig/Modules/Chat/ChatSettings.asset']
        settings,=[p.deref() for path,p in apk.container(settings_row['bundle']) if path.casefold()==settings_row['path'].casefold() and p.deref().type.name=='MonoBehaviour']
        settings_fields=recovery.fields(settings);mask=settings_fields['EmojiMaskColor']
        font_config_path='Assets/TextMesh Pro/RawFonts/FontAssetFontConfig.json';font_config_row,=[r for r in rows if r['path']==font_config_path]
        font_json,=[p.deref() for path,p in apk.container(font_config_row['bundle']) if path.casefold()==font_config_path.casefold() and p.deref().type.name=='TextAsset']
        font_config=json.loads(font_json.read(check_read=False).m_Script);font_json_pointer,font_json_proof=binding.resource(font_config_row,'TextAsset');entries.append(dict(Path=font_config_path,AssetGuid=font_config_row['guid'],Asset=font_json_pointer))
        font_names={v['MonoBehaviour']['m_Name'] for _,_,d in binding.queue if isinstance(d,dict) for v in d.values() if 'm_GlyphTable' in v.get('MonoBehaviour',{})};font_sources=[]
        for name in sorted(font_names):
            definition=font_config['FontAssetInfoDict'].get(name)
            if definition is None:raise ValueError('Resolve original source font configuration '+name)
            row,=[r for r in rows if r['path']==definition['FontPath'] or r['address']==definition['FontPath']]
            obj,=[p.deref() for path,p in apk.container(row['bundle']) if path.casefold()==row['path'].casefold() and p.deref().type.name=='Font'];raw=bytes(obj.read(check_read=False).m_FontData)
            if len(raw)!=definition['Length'] or hashlib.md5(raw).hexdigest()!=definition['Hash']:raise ValueError('Original emoji source font differs from its configuration')
            token=hashlib.md5(('zjcs:chat-emoji-current:source-font:'+identity(obj)).encode()).hexdigest();target=Path('Fonts')/Path(definition['FontPath']).name;binding.queue.append((target,token,raw));binding.script_guids.add(token);pointer=dict(fileID=12800000,guid=token,type=3)
            entries.append(dict(Path=definition['FontPath'],AssetGuid=row['guid'],Asset=pointer));font_sources.append(dict(name=name,asset=row,source=apk.provenance(obj),original=identity(obj),original_sha256=sha(obj.get_raw_data()),font_sha256=sha(raw),definition=definition,pointer=pointer))
        catalog_script=ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs';register_script(binding,'Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog',catalog_script)
        register_script(binding,'Zjcs.Offline.ProfessionUI.OfflineProfessionFontConfig',ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionFontConfig.cs')
        native_script=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativeChatEmoji/NativeChatEmojiAssetCatalog.cs';register_script(binding,'Zjcs.Offline.World.NativeChatEmoji.NativeChatEmojiAssetCatalog',native_script)
        def add_catalog(name,script,fields):
            token=hashlib.md5(('zjcs:chat-emoji-current:'+name).encode()).hexdigest();data=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},m_GameObject={'fileID':0},m_Enabled=1,m_EditorHideFlags=0,m_Script=binding.scripts[script],m_Name=name,m_EditorClassIdentifier='',**fields)
            binding.queue.append((Path('Resources/ChatEmoji')/(name+'.asset'),token,{11400000:{'MonoBehaviour':data}}));binding.script_guids.add(token);return dict(fileID=11400000,guid=token,type=2)
        resources=add_catalog('Resources','Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog',dict(Entries=entries))
        font_binding=add_catalog('FontConfig','Zjcs.Offline.ProfessionUI.OfflineProfessionFontConfig',dict(OriginalJson=font_json_pointer,DefaultFontAsset=font_config['DefaultFontAsset'],Entries=[dict(Name=name,**definition) for name,definition in sorted(font_config['FontAssetInfoDict'].items())]))
        add_catalog('Assets','Zjcs.Offline.World.NativeChatEmoji.NativeChatEmojiAssetCatalog',dict(EmojiMaskColor=mask,Resources=resources,FontConfig=font_binding))
        keys=['emoji_txt_'+str(r['Id']) for r in config['Rows'] if 'EmojiWithTxt/' in r['ResourcePath']]
        texts,language_sources=language(keys,apk.source)
        if set(texts)!=set(keys):raise ValueError('Resolve original emoji text keys '+repr(set(keys)-set(texts)))
        token=hashlib.md5(b'zjcs:chat-emoji-current:original-text').hexdigest();binding.queue.append((Path('Resources/ChatEmoji/texts.json'),token,(json.dumps(dict(texts=[dict(key=k,text=v) for k,v in sorted(texts.items())]),ensure_ascii=False,indent=2)+'\n').encode('utf8')));binding.script_guids.add(token)
        binding.resolve_all()
        remap={token:hashlib.md5(('zjcs:chat-emoji-current:'+apk.version+':'+token).encode()).hexdigest() for _,token,_ in binding.queue}
        def rewrite(v):
            if isinstance(v,dict):return {k:remap.get(x,x) if k=='guid' and isinstance(x,str) else rewrite(x) for k,x in v.items()}
            if isinstance(v,list):return [rewrite(x) for x in v]
            return v
        binding.queue=[(p,remap[t],rewrite(d)) for p,t,d in binding.queue];selected=rewrite(selected);binding.proof=rewrite(binding.proof);content=rewrite(content);font_sources=rewrite(font_sources);font_json_proof=rewrite(font_json_proof)
        staged=work/'chat-emoji-assets';outputs=write_staged_assets(binding.queue,staged);refs=verify_staged_asset_references(staged,outputs,binding.script_sources)
        for p in (Path(__file__),ROOT/'scripts/prepare_treasure_icon_native.py',ROOT/'scripts/npc_travel_language.py'):
            binding.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        proof=dict(manifest=apk.version,inputs=binding.inputs,native_scripts=binding.script_sources,selections=selected,content=content,font_sources=font_sources,font_config=font_json_proof,unresolved_addresses=unresolved,identical_dependencies=binding.identical_dependencies,language_sources=language_sources,settings=dict(asset=settings_row,original=identity(settings),original_sha256=sha(settings.get_raw_data()),source=apk.provenance(settings),emoji_mask_color=mask),resources=binding.proof,recovery=recovery.proof,staged_outputs=outputs,references=refs,scope='Complete current emoji renderer prefabs and resolved original subresources, retaining native objects, script fields, fonts, sprites, skeletons, animations and original mask color. Unresolved configured addresses are explicit gaps; no substitute assets are generated. Full chat-tip hierarchy and scene ownership remain separate boundaries.')
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Staged complete original emoji renderer prefabs',len(outputs),flush=True)
    finally:apk.close()

def install(work):
    proof=json.loads((work/RECEIPT.name).read_bytes())
    for rel,digest in proof['inputs'].items():
        if sha((ROOT/rel).read_bytes())!=digest:raise ValueError('Changed original emoji input '+rel)
    for row in proof['native_scripts'].values():
        p=ROOT/row['path']
        if sha(p.read_bytes())!=row['sha256'] or sha(Path(str(p)+'.meta').read_bytes())!=row['meta_sha256']:raise ValueError('Changed native emoji script '+str(p))
    previous=json.loads(RECEIPT.read_bytes()).get('installed_outputs',{}) if RECEIPT.exists() else {}
    proof['installed_outputs']=install_staged_assets(work,work/'chat-emoji-assets',proof['staged_outputs'],DEST,'chat-emoji',previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Installed native emoji renderer prefabs',len(proof['installed_outputs']),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);p.add_argument('--install',action='store_true');a=p.parse_args();(install if a.install else prepare)(a.workspace)
