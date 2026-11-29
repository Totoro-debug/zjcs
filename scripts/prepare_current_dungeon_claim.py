"""Stage the exact current settlement claim subtree and local controller bindings."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_controls import ControlResources,stage
from prepare_current_dungeon_claim_controller import verify
from home_native_prefab import register_script


class ClaimResources(ControlResources):
    def replace(self,value):
        if isinstance(value,dict)and value=={'class':'StateMultiLanguageConfig','ns':'','asm':'Framework'}:
            return {'class':'StateMultiLanguageConfig','ns':'Zjcs.Official.PartnersUI','asm':'Zjcs.Official.PartnerDetailUI'}
        return super().replace(value)

    def prepare_documents(self,docs,data):
        self.native_adaptations=[dict(kind='Original native subtree context',context=data['standalone_context']),
            dict(kind='Shared original language state configuration',
                 source=identity(ROOT/'unity/Assets/Game/Runtime/Official/PartnersUI/Detail/StateMultiLanguageConfig.cs'))]

    def new_prefab_metadata(self,name,data):
        if name!='DailyDungeonCostMoneyContent'or'standalone_context'not in data:raise ValueError('Declare the exact native claim subtree container')
        token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-claim-subtree:'+name).hex
        return ('fileFormatVersion: 2\nguid: '+token+'\nPrefabImporter:\n  externalObjects: {}\n').encode()

    def register_scripts(self):
        super().register_scripts()
        register_script(self,'DailyDungeonCostMoneyContent',ROOT/'unity/Assets/Game/Runtime/Official/DungeonSettlementUI/DailyDungeonCostMoneyContent.cs')


def extract(work):
    work=work_directory(work);path=work/'current-dungeon-result-window-native/GameEndPanelDailyDungeon.json'
    original=json.loads(path.read_bytes());data=copy.deepcopy(original);docs=data['documents']
    root,=[row for row in data['scripts']if row['type']=='DailyDungeonCostMoneyContent']
    root_go=docs[str(root['nativeFileID'])]['MonoBehaviour']['m_GameObject']['fileID']
    root_transform,=[item['component']['fileID']for item in docs[str(root_go)]['GameObject']['m_Component']
        if 'Transform'in docs[str(item['component']['fileID'])]or'RectTransform'in docs[str(item['component']['fileID'])]]
    selected=set()
    def visit(file_id):
        fields=next(iter(docs[str(file_id)].values()));go=fields['m_GameObject']['fileID']
        selected.add(go)
        selected.update(item['component']['fileID']for item in docs[str(go)]['GameObject']['m_Component'])
        for child in fields['m_Children']:visit(child['fileID'])
    visit(root_transform)
    data['root']=root_go;data['documents']={key:value for key,value in docs.items()if int(key)in selected}
    data['scripts']=[row for row in data['scripts']if row['nativeFileID']in selected]
    data['objectMap']={key:value for key,value in data['objectMap'].items()if int(value)in selected}
    parent=next(iter(data['documents'][str(root_transform)].values()))['m_Father']
    data['standalone_context']=dict(source=identity(path),original_parent=copy.deepcopy(parent),root_transform=root_transform,
        operation='Exact original native subtree; only its outside parent reference is detached for standalone validation.')
    parent['fileID']=0
    folder=work/'current-dungeon-claim-native';folder.mkdir(exist_ok=True)
    target=folder/'DailyDungeonCostMoneyContent.json';target.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
    proof=json.loads((path.parent/'source-manifest.json').read_bytes());selection=copy.deepcopy(next(row for row in proof['prefabs']if row['name']=='GameEndPanelDailyDungeon'))
    selection.update(name='DailyDungeonCostMoneyContent',output=target.name,output_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        source_subtree=data['standalone_context'])
    proof['prefabs']=[selection];proof['generator']=identity(Path(__file__).resolve());proof['controller']=verify()
    (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Selected exact current claim subtree:',len(selected),'native documents;',len(data['scripts']),'controllers.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path);args=parser.parse_args();extract(args.work.resolve())
    stage(args.work.resolve(),names=('DailyDungeonCostMoneyContent',),folder_name='current-dungeon-claim',resources=ClaimResources,recovered_folder='current-dungeon-claim-native')
