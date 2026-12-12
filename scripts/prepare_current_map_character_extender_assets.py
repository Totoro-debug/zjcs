"""Recover the exact GUID-selected sliding-arrow hierarchy used by player 3001."""
from official_source import current_version
import argparse,hashlib,json
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from native_spine_assets import sha
from home_native_assets import write_staged_assets,verify_staged_asset_references,install_staged_assets
from prepare_current_island_player_prefab import PlayerBinding
from prepare_current_island_npc_views import IslandNpcRecovery

RECEIPT=ROOT/'assets/reference/official-map/current-map-character-extender-assets-source-manifest.json'
DEST=ROOT/'unity/Assets/Official/World/Shared/NativeCharacterExtendersCurrent'
GUID='c64390ac36babf04192f7d65b2e40ef1'

def install(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    proof=json.loads((work/RECEIPT.name).read_bytes())
    for p,h in proof['inputs'].items():
        if sha((ROOT/p).read_bytes())!=h:raise ValueError('Changed extender input '+p)
    proof['installed_outputs']=install_staged_assets(work,work/'character-extender-assets',proof['staged_outputs'],DEST,'current-map-character-extenders')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ecentity_map_maproot_maproot_10.bundle');binding=PlayerBinding(work,recovery=recovery,allow_checkpoint=True);apk=recovery.apk
    try:
        if apk.version!=current_version():raise ValueError('Pinned current source required')
        rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));row,=[r for r in rows if r['guid']==GUID]
        selection=binding.bind_prefab(row);index,=[i for i,(_,token,_) in enumerate(binding.queue) if token==selection['pointer']['guid']]
        _,token,payload=binding.queue[index];target=Path('Resources/MapCharacterExtenders/SlideArrow.prefab');binding.queue[index]=target,token,payload
        binding.resolve_all();remap={token:hashlib.md5(('zjcs:current-character-extenders:'+apk.version+':'+token).encode()).hexdigest() for _,token,_ in binding.queue}
        def rewrite(v):
            if isinstance(v,dict):return {k:remap.get(x,x) if k=='guid' and isinstance(x,str) else rewrite(x) for k,x in v.items()}
            if isinstance(v,list):return [rewrite(x) for x in v]
            return v
        binding.queue=[(p,remap[t],rewrite(d)) for p,t,d in binding.queue];selection=rewrite(selection)
        outputs=write_staged_assets(binding.queue,work/'character-extender-assets');refs=verify_staged_asset_references(work/'character-extender-assets',outputs,binding.script_sources)
        for p in (Path(__file__),ROOT/'scripts/prepare_current_island_player_prefab.py'):
            binding.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        proof=dict(manifest=apk.version,originalGuid=GUID,selection=selection,resource='MapCharacterExtenders/SlideArrow',inputs=binding.inputs,native_scripts=binding.script_sources,recovery=recovery.proof,staged_outputs=outputs,references=refs,scope='Exact original GUID-selected player sliding-arrow prefab and native dependency closure; complete hierarchy and resource binding, without replacement graphics. Owning map movement/slide services and full player construction remain required.')
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Staged original sliding-arrow closure',len(outputs),flush=True)
    finally:apk.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);p.add_argument('--install',action='store_true');a=p.parse_args();prepare(a.workspace)
    if a.install:install(a.workspace)
