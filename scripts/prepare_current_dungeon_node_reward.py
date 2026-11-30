"""Stage the current native adventure node reward label with its original controller."""
import argparse
from pathlib import Path
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_dungeon_controls import ControlResources, stage


class NodeRewardResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        register_script(self, 'NpcAdventureNodeRewardItem',
            ROOT / 'unity/Assets/Game/Runtime/Official/DungeonSettlementUI/NpcAdventureNodeRewardItem.cs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    stage(args.work.resolve(), names=('NpcAdventureNodeRewardItem',), folder_name='current-dungeon-node-reward',
          resources=NodeRewardResources, dependency_root='unity/Assets/Official/Dungeons/AdventureNodeReward')
