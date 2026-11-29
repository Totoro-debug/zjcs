"""Stage current difficulty tabs and their complete serialized achievement nodes."""
import argparse
from pathlib import Path
from prepare_current_dungeon_controls import ControlResources,stage


class DifficultyResources(ControlResources):
    def replace(self,value):
        if isinstance(value,dict) and set(value)=={'class','ns','asm'} and value['class'] in ('TipDotDailyDungeonAchievementConditionNode','TipDotDailyDungeonCanUnlockDifficultyConditionNode','TipDotDailyDungeonFreeCountCondtionNode'):
            if value['asm'] not in ('Assembly-CSharp','Zjcs.Official.ProfessionUI'):raise ValueError('Review the current dungeon achievement node assembly')
            return dict(value,ns='Zjcs.Official.ProfessionUI',asm='Zjcs.Official.ProfessionUI')
        return super().replace(value)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    args=parser.parse_args();stage(args.work.resolve(),names=('DailyDungeonEntryPanelDifficultyTabGroupItem_11','DailyDungeonDialogDifficultyTabGroupItem_15'),
        folder_name='current-dungeon-difficulty-tabs',resources=DifficultyResources)
