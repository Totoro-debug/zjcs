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
             'DailyDungeonEndPaneAwardlItem':'current-dungeon-reward-slot','AwardPanelItem':'current-dungeon-award-row','ItemIcon':'current-dungeon-item-icon','ItemAwardIcon':'current-dungeon-item-award','DailyDungeonEndPanelItem':'current-dungeon-player-row'}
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
        bundle='prefabs_ui_item' if name in ('ItemIcon','ItemAwardIcon') else 'prefabs_ui_award' if name=='AwardPanelItem' else 'prefabs_ui_dailydungeon'
        data,original=prefab_bindings(recovery.apk,Fields(),None,name,bundle,'/'+name+'.prefab',sprite_resolver=image)
        data['manifest']=recovery.apk.version
        filename='result-bindings.json' if name in ('DailyDungeonEndPaneAwardlItem','AwardPanelItem','ItemIcon','ItemAwardIcon','DailyDungeonEndPanelItem') else 'official-bindings.json'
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
    parser.add_argument('--prefab',choices=('DailyDungeonRoomItem','DailyDungeonConfirmEnterPanel','DailyDungeonBuyCountDialog','DailyDungeonEndPaneAwardlItem','AwardPanelItem','ItemIcon','ItemAwardIcon','DailyDungeonEndPanelItem'),default='DailyDungeonRoomItem')
    args=parser.parse_args();stage(args.work.resolve(),args.prefab)
