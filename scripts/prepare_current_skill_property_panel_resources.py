"""Stage the exact current property-panel subtree using the shared native property rows."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_skill_detail_widget_resources import WidgetResources
from prepare_current_dungeon_controls import stage
from home_native_prefab import register_script


class PropertyResources(WidgetResources):
    def register_scripts(self):
        super().register_scripts()
        register_script(self,'SkillPanelPropPanel',self.work/'source/unity/Assets/Game/Runtime/Official/ItemDetailUI/SkillPanelPropPanel.cs')
        for name,target in {'PlayerPropItem':'ProfessionPlayerPropItem.cs','BlessPropBtn':'ProfessionBlessPropBtn.cs',
                'PropUpgradeEffectAgent':'PropUpgradeEffectAgent.cs'}.items():
            register_script(self,name,ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI'/target)

    def replace(self,value):
        if isinstance(value,dict)and value==dict(**{'class':'StateUIColorConfig','ns':'','asm':'Framework'}):
            return {'class':'WorldStateUIColorConfig','ns':'Zjcs.Official.WorldUI','asm':'Zjcs.Official.WorldUI'}
        return super().replace(value)


def extract(work):
    work=work_directory(work);folder=work/'current-skill-property-panel-native';folder.mkdir(exist_ok=True)
    source=work/'current-npc-skill-detail-native/SkillDetailDialog.json';original=json.loads(source.read_bytes())
    data=copy.deepcopy(original);docs=data['documents'];controller,=[row for row in data['scripts']if row['type']=='SkillPanelPropPanel']
    root=docs[str(controller['nativeFileID'])]['MonoBehaviour']['m_GameObject']['fileID']
    transform,=[r['component']['fileID']for r in docs[str(root)]['GameObject']['m_Component']if next(iter(docs[str(r['component']['fileID'])]))in ('RectTransform','Transform')]
    selected=set()
    def visit(key):
        fields=next(iter(docs[str(key)].values()));go=fields['m_GameObject']['fileID'];selected.add(go)
        selected.update(row['component']['fileID']for row in docs[str(go)]['GameObject']['m_Component'])
        for row in fields['m_Children']:visit(row['fileID'])
    visit(transform)
    data['root']=root;data['documents']={key:value for key,value in docs.items()if int(key)in selected}
    data['scripts']=[row for row in data['scripts']if row['nativeFileID']in selected]
    data['objectMap']={key:value for key,value in data['objectMap'].items()if int(value)in selected}
    parent=next(iter(data['documents'][str(transform)].values()))['m_Father']
    data['standalone_context']=dict(source=identity(source),original_parent=copy.deepcopy(parent),root_transform=transform,
        operation='Complete original property-panel subtree; only the outside parent is detached for native validation.')
    parent['fileID']=0
    target=folder/'SkillPanelPropPanel.json';target.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
    proof=json.loads((source.parent/'source-manifest.json').read_bytes());selection=proof['prefabs'][0]
    selection.update(name='SkillPanelPropPanel',output=target.name,output_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),
        source_subtree=data['standalone_context']);proof['prefabs']=[selection];proof['generator']=identity(Path(__file__).resolve())
    (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Selected exact current native skill property panel:',len(selected),'documents.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);work=p.parse_args().work.resolve();extract(work)
    stage(work,names=('SkillPanelPropPanel',),folder_name='current-skill-property-panel-resources',resources=PropertyResources,
        recovered_folder='current-skill-property-panel-native',resource_folder='SkillDetail/UI',
        dependency_root='unity/Assets/Official/Skills/DetailProperties')
