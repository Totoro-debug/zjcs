"""Stage the current ordinary-room fields consumed by the shared route UI binder."""
import argparse
import hashlib
import json
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_route_resources import open_current_recovery
from prepare_dungeon_ui_bindings import prefab_bindings
from UnityPy.classes.PPtr import PPtr


def stage(work,name='DailyDungeonRoomItem'):
    folders={'DailyDungeonRoomItem':'current-dungeon-fragments','DailyDungeonConfirmEnterPanel':'current-dungeon-leave','DailyDungeonBuyCountDialog':'current-dungeon-purchase',
             'DailyDungeonEndPaneAwardlItem':'current-dungeon-reward-slot','AwardPanelItem':'current-dungeon-award-row','ItemIcon':'current-dungeon-item-icon','ItemAwardIcon':'current-dungeon-item-award','DailyDungeonEndPanelItem':'current-dungeon-player-row','GameEndPanelDailyDungeon':'current-dungeon-result-window','ProbabilityGo':'current-dungeon-probability','NpcAdventureNodeRewardItem':'current-dungeon-node-reward'}
    if name not in folders:raise ValueError('Select a reviewed current dungeon view')
    work=work_directory(work);folder=work/folders[name]
    folder.mkdir(exist_ok=True);recovery,_=open_current_recovery(work)
    try:
        images_path=ROOT/'assets/reference/dungeon-ui/current-images-source-manifest.json'
        images=json.loads(images_path.read_bytes());sprites={r['identity'].lower():r for r in images['sprites']}
        aliases={r['original'].lower():r for r in images['bindings']};used={}
        if images['manifest']!=recovery.apk.version:raise ValueError('Use current native image bindings')
        class Fields:
            def read(self,obj):return recovery.fields(obj)
        def image(_,owner,file_id,path_id):
            obj=PPtr(m_FileID=file_id,m_PathID=path_id,assetsfile=owner).deref();key=obj.assets_file.name.lower()+':'+str(obj.path_id)
            row=sprites[key];alias=aliases[key];expected=row['expected'];rect=expected['rect']
            if hashlib.sha256(obj.get_raw_data()).hexdigest()!=row['object_sha256'] or identity(ROOT/row['path'])['sha256']!=row['sha256']:
                raise ValueError('Current room sprite differs')
            used[key]=dict(original=key,payload=identity(ROOT/row['path']))
            return dict(file=alias['key'],sha256=alias['sha256'],guid=alias['guid'],name=expected['name'],
                pixelsPerUnit=expected['ppu'],pivot=[expected['pivot']['x']/rect['width'],expected['pivot']['y']/rect['height']],
                border=[expected['border'][axis] for axis in 'xyzw'],source=dict(alias['source'],kind='Sprite',object_sha256=row['object_sha256']))
        bundle='defaultpackage_assets_prefabs_ui_fight_gameendpaneldailydungeon.bundle' if name=='GameEndPanelDailyDungeon' else 'prefabs_ui_npcadventure' if name=='NpcAdventureNodeRewardItem' else 'prefabs_ui_item' if name in ('ItemIcon','ItemAwardIcon','ProbabilityGo') else 'prefabs_ui_award' if name=='AwardPanelItem' else 'prefabs_ui_dailydungeon'
        data,original=prefab_bindings(recovery.apk,Fields(),None,name,bundle,'/'+name+'.prefab',sprite_resolver=image)
        data['manifest']=recovery.apk.version
        if name=='GameEndPanelDailyDungeon':
            from prepare_dungeon_ui_bindings import relative_transform_path
            root=recovery.apk.asset(bundle,'/'+name+'.prefab');nodes=list(relative_transform_path(root.read()))
            paths={go.object_reader.path_id:'/'.join(map(str,path)) for go,path,_,_ in nodes}
            def local_path(pointer):
                if not pointer['m_PathID']:return None
                if pointer['m_FileID']:raise ValueError('Preserve the local native award-scroll reference')
                target=root.assets_file.objects[pointer['m_PathID']].read(check_read=False)
                return paths[target.m_GameObject.path_id]
            for go,path,_,_ in nodes:
                for pair in go.m_Component:
                    obj=pair.component.deref()
                    if obj.type.name!='MonoBehaviour':continue
                    cls=obj.read(check_read=False).m_Script.read().m_ClassName
                    if cls not in ('AwardLoopScrollRect','AwardContent'):continue
                    fields=recovery.fields(obj);key='/'.join(map(str,path))
                    if cls=='AwardContent':data['awardContent']=dict(path=key,interval=fields['mPlayIntervalSeconds'],showDelay=fields['mShowItemIconTime'])
                    else:data['awardScroll']=dict(path=key,content=local_path(fields['m_Content']),viewport=local_path(fields['m_Viewport']),
                        reverseDirection=bool(fields['reverseDirection']),reverseIndex=bool(fields['reverseIndex']),
                        horizontal=bool(fields['m_Horizontal']),vertical=bool(fields['m_Vertical']),movementType=fields['m_MovementType'],
                        elasticity=fields['m_Elasticity'],inertia=bool(fields['m_Inertia']),decelerationRate=fields['m_DecelerationRate'],scrollSensitivity=fields['m_ScrollSensitivity'])
        filename='npc-adventure-bindings.json' if name=='NpcAdventureNodeRewardItem' else 'result-bindings.json' if name in ('DailyDungeonEndPaneAwardlItem','AwardPanelItem','ItemIcon','ItemAwardIcon','DailyDungeonEndPanelItem','GameEndPanelDailyDungeon','ProbabilityGo') else 'official-bindings.json'
        target=ROOT/'unity/Assets/StreamingAssets/Dungeons/UI'/filename;document=json.loads(target.read_bytes())
        index,=[i for i,r in enumerate(document['prefabs']) if r['name']==data['name']];document['prefabs'][index]=data
        staged=folder/'bindings.json';staged.write_bytes((json.dumps(document,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode())
        proof=dict(manifest=recovery.apk.version,source=original,generator=identity(Path(__file__).resolve()),mapper=identity(ROOT/'scripts/prepare_dungeon_ui_bindings.py'),
            images=list(used.values()),output=dict(path=target.relative_to(ROOT).as_posix(),previous=identity(target),staged=identity(staged)))
        (folder/'bindings-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Staged current',name,'binding:',len(data['transforms']),'transforms;',len(data['images']),'images.',flush=True)
    finally:recovery.apk.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--prefab',choices=('DailyDungeonRoomItem','DailyDungeonConfirmEnterPanel','DailyDungeonBuyCountDialog','DailyDungeonEndPaneAwardlItem','AwardPanelItem','ItemIcon','ItemAwardIcon','DailyDungeonEndPanelItem','GameEndPanelDailyDungeon','ProbabilityGo','NpcAdventureNodeRewardItem'),default='DailyDungeonRoomItem')
    args=parser.parse_args();stage(args.work.resolve(),args.prefab)
