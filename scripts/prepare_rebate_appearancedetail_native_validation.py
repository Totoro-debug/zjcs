"""Exercise the complete original appearance-detail window in the full project."""
import argparse
from pathlib import Path
from official_apk import ROOT
from prepare_rebate_confirmation_native_validation import stage

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    sources = ['Presentation/Home/HomeHudView.SystemMessages.cs', 'Presentation/Home/HomeHudView.SystemMessages.cs.meta']
    for module in ('Official/AppearanceDetailUI', 'Offline/HomeAppearanceDetails'):
        sources.append(module + '.meta')
        sources.extend(path.relative_to(runtime).as_posix() for path in (runtime / module).iterdir() if path.is_file())
    stage(args.work, args.project, fixture_name='rebate_appearancedetail_native_validation.cs',
          language_folder='native-appearance-detail', inputs_name='rebate-appearancedetail-fixture-inputs.json',
          additional_runtime=sources, additional_references=['Zjcs.Official.AppearanceDetailUI',
              'Zjcs.Official.ItemAppearanceUI', 'Zjcs.Official.ItemDetailUI', 'Zjcs.Official.HomeAwardUI',
              'Zjcs.Offline.HomeAppearanceDetails', 'Zjcs.Offline.HomeAppearanceItems'])
