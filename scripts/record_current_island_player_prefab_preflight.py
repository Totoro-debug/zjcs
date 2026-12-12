"""Inspect the pinned original 3001 prefab and record actual unresolved bindings."""
from official_source import current_version
import argparse,json
from pathlib import Path
from official_apk import ROOT
from official_manifest import read_asset_manifest
from native_spine_assets import sha
from prepare_current_partner_native import documents
from prepare_current_island_npc_views import IslandNpcRecovery
from prepare_current_island_player_prefab import PlayerBinding

OUT=ROOT/'assets/reference/official-map/current-island-player-prefab-preflight-source-manifest.json'

def main(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ecentity_map_maproot_maproot_10.bundle')
    binding=PlayerBinding(work,recovery=recovery,allow_checkpoint=True);apk=recovery.apk
    try:
        if apk.version!=current_version():raise ValueError('Pinned current source required')
        index=apk.asset('config_ec','/index.g.txt');directories=json.loads(index.read().m_Script)
        directory,=[d for d,classes in directories.items() if 3001 in classes]
        path='Assets/Prefabs/EcEntity/'+directory+'/3001.prefab'
        rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));row,=[r for r in rows if r['path']==path]
        original=apk.asset(row['bundle'],'/3001.prefab');native_path=path.removeprefix('Assets/');native=documents((recovery.native/native_path).read_text('utf8'))
        root,=[key for key,doc in native.items() if doc.get('GameObject',{}).get('m_Name')=='3001']
        recovery.recover('3001',work/'recovered',bundle=row['bundle'],native_relative=native_path,source_root=original,native_root_id=root)
        panel=recovery.outputs[-1][2];managed={}
        def inspect(value):
            if isinstance(value,dict):
                if set(value)=={'class','ns','asm'} and value['class']:
                    key=(value['class'],value['ns'],value['asm']);target=binding.managed_types.get(value['class'])
                    managed[key]=dict(original=value,target=target['target'] if target else None,source=target['source'].relative_to(ROOT).as_posix() if target else None)
                for item in value.values():inspect(item)
            elif isinstance(value,list):
                for item in value:inspect(item)
        inspect(panel['documents'])
        scripts=[]
        for entry in panel['scripts']:
            name='.'.join(filter(None,[entry['namespace'],entry['type']]))
            scripts.append(dict(entry,fullName=name,bound=name in binding.scripts,target=binding.scripts.get(name)))
        assets=ROOT/'assets/reference/official-map/current-island-player-playables-source-manifest.json';proof=json.loads(assets.read_bytes())
        if proof['manifest']!=apk.version:raise ValueError('Current player playable source differs')
        for relative,digest in proof['installed_outputs'].items():
            if sha((ROOT/relative).read_bytes())!=digest:raise ValueError('Changed verified native player playable '+relative)
        playables={item['original']:item for item in proof['selections']};resolved={};unresolved={}
        for key,value in panel['unresolved'].items():
            selected=playables.get(key)
            if selected:resolved[key]=dict(original=value,asset=selected['asset'],pointer=selected['pointer'],resource=selected['resource'])
            else:unresolved[key]=value
        inputs=dict(binding.inputs)
        for p in (Path(__file__),ROOT/'scripts/prepare_current_island_player_prefab.py',assets):inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
        result=dict(manifest=apk.version,mapClassId=10,characterClassId=3001,sourcePrefab=path,sourceAsset=row,
            sourceIndex=dict(source=apk.provenance(index),object_sha256=sha(index.get_raw_data())),
            documents=len(panel['documents']),scripts=scripts,native_scripts=binding.script_sources,managedBindings=list(managed.values()),resolvedPlayables=resolved,unresolved=unresolved,
            recovery=recovery.proof,inputs=inputs,
            scope='Read-only source preflight of the current complete player hierarchy. Mono and managed-reference availability is derived from the actual recovered documents and current binding registry. Recovered playable identities are matched exactly against verified installed payloads; availability does not prove formal player construction or runtime integration.')
        OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')
        print('Unbound Mono scripts:',[r['type'] for r in scripts if not r['bound']])
        print('Unbound managed types:',[r['original'] for r in managed.values() if not r['target']])
        print('Unresolved external objects:',len(unresolved))
    finally:apk.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);main(p.parse_args().workspace)
