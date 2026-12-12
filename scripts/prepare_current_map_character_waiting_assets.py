"""Recover the original waiting icon GUID and parser-selected action sprites."""
from official_source import current_version
import argparse,hashlib,json
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_island_npc_views import IslandNpcRecovery
from prepare_current_chat_emoji_assets import EmojiBinding
from home_native_prefab import register_script
from home_native_assets import write_staged_assets,verify_staged_asset_references,install_staged_assets
from native_spine_assets import sha

RECEIPT=ROOT/'assets/reference/official-map/current-map-character-waiting-assets-source-manifest.json'
DEST=ROOT/'unity/Assets/Official/World/Shared/MapCharacterWaitingNativeCurrent'
WAITING_GUID='647a61b3bb9b51f4ca57e792b8365bf2'

class WaitingBinding(EmojiBinding):
    def register_scripts(self):
        super().register_scripts()
        register_script(self,'MapCharacterActionWaitingIconSprite',ROOT/'unity/Assets/Game/Runtime/Official/MapCharacterWaiting/MapCharacterActionWaitingIconSprite.cs')

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ecentity_map_maproot_maproot_10.bundle');binding=WaitingBinding(work,recovery=recovery,allow_checkpoint=True);apk=recovery.apk
    try:
        if apk.version!=current_version():raise ValueError('Pinned current source required')
        snapshot=work/'map-character-waiting-config.json';config=json.loads(snapshot.read_bytes())
        if config['Manifest']!=apk.version or not config['Rows']:raise ValueError('Run the original ChatActionInfoParser before recovering resources')
        binding.inputs[snapshot.relative_to(ROOT).as_posix()]=sha(snapshot.read_bytes())
        rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));row,=[r for r in rows if r['guid']==WAITING_GUID]
        prefab=binding.bind_prefab(row);index,=[i for i,(_,token,_) in enumerate(binding.queue) if token==prefab['pointer']['guid']];_,token,data=binding.queue[index];binding.queue[index]=Path('Resources/MapCharacterWaiting/WaitingIcon.prefab'),token,data
        entries=[dict(Path=row['path'],AssetGuid=row['guid'],Asset=prefab['pointer'])];content=[]
        for path in sorted(set(r['SubResourcePath'] for r in config['Rows'] if r['SubResourcePath'])):
            address='Assets/Image/'+path;selected,=[r for r in rows if r['address']==address or r['path']==address or r['path']==address+'.png']
            pointer,proof=binding.resource(selected,'Sprite');proof['address']=address;content.append(proof);entries.append(dict(Path=address,AssetGuid=selected['guid'],Asset=pointer))
        script=ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs';register_script(binding,'Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog',script)
        token=hashlib.md5(b'zjcs:map-character-waiting-current:catalog').hexdigest();binding.script_guids.add(token)
        fields=dict(m_ObjectHideFlags=0,m_CorrespondingSourceObject={'fileID':0},m_PrefabInstance={'fileID':0},m_PrefabAsset={'fileID':0},m_GameObject={'fileID':0},m_Enabled=1,m_EditorHideFlags=0,m_Script=binding.scripts['Zjcs.Offline.ProfessionUI.OfflineProfessionImageCatalog'],m_Name='Resources',m_EditorClassIdentifier='',Entries=entries)
        binding.queue.append((Path('Resources/MapCharacterWaiting/Resources.asset'),token,{11400000:{'MonoBehaviour':fields}}));binding.resolve_all()
        remap={t:hashlib.md5(('zjcs:map-character-waiting-current:'+apk.version+':'+t).encode()).hexdigest() for _,t,_ in binding.queue}
        def rewrite(v):
            if isinstance(v,dict):return {k:remap.get(x,x) if k=='guid' and isinstance(x,str) else rewrite(x) for k,x in v.items()}
            if isinstance(v,list):return [rewrite(x) for x in v]
            return v
        binding.queue=[(p,remap[t],rewrite(d)) for p,t,d in binding.queue];prefab=rewrite(prefab);content=rewrite(content)
        outputs=write_staged_assets(binding.queue,work/'map-character-waiting-assets');refs=verify_staged_asset_references(work/'map-character-waiting-assets',outputs,binding.script_sources)
        for p in (Path(__file__),ROOT/'scripts/prepare_current_map_character_waiting.py',ROOT/'scripts/prepare_current_island_player_prefab.py'):
            binding.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        proof=dict(manifest=apk.version,inputs=binding.inputs,native_scripts=binding.script_sources,prefab=prefab,action_sprites=content,recovery=recovery.proof,staged_outputs=outputs,references=refs,scope='Exact GUID-selected waiting-icon native hierarchy, original local transforms, sprite binding and all current parser-selected action sprites with native dependency closure. No substitute group state or interaction is supplied.')
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Staged original waiting icon and action sprites',len(content),'files',len(outputs),flush=True)
    finally:apk.close()

def install(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    proof=json.loads((work/RECEIPT.name).read_bytes())
    for p,h in proof['inputs'].items():
        if sha((ROOT/p).read_bytes())!=h:raise ValueError('Changed waiting-icon source '+p)
    for row in proof['native_scripts'].values():
        p=ROOT/row['path']
        if sha(p.read_bytes())!=row['sha256'] or sha(Path(str(p)+'.meta').read_bytes())!=row['meta_sha256']:raise ValueError('Changed waiting-icon script '+str(p))
    proof['installed_outputs']=install_staged_assets(work,work/'map-character-waiting-assets',proof['staged_outputs'],DEST,'map-character-waiting-current')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);p.add_argument('--install',action='store_true');a=p.parse_args();(install if a.install else prepare)(a.workspace)
