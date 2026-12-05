"""Exercise the original costume detail-to-preview chain in the full project."""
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
    sources = ['Presentation/Home/OfflineHomeBedAwards.cs',
               'Offline/HomeAppearanceDetails/OfflineHomeAppearanceDetailWindow.cs']
    for module in ('Official/AppearancePreviewUI', 'Offline/AppearancePreviewUI'):
        sources.append(module + '.meta')
        sources.extend(path.relative_to(runtime).as_posix() for path in (runtime / module).iterdir() if path.is_file())
    stage(args.work, args.project, fixture_name='rebate_appearancepreview_native_validation.cs',
          language_folder='native-appearance-preview', inputs_name='rebate-appearancepreview-fixture-inputs.json',
          additional_runtime=sources, additional_references=['Zjcs.Official.AppearancePreviewUI',
              'Zjcs.Official.AppearanceDetailUI', 'Zjcs.Official.ItemAppearanceUI', 'Zjcs.Official.ItemDetailUI',
              'Zjcs.Official.HomeAwardUI', 'Zjcs.Official.CombatAppearance', 'Zjcs.Official.PartnerDetailUI',
              'Zjcs.Official.TeamUI', 'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.PartnersNpc',
              'Zjcs.Offline.AppearancePreviewUI', 'Zjcs.Offline.HomeAppearanceDetails', 'Zjcs.Offline.HomeAppearanceItems'])
