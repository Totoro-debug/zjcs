"""Exercise original appearance icons with actual saved male/female rebate receipts."""
import argparse
from pathlib import Path
from official_apk import ROOT
from prepare_rebate_confirmation_native_validation import stage


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--project', required=True, type=Path)
    args = parser.parse_args()
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    sources = ['Presentation/Home/OfflineHomeBedAwards.cs']
    for module in ('Official/ItemAppearanceUI', 'Offline/HomeAppearanceItems'):
        sources.append(module + '.meta')
        sources.extend(path.relative_to(runtime).as_posix() for path in (runtime / module).iterdir() if path.is_file())
    stage(args.work, args.project, fixture_name='rebate_appearance_native_validation.cs',
          language_folder='native-appearance-item-icon', inputs_name='rebate-appearance-fixture-inputs.json',
          additional_runtime=sources, additional_references=[
              'Zjcs.Official.HomeAwardUI', 'Zjcs.Official.HomeCartWindowsUI',
              'Zjcs.Official.ItemAppearanceUI', 'Zjcs.Offline.HomeAppearanceItems'])
