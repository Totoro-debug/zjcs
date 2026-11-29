"""Stage the current native settlement award slot for the local result host."""
import argparse
from pathlib import Path
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_dungeon_controls import ControlResources, stage


class RewardSlotResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        register_script(self, 'DailyDungeonEquipAward',
                        ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/DailyDungeonResultAwardSlotAdapter.cs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve(), names=('DailyDungeonEndPaneAwardlItem',),
          folder_name='current-dungeon-reward-slot', resources=RewardSlotResources)
