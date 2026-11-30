"""Stage complete current NPC selector portraits, backgrounds and skill sprites."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import Apk, ROOT
from official_manifest import read_asset_manifest
from prepare_current_battle_hud import identity, work_directory
from prepare_current_hud_images import HudSprites
from prepare_current_dungeon_route_resources import open_current_recovery


class SelectionImages(HudSprites):
    def __init__(self, apk):
        super().__init__(apk)
        self.folder=ROOT/'unity/Assets/Official/NpcAdventure/Images'

    def write(self, kind, obj, native):
        row=super().write(kind,obj,native)
        meta=Path(str(ROOT/row['path'])+'.meta')
        token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-npc-selection:'+kind+':'+row['identity'].lower()).hex
        self.outputs[meta]=self.outputs[meta].replace(row['guid'].encode(),token.encode())
        row['guid']=token
        if 'expected' in row: row['expected']['guid']=token
        return row


def stage(work):
    work=work_directory(work);folder=work/'current-npc-selection-images';folder.mkdir(exist_ok=True)
    data_path=work/'current-npc-selection-data/selection-data.json'
    data=json.loads(data_path.read_bytes());recovery,_=open_current_recovery(work);apk=recovery.apk
    try:
        if data['manifest']!=apk.version: raise ValueError('Use current NPC selection tables')
        tables=data['tables'];paths=set();skills=set()
        # These collaboration partners remain closed by the existing offline policy.
        policy=ROOT/'docs/common/offline-access.md'
        closed=set(range(11015,11023))
        npcs=[row for row in tables['npc'] if row['Id'] not in closed and row['NpcType']==4 and row['CanDevelop'] and row['FightEntityId']>0]
        npc_ids={row['Id'] for row in npcs}
        profession_ids={row['ProfessionDetailId'] for row in tables['npc_level_detail'] if row['ClassId'] in npc_ids}
        for row in npcs:
            paths.update(value for value in (row['FigureImage'],row['SmallBgImage']) if value)
        for row in tables['npc_profession_detail']:
            if row['ClassId'] not in profession_ids: continue
            skills.update(row['ActiveSkills'] or []);skills.update(row['PassiveSkills'] or [])
        item_rows={row['ClassId']:row for row in tables['item']}
        missing=sorted(skills-item_rows.keys())
        if missing: raise ValueError('Resolve native NPC skill definitions before selecting art: '+str(missing))
        paths.update(item_rows[value]['RawIcon'] for value in skills if item_rows[value]['RawIcon'])
        addresses=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));by_address={}
        for row in addresses: by_address.setdefault(row['address'].lower(),[]).append(row)
        native=SelectionImages(apk);sprites={};bundles={}
        def container(bundle):
            if bundle not in bundles:
                grouped={}
                for name,pointer in apk.container(bundle):
                    obj=pointer.deref()
                    if obj.type.name=='Sprite': grouped.setdefault(name.lower(),[]).append(obj)
                bundles[bundle]=grouped
            return bundles[bundle]
        for icon in sorted(paths):
            address='Assets/Image/'+icon;matches=by_address.get(address.lower(),[])
            if len(matches)>1: raise ValueError('Ambiguous current selector address: '+address)
            if matches:
                asset,=matches;objects=container(asset['bundle']).get(asset['path'].lower(),[])
            else:
                # Addressable catalogs can omit a Sprite still present in a selected bundle.
                # Resolve the exact container path, never substitute a similarly named image.
                parent=address.rsplit('/',1)[0].lower()+'/'
                candidate_bundles=sorted({r['bundle'] for r in addresses if r['path'].lower().startswith(parent)})
                hits=[]
                for bundle in candidate_bundles:
                    for native_path,found in container(bundle).items():
                        if str(Path(native_path).with_suffix('')).replace('\\','/').lower()==address.lower():
                            hits.extend((bundle,native_path,obj) for obj in found)
                if len(hits)!=1: raise ValueError('Resolve exact current Sprite container '+address+': '+str(len(hits)))
                bundle,native_path,obj=hits[0];objects=[obj]
                asset=dict(address=address,path=native_path,bundle=bundle,indexed_address=False)
            unique={str(obj.assets_file.name)+':'+str(obj.path_id):obj for obj in objects}
            if len(unique)!=1: raise ValueError('Resolve actual current selector Sprite '+address+': '+str(len(unique)))
            obj,=unique.values();row=native.sprite(obj)
            sprites[icon]=dict(address=asset,row=row,source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
            if len(sprites)%50==0: print('Staged current selector sprites:',len(sprites),'/',len(paths),flush=True)
        settings,=[r for r in addresses if r['path'].endswith('/NpcAdventureSettings.asset')]
        settings_object=apk.asset(settings['bundle'],settings['path'])
        professions=[]
        for entry in recovery.fields(settings_object)['ProfessionDatas']:
            asset_guid=entry['IconSpriteProxy']['mAssetGuid']
            asset,=[r for r in addresses if r['guid']==asset_guid]
            objects=container(asset['bundle']).get(asset['path'].lower(),[])
            unique={str(o.assets_file.name)+':'+str(o.path_id):o for o in objects}
            if len(unique)!=1: raise ValueError('Resolve actual native profession icon: '+asset_guid)
            obj,=unique.values();row=native.sprite(obj)
            professions.append(dict(profession=entry['Profession'],asset_guid=asset_guid,address=asset,row=row,
                source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest()))
        outputs=[]
        for path,raw in native.outputs.items():
            target=folder/'staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            outputs.append(dict(path=path.relative_to(ROOT).as_posix(),previous=identity(path)if path.is_file()else None,staged=identity(target)))
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),
            data=identity(data_path),offline_policy=identity(policy),closed_collaboration_npc_ids=sorted(closed),npc_ids=sorted(npc_ids),profession_detail_ids=sorted(profession_ids),bindings=sprites,professions=professions,profession_settings=dict(address=settings,source=apk.provenance(settings_object),object_sha256=hashlib.sha256(settings_object.get_raw_data()).hexdigest()),sprites=list(native.sprites.values()),textures=list(native.textures.values()),outputs=outputs,
            scope='Complete current NPC figures, small backgrounds and configured skill item sprites staged. Current profession icon settings are included. Production catalog binding, import/render validation and retirement remain required.')
        (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
        print('Staged current selector images:',len(sprites),'sprites;',len(native.textures),'complete textures.')
    finally: apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve())
