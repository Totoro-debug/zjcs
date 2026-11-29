"""Recover the complete current settlement player row and its original fields."""
import argparse
from pathlib import Path
from recover_current_dungeon_result_window import recover


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',required=True,type=Path)
    recover(parser.parse_args().work.resolve(),roots=(('DailyDungeonEndPanelItem',
        'defaultpackage_assets_prefabs_ui_dailydungeon.bundle','Prefabs/UI/DailyDungeon/DailyDungeonEndPanelItem.prefab'),),
        folder_name='current-dungeon-player-row-native')
