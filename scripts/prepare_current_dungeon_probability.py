"""Stage the current native reward-probability attachment at a generic address."""
import argparse
from pathlib import Path
from official_apk import ROOT
from home_native_prefab import register_script
from prepare_current_dungeon_controls import ControlResources, stage


class ProbabilityResources(ControlResources):
    def register_scripts(self):
        super().register_scripts()
        for name, relative in {
            'ItemIconAttachmentCell': 'Official/ProfessionUI/ItemIconAttachmentCell.cs',
            'MultiLanguageTransformControler': 'Official/HomeTaskUI/MultiLanguageTransformControler.cs',
        }.items():
            register_script(self, name, ROOT / 'unity/Assets/Game/Runtime' / relative)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    args = parser.parse_args()
    stage(args.work.resolve(), names=('ProbabilityGo',), folder_name='current-dungeon-probability',
          resources=ProbabilityResources, dependency_root='unity/Assets/Official/Dungeons/Probability')
