"""Recover the four exact current Map10 player action prefabs independently."""
import argparse, hashlib, json
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from native_spine_assets import sha
from home_native_assets import write_staged_assets, verify_staged_asset_references, install_staged_assets
from prepare_current_island_player_prefab import PlayerBinding
from prepare_current_island_npc_views import IslandNpcRecovery

NAMES = ('22021_slide_playable','22021_run_playable','22021_die_playable','player_enter_playable')
RECEIPT = ROOT / 'assets/reference/official-map/current-island-player-playables-source-manifest.json'

def install(work):
    work = work.resolve()
    if work.parent != ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():
        raise ValueError('Owned validation workspace required')
    proof = json.loads((work/RECEIPT.name).read_text('utf8'))
    for relative, expected in proof['inputs'].items():
        if sha((ROOT/relative).read_bytes()) != expected:
            raise ValueError('Player playable input changed: ' + relative)
    proof['installed_outputs'] = install_staged_assets(work, work/'island-player-playable-assets',
        proof['staged_outputs'], ROOT/'unity/Assets/Official/World/Map/10/NativeRootCurrent',
        'current-island-player-playables')
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

def prepare(work):
    work=work.resolve()
    if work.parent != ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file(): raise ValueError('Owned validation workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_share_5a245693042bfefc48f196f0a4e1e6fe.bundle')
    binding=PlayerBinding(work,recovery=recovery,allow_checkpoint=True); apk=recovery.apk
    rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive)); selections=[]
    bundles={'22021_slide_playable':'defaultpackage_share_5a245693042bfefc48f196f0a4e1e6fe.bundle','22021_run_playable':'defaultpackage_share_e80258fa9dbb7f62767ace220b4e65b7.bundle','22021_die_playable':'defaultpackage_share_1812bd0f6bf2c2478ddbb0f725c141da.bundle','player_enter_playable':'defaultpackage_share_d4ea6142c2fe3480a8216e9353e288ff.bundle'}
    for name in NAMES:
        bundle=bundles[name]; path='Assets/Prefabs/Playables/EC/ActionWorld/'+name+'.prefab'
        row=dict(bundle=bundle,path=path,guid='')
        selected=binding.bind_prefab(row); idx,=[i for i,(_,token,_) in enumerate(binding.queue) if token==selected['pointer']['guid']]
        _,token,payload=binding.queue[idx]; target=Path('Resources/Map10/Native/PlayerPlayables')/(name+'.prefab'); binding.queue[idx]=target,token,payload
        selected.update(name=name,resource=target.with_suffix('').relative_to('Resources').as_posix()); selections.append(selected)
    registry={'Manifest':apk.version,'Entries':[{'ClassId':3001,'Kind':'player-playable','Name':name,
        'OriginalPath':'Assets/Prefabs/Playables/EC/ActionWorld/'+name+'.prefab',
        'Resource':'Map10/Native/PlayerPlayables/'+name} for name in NAMES]}
    binding.queue.append((Path('Resources/Map10/Native/PlayerPlayables/registry.json'),
        hashlib.md5(b'zjcs:island-player-playable-registry').hexdigest(),
        (json.dumps(registry,ensure_ascii=False,indent=2)+'\n').encode()))
    binding.resolve_all(); remap={token:hashlib.md5(('zjcs:island-player-playables:'+apk.version+':'+token).encode()).hexdigest() for _,token,_ in binding.queue}
    def rewrite(v):
        if isinstance(v,dict): return {k:remap.get(x,x) if k=='guid' and isinstance(x,str) else rewrite(x) for k,x in v.items()}
        if isinstance(v,list): return [rewrite(x) for x in v]
        return v
    binding.queue=[(p,remap[t],rewrite(d)) for p,t,d in binding.queue]; selections=rewrite(selections)
    staged=work/'island-player-playable-assets'; outputs=write_staged_assets(binding.queue,staged); refs=verify_staged_asset_references(staged,outputs,binding.script_sources)
    for p in (Path(__file__),ROOT/'scripts/prepare_current_island_player_prefab.py',ROOT/'scripts/native_spine_assets.py'):
        binding.inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    proof=dict(manifest=apk.version,names=NAMES,inputs=binding.inputs,native_scripts=binding.script_sources,selections=selections,recovery=recovery.proof,staged_outputs=outputs,references=refs,scope='Four exact current Map10 player action prefabs recovered through original source CABs and native converted hierarchy. 3001 prefab remains pending MyEquipAgent and further player-only controllers.')
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n'); apk.close(); print('Staged exact player playables',len(outputs),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workspace',type=Path,required=True)
    p.add_argument('--install',action='store_true');args=p.parse_args();prepare(args.workspace)
    if args.install: install(args.workspace)
