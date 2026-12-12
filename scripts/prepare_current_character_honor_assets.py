"""Recover the pinned honor config and every selected original world-title prefab."""
from official_source import current_version
import argparse,hashlib,json
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from native_spine_assets import sha
from prepare_partner_card_native import guid
from home_native_prefab import register_script
from home_native_assets import write_staged_assets,verify_staged_asset_references,install_staged_assets
from prepare_current_island_player_prefab import PlayerBinding
from prepare_current_island_npc_views import IslandNpcRecovery
from npc_travel_language import language

RECEIPT=ROOT/'assets/reference/official-map/current-character-honor-assets-source-manifest.json'
DEST=ROOT/'unity/Assets/Official/World/Shared/NativeCharacterHonorsCurrent'

class HonorBinding(PlayerBinding):
    def register_scripts(self):
        super().register_scripts()
        register_script(self,'HonorTitlePlayableConfig',ROOT/'unity/Assets/Game/Runtime/Official/CharacterHonorPlayables/HonorTitlePlayableConfig.cs')
        register_script(self,'MyPlayableAnimation',ROOT/'unity/Assets/Game/Runtime/Official/StoryPlayables/MyPlayableAnimation.cs')
        register_script(self,'MultiFontTextMaterial',ROOT/'unity/Assets/Game/Runtime/Official/ActivityBattleUI/MultiFontTextMaterial.cs')

def install(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    proof=json.loads((work/RECEIPT.name).read_bytes())
    for p,h in proof['inputs'].items():
        if sha((ROOT/p).read_bytes())!=h:raise ValueError('Changed honor asset input '+p)
    proof['installed_outputs']=install_staged_assets(work,work/'character-honor-assets',proof['staged_outputs'],DEST,'current-character-honors')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ecentity_map_maproot_maproot_10.bundle');binding=HonorBinding(work,recovery=recovery,allow_checkpoint=True);apk=recovery.apk
    try:
        if apk.version!=current_version():raise ValueError('Pinned current source required')
        rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));by_guid={row['guid']:row for row in rows}
        path='Assets/ScriptableConfig/Modules/HonorTitle/HonorTitlePlayableConfig.asset';row,=[row for row in rows if row['path']==path]
        original,=[ptr.deref() for name,ptr in apk.container(row['bundle']) if name.casefold()==path.casefold()]
        native=binding.native/path.removeprefix('Assets/');token=guid(Path(str(native)+'.meta'));binding.objects[token]=original;binding.assets[token]=native
        config=binding.load(token);index,=[i for i,(_,key,_) in enumerate(binding.queue) if key==config['guid']];_,key,data=binding.queue[index];binding.queue[index]=Path('Resources/MapCharacterHonors/Config.asset'),key,data
        fields=recovery.fields(original);selections=[]
        for entry in fields['HonorTitlePlayables']['mSerializeBuffer']:
            title=entry['Key'];original_guid=entry['Value']['mAssetGuid'];selected=binding.bind_prefab(by_guid[original_guid]);index,=[i for i,(_,key,_) in enumerate(binding.queue) if key==selected['pointer']['guid']]
            _,key,data=binding.queue[index];target=Path('Resources/MapCharacterHonors/Playables')/(str(title)+'.prefab');binding.queue[index]=target,key,data
            selected.update(titleId=title,originalGuid=original_guid,resource=target.with_suffix('').relative_to('Resources').as_posix());selections.append(selected)
            print('Recovered original honor title',title,flush=True)
        binding.resolve_all()
        keys=set()
        def labels(value):
            if isinstance(value,dict):
                for key,item in value.items():
                    if key in ('mKey','myKey') and isinstance(item,str) and item and item!='{0}':keys.add(item)
                    labels(item)
            elif isinstance(value,list):
                for item in value:labels(item)
        for _,_,data in binding.queue:labels(data)
        texts,language_sources=language(sorted(keys),apk.source)
        if set(texts)!=keys:raise ValueError('Missing original honor language keys: '+str(keys-set(texts)))
        binding.queue.append((Path('Resources/MapCharacterHonors/texts.json'),hashlib.md5(b'zjcs:current-character-honors:texts').hexdigest(),(json.dumps(dict(manifest=apk.version,texts=[dict(key=k,text=v) for k,v in texts.items()]),ensure_ascii=False,indent=2)+'\n').encode()))
        remap={key:hashlib.md5(('zjcs:current-character-honors:'+apk.version+':'+key).encode()).hexdigest() for _,key,_ in binding.queue}
        def rewrite(value):
            if isinstance(value,dict):return {k:remap.get(v,v) if k=='guid' and isinstance(v,str) else rewrite(v) for k,v in value.items()}
            if isinstance(value,list):return [rewrite(v) for v in value]
            return value
        binding.queue=[(p,remap[key],rewrite(data)) for p,key,data in binding.queue];selections=rewrite(selections)
        registry=dict(Manifest=apk.version,Entries=[dict(OriginalGuid=s['originalGuid'],Resource=s['resource'],TitleId=s['titleId']) for s in selections]);target=Path('Resources/MapCharacterHonors/registry.json')
        binding.queue.append((target,hashlib.md5(b'zjcs:current-character-honors:registry').hexdigest(),(json.dumps(registry,ensure_ascii=False,indent=2)+'\n').encode()))
        outputs=write_staged_assets(binding.queue,work/'character-honor-assets');refs=verify_staged_asset_references(work/'character-honor-assets',outputs,binding.script_sources)
        for p in (Path(__file__),ROOT/'scripts/prepare_current_island_player_prefab.py'):
            binding.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        proof=dict(manifest=apk.version,config=dict(source=apk.provenance(original),fields_sha256=sha(json.dumps(fields,sort_keys=True).encode()),resource='MapCharacterHonors/Config'),selections=selections,inputs=binding.inputs,native_scripts=binding.script_sources,recovery=recovery.proof,language_sources=language_sources,staged_outputs=outputs,references=refs,scope='Original full honor-title configuration and all GUID-selected world title prefab hierarchies and native dependency closure. Config and controller scripts retain original fields and references; resource registry maps original GUIDs to their exact local payloads. Runtime verification and complete player construction remain required.')
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Staged original world honor titles',len(selections),'files',len(outputs),flush=True)
    finally:apk.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);p.add_argument('--install',action='store_true');a=p.parse_args();prepare(a.workspace)
    if a.install:install(a.workspace)
