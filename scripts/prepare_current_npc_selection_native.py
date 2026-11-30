"""Stage complete current NPC selector native graphs for isolated validation."""
import argparse
import json
import uuid
from pathlib import Path
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_partner_card_native import guid
from prepare_current_dungeon_controls import ControlResources, stage

class SelectionResources(ControlResources):
    def asset_guid(self, source_guid):
        return uuid.uuid5(uuid.NAMESPACE_URL, "zjcs:current-npc-selection-native:" + source_guid).hex

    def prepare_documents(self, docs, data):
        for record in docs.values():
            fields=record.get('MonoBehaviour',{})
            if 'DefaultPrefabSource' not in fields: continue
            pointer=fields['DefaultPrefabSource']['Prefab']
            native=json.loads((self.work/'current-dungeon-native/NpcAdventureSelectNpcItem.json').read_bytes())
            root,=[int(k)for k,v in native['documents'].items()if 'GameObject'in v and v['GameObject']['m_Name']=='NpcAdventureSelectNpcItem']
            token=guid(ROOT/'unity/Assets/Game/Resources/Dungeons/UI/884_156692/NpcAdventureSelectNpcItem.prefab.meta')
            self.redirects[pointer['guid']]=dict(fileID=root,guid=token,type=3)
            self.script_guids.add(token)

    def register_scripts(self):
        super().register_scripts()
        production=ROOT/'unity/Assets/Game/Runtime/Official/NpcAdventureUI'
        staged=self.work/'source/unity/Assets/Game/Runtime/Official/NpcAdventureUI'
        for name in ('NpcAdventureSelectNpcDialog','NpcAdventureSelectNpcItem','SkillPanelMismatchRedDotItem','SkillGrid','StoryTarget'):
            path=production/(name+'.cs')
            if not path.is_file(): path=staged/(name+'.cs')
            register_script(self,name,path)
        register_script(self,'StoryNodeRegister',ROOT/'unity/Assets/Game/Runtime/Official/StoryNodes/StoryNodeRegister.cs')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve(),names=('NpcAdventureSelectNpcDialog','NpcAdventureSelectNpcItem'),
          folder_name='current-npc-selection-native',resources=SelectionResources,
          dependency_root='unity/Assets/Official/NpcAdventure/Selection')
