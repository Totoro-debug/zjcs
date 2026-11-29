"""Stage current reward metadata and complete native sprites in generic paths."""
import argparse
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from official_manifest import read_asset_manifest
from prepare_current_battle_hud import identity,work_directory
from prepare_current_hud_images import HudSprites
from prepare_daily_dungeon_reward_icons import build
from prepare_partner_card_native import guid


CATALOG=ROOT/'unity/Assets/Game/Resources/Dungeons/DailyDungeonRewardAssetCatalog.asset'
SCRIPT=ROOT/'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonRewardAssetCatalog.cs'
OLD=ROOT/'unity/Assets/Official/Dungeons/884_156692/RewardIcons'


class RewardImages(HudSprites):
    def __init__(self,apk):
        super().__init__(apk);self.folder=ROOT/'unity/Assets/Official/Dungeons/Rewards'

    def write(self,kind,obj,native):
        row=super().write(kind,obj,native);meta=Path(str(ROOT/row['path'])+'.meta')
        token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-reward:'+kind+':'+row['identity'].lower()).hex
        self.outputs[meta]=self.outputs[meta].replace(row['guid'].encode(),token.encode());row['guid']=token
        if 'expected'in row:row['expected']['guid']=token
        return row


def stage(work,folder_name='current-dungeon-reward-catalog'):
    if not folder_name.startswith('current-dungeon-reward-')or Path(folder_name).name!=folder_name:
        raise ValueError('Use an owned reward staging folder name')
    work=work_directory(work);folder=work/folder_name;folder.mkdir(exist_ok=True)
    data=build(metadata_only=True);apk=data['apk']
    try:
        for path in data['configs']:
            configuration=json.loads(path.read_bytes())
            if configuration.get('manifest',configuration.get('Manifest'))!=apk.version:
                raise ValueError('Use current reward selection inputs: '+str(path))
        types=data['item_types'];selected=[]
        for item_id in sorted(data['item_ids']):
            row=data['items'][item_id];kind=row['ItemType'];piece_count=0
            if kind==types['CommonEquipPiece']:piece_count=data['equip_piece_merges'][item_id]['PieceMergeCount']
            if kind==types['CommonItemPiece']:piece_count=data['item_piece_merges'][item_id]['PieceMergeCount']
            description='item_'+str(item_id)+'_desc'
            if kind in data['skill_piece_types']:description='item_desc_skillpiece'
            elif kind==types['TreasurePiece']:description='treasure_piece_desc'
            selected.append(dict(itemId=item_id,quality=row['Quality'],itemType=kind,itemTypeName=data['item_type_names'][kind],
                nameKey='item_'+str(item_id)+'_name',typeKey='ItemType.'+data['item_type_names'][kind],descriptionKey=description,
                functionDescriptionKey='item_'+str(item_id)+'_func_desc',pieceMergeCount=piece_count,canOverlap=int(row['CanOverlap']),
                showPlayerItemCount=int(row['ShowPlayerItemCount']),detailDialogType=data['detail_dialog_type'](row),showPieceIcon=int(row['ShowPieceIcon']),
                isEquipment=int(kind in data['equip_types']),isCommonEquipmentPiece=int(kind==types['CommonEquipPiece']),
                isRandomReward=int(kind==types['RandomReward']),isFiltrationItem=int(data['is_filtration_item'](row)),rawIcon=row['RawIcon']))
        addresses=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));by_address={}
        for address in addresses:by_address.setdefault(address['address'].lower(),[]).append(address)
        native=RewardImages(apk);sprites={};bundles={}
        for icon in sorted({row['rawIcon']for row in selected}):
            address='Assets/Image/'+icon;matches=by_address.get(address.lower(),[])
            if len(matches)!=1:raise ValueError('Resolve current official sprite address '+address+': '+str(len(matches)))
            asset,=matches;bundle=asset['bundle']
            if bundle not in bundles:
                grouped={}
                for name,pointer in apk.container(bundle):
                    obj=pointer.deref()
                    if obj.type.name=='Sprite':grouped.setdefault(name.lower(),[]).append(obj)
                bundles[bundle]=grouped
            objects=bundles[bundle].get(asset['path'].lower(),[])
            unique={str(obj.assets_file.name)+':'+str(obj.path_id):obj for obj in objects}
            if len(unique)!=1:raise ValueError('Resolve the actual native sprite '+address+': '+str(len(unique)))
            obj,=unique.values();sprite=native.sprite(obj)
            sprites[icon]=dict(address=asset,row=sprite,source=apk.provenance(obj),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
            if len(sprites)%50==0:print('Staged current reward sprites',len(sprites),'/',len({r['rawIcon']for r in selected}),flush=True)
        text=('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &11400000\nMonoBehaviour:\n'
            '  m_ObjectHideFlags: 0\n  m_CorrespondingSourceObject: {fileID: 0}\n  m_PrefabInstance: {fileID: 0}\n'
            '  m_PrefabAsset: {fileID: 0}\n  m_GameObject: {fileID: 0}\n  m_Enabled: 1\n  m_EditorHideFlags: 0\n'
            '  m_Script: {fileID: 11500000, guid: '+guid(Path(str(SCRIPT)+'.meta'))+', type: 3}\n'
            '  m_Name: DailyDungeonRewardAssetCatalog\n  m_EditorClassIdentifier:\n  manifest: '+apk.version+'\n  items:\n')
        for row in selected:
            text+='  - itemId: '+str(row['itemId'])+'\n'
            for key,value in row.items():
                if key not in ('itemId','rawIcon'):text+='    '+key+': '+str(value)+'\n'
            sprite=sprites[row['rawIcon']]['row'];text+='    sprite: {fileID: 21300000, guid: '+sprite['guid']+', type: 2}\n'
        native.outputs[CATALOG]=text.encode();native.outputs[Path(str(CATALOG)+'.meta')]=Path(str(CATALOG)+'.meta').read_bytes()
        port=SCRIPT.read_text('utf-8-sig').replace('private const string ExpectedManifest = "884_156692";',
            'private const string ExpectedManifest = "'+apk.version+'";')
        if 'private const string ExpectedManifest = "'+apk.version+'";'not in port:
            raise ValueError('Review the independently changed reward catalog provider')
        old_counts={'EquipDetailDialog':861,'CommonEquipPieceUseDetailDialog':71,'CommonItemPieceUseDetailDialog':1,'ItemDetailDialog':231}
        counts=dict(data['detail_dialog_counts'])
        if set(counts)!=set(old_counts):raise ValueError('Migrate newly needed native item-detail dialog families')
        for name,count in counts.items():
            before='["'+name+'"] = '+str(old_counts[name]);after='["'+name+'"] = '+str(count)
            if before not in port and after not in port:raise ValueError('Review the reward dialog coverage guard')
            port=port.replace(before,after)
        if 'items.Length != 1164'not in port and 'items.Length != '+str(len(selected))not in port:
            raise ValueError('Review the current reward count guard')
        port=port.replace('items.Length != 1164','items.Length != '+str(len(selected)))
        native.outputs[SCRIPT]=port.encode();native.outputs[Path(str(SCRIPT)+'.meta')]=Path(str(SCRIPT)+'.meta').read_bytes()
        outputs=[]
        for path,raw in native.outputs.items():
            target=folder/'staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
            outputs.append(dict(path=path.relative_to(ROOT).as_posix(),previous=identity(path)if path.is_file()else None,staged=identity(target)))
        retired=[p for p in OLD.rglob('*')if p.is_file()]
        if Path(str(OLD)+'.meta').is_file():retired.append(Path(str(OLD)+'.meta'))
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),
            metadata_generator=identity(ROOT/'scripts/prepare_daily_dungeon_reward_icons.py'),factory_compatibility=data['factory_compatibility'],
            inputs=data['inputs'],code_inputs=data['code_inputs'],code_sources=data['code_sources'],
            selection=[identity(p)for p in data['configs']],items=selected,bindings=sprites,
            sprites=list(native.sprites.values()),textures=list(native.textures.values()),outputs=outputs,
            retire=[identity(p)for p in sorted(retired)],detail_dialog_counts=counts,
            scope='All current configured dungeon and achievement reward items; original metadata factory branches and complete native Sprite geometry/atlas/texture payloads staged at generic paths. Import, rendered validation, catalog installation and old payload deletion remain pending.')
        (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
        print('Staged current reward catalog:',len(selected),'items,',len(sprites),'sprites,',len(native.textures),'complete textures.',flush=True)
    finally:apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);parser.add_argument('--folder-name',default='current-dungeon-reward-catalog');args=parser.parse_args();stage(args.work.resolve(),args.folder_name)
