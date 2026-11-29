"""Stage the complete current shared item-icon hierarchy for dungeon consumers."""
import argparse
from pathlib import Path
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_dungeon_controls import ControlResources,stage


class ItemIconResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'ItemProgress':'Official/WorldUI/WorldItemProgress.cs',
            'ItemIconAttachment':'Official/ProfessionUI/ItemIconAttachment.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime'/path)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    stage(parser.parse_args().work.resolve(),names=('ItemIcon',),folder_name='current-dungeon-item-icon',resources=ItemIconResources,recovered_folder='current-dungeon-result-window-native')
