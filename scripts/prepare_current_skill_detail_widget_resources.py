"""Stage exact native subtrees/templates for the shared current skill-detail widgets."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import uuid
from official_apk import ROOT
from prepare_current_battle_hud import identity,work_directory
from prepare_current_dungeon_controls import ControlResources,stage
from home_native_prefab import register_script


class WidgetResources(ControlResources):
    def asset_guid(self,source_guid):
        return uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-skill-detail-widget-native:'+source_guid).hex

    def register_scripts(self):
        super().register_scripts()
        register_script(self,'LoopScrollGridLayoutGroup',ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/LoopScroll/LoopScrollGridLayoutGroup.cs')
        for name in ('SkillTagGo','SkillTagItem','SkillDetailDialogSkillTagGridLayout',
                     'SkillDetailDialogRangeUI','SkillDetailDialogRangeUIItem','ItemDetailDialogProfessionIcon'):
            register_script(self,name,self.work/'source/unity/Assets/Game/Runtime/Official/ItemDetailUI'/(name+'.cs'))

    def new_prefab_metadata(self,name,data):
        token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-skill-detail-widget-native:prefab:'+name).hex
        return ('fileFormatVersion: 2\nguid: '+token+'\nPrefabImporter:\n  externalObjects: {}\n').encode()

    def prepare_documents(self,docs,data):
        self.native_adaptations=getattr(self,'native_adaptations',[])
        if 'standalone_context'in data:
            self.native_adaptations.append(dict(operation='Original native subtree context',context=data['standalone_context']))
        # The source subtrees refer to the same original external template
        # components. Bind their actual converted component ids, not root ids.
        for key,pointer in data['external'].items():
            for name in ('SkillTagItem','SkillDetailDialogRangeUIItem'):
                path=self.work/'current-skill-detail-widget-native'/(name+'.json')
                template=json.loads(path.read_bytes())
                original={k.lower():v for k,v in template['objectMap'].items()}
                if key.lower()not in original:continue
                token=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-skill-detail-widget-native:prefab:'+name).hex
                self.redirects[pointer['guid']]=dict(fileID=original[key.lower()],guid=token,type=3)
                self.script_guids.add(token)


def extract(work):
    work=work_directory(work);folder=work/'current-skill-detail-widget-native';folder.mkdir(exist_ok=True)
    templates=work/'current-skill-detail-widget-templates-native'
    proof=json.loads((templates/'source-manifest.json').read_bytes());selections=[]
    for selected in proof['prefabs']:
        source=templates/selected['output'];target=folder/selected['output']
        if identity(source)['sha256']!=selected['output_sha256']:raise ValueError('Changed actual native widget template')
        target.write_bytes(source.read_bytes());selections.append(selected)
    source=work/'current-npc-skill-detail-native/SkillDetailDialog.json';original=json.loads(source.read_bytes())
    parent_proof=json.loads((source.parent/'source-manifest.json').read_bytes())
    for name in ('SkillDetailDialogSkillTagGridLayout','SkillDetailDialogRangeUI','ItemDetailDialogProfessionIcon'):
        data=copy.deepcopy(original);docs=data['documents']
        controller,=[row for row in data['scripts']if row['type']==name]
        root_go=docs[str(controller['nativeFileID'])]['MonoBehaviour']['m_GameObject']['fileID']
        transform,=[r['component']['fileID']for r in docs[str(root_go)]['GameObject']['m_Component']
            if next(iter(docs[str(r['component']['fileID'])]))in ('Transform','RectTransform')]
        selected=set()
        def visit(key):
            fields=next(iter(docs[str(key)].values()));go=fields['m_GameObject']['fileID'];selected.add(go)
            selected.update(r['component']['fileID']for r in docs[str(go)]['GameObject']['m_Component'])
            for child in fields['m_Children']:visit(child['fileID'])
        visit(transform)
        data['root']=root_go;data['documents']={key:value for key,value in docs.items()if int(key)in selected}
        data['scripts']=[row for row in data['scripts']if row['nativeFileID']in selected]
        data['objectMap']={key:value for key,value in data['objectMap'].items()if int(value)in selected}
        parent=next(iter(data['documents'][str(transform)].values()))['m_Father']
        data['standalone_context']=dict(source=identity(source),original_parent=copy.deepcopy(parent),root_transform=transform,
            operation='Exact current native subtree; detach only the outside parent for isolated widget validation.')
        parent['fileID']=0
        target=folder/(name+'.json');target.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode())
        selection=copy.deepcopy(parent_proof['prefabs'][0]);selection.update(name=name,output=target.name,
            output_sha256=hashlib.sha256(target.read_bytes()).hexdigest(),source_subtree=data['standalone_context']);selections.append(selection)
    proof['prefabs']=selections;proof['generator']=identity(Path(__file__).resolve())
    (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    print('Selected complete current native widget subtrees and templates:',len(selections))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);work=p.parse_args().work.resolve()
    extract(work)
    stage(work,names=('SkillTagItem','SkillDetailDialogRangeUIItem','SkillDetailDialogSkillTagGridLayout',
          'SkillDetailDialogRangeUI','ItemDetailDialogProfessionIcon'),folder_name='current-skill-detail-widget-resources',
          resources=WidgetResources,recovered_folder='current-skill-detail-widget-native',
          resource_folder='SkillDetail/UI',dependency_root='unity/Assets/Official/Skills/DetailWidgets')
