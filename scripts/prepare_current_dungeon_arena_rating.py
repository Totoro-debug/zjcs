"""Stage the current native opponent combat-rating widget."""
import argparse
from pathlib import Path
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_dungeon_controls import ControlResources, stage


class RatingResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        register_script(self, 'ArenaOpponentCombatRatingInfo',
                        ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI/ArenaOpponentCombatRatingInfo.cs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    stage(parser.parse_args().work.resolve(), names=('ArenaCombatRatingInfo',),
          folder_name='current-dungeon-arena-rating', resources=RatingResources)
