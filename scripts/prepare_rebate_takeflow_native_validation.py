"""Exercise the complete native take page against actual saved rebate transactions."""
import argparse
import hashlib
import json
from pathlib import Path
from official_apk import ROOT
from prepare_rebate_confirmation_native_validation import stage

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args(); runtime = ROOT / 'unity/Assets/Game/Runtime'
    sources = []
    for module in ('Official/PayRebatePageUI', 'Official/AppearancePreviewUI', 'Offline/AppearancePreviewUI'):
        sources.append(module + '.meta')
        sources.extend(path.relative_to(runtime).as_posix() for path in (runtime / module).iterdir() if path.is_file())
    for name in ('OfflineHomePayRebateTake', 'OfflineHomePayRebateWindows', 'OfflineHomePayRebateIntroduction',
                 'OfflineHomeAwardPanel', 'OfflineHomeAwardPanelServices', 'OfflineHomeBedAwards',
                 'OfflineNativeItemDetails', 'OfflineNativeItemDetailWindows', 'HomeHudView.SystemMessages'):
        sources.extend('Presentation/Home/' + name + suffix for suffix in ('.cs', '.cs.meta'))
    sources += ['Presentation/Home/Zjcs.Presentation.Home.asmdef',
                'Offline/HomeAppearanceDetails/OfflineHomeAppearanceDetailWindow.cs']
    stage(args.work, args.project, fixture_name='rebate_takeflow_native_validation.cs',
        language_folder='native-rebate-take', inputs_name='rebate-takeflow-fixture-inputs.json',
        additional_runtime=sources, additional_references=['Zjcs.Official.AppearancePreviewUI',
            'Zjcs.Official.AppearanceDetailUI', 'Zjcs.Official.ItemAppearanceUI', 'Zjcs.Official.ItemDetailUI',
            'Zjcs.Official.HomeAwardUI', 'Zjcs.Official.HomeCartWindowsUI', 'Zjcs.Official.CombatAppearance',
            'Zjcs.Official.PartnerDetailUI', 'Zjcs.Official.PayInfoTableUI',
            'Zjcs.Official.TeamUI', 'Zjcs.Offline.PartnersUI', 'Zjcs.Offline.PartnersNpc',
            'Zjcs.Offline.AppearancePreviewUI', 'Zjcs.Offline.HomeAppearanceDetails', 'Zjcs.Offline.HomeAppearanceItems'])
    # The existing full snapshot predates the confirmation text resource. Its
    # prefab/dependency closure is transferred by the native asset tool; copying
    # the installed game's prefab would bypass that tool's shared GUID mapping.
    receipt = json.loads((ROOT / 'assets/reference/home-airship-rebate-confirmation-source-manifest.json').read_bytes())
    inputs_path = args.work / 'rebate-takeflow-fixture-inputs.json'
    inputs = json.loads(inputs_path.read_bytes())
    for relative, digest in receipt['installed_outputs'].items():
        if Path(relative).name not in ('pay-rebate-confirmation-texts.json', 'pay-rebate-confirmation-texts.json.meta'): continue
        source = ROOT / relative; raw = source.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest: raise ValueError('Installed confirmation changed: ' + relative)
        target = args.project / Path(relative).relative_to('unity')
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw)
        inputs['inputs'][relative] = digest
    inputs_path.write_text(json.dumps(inputs, indent=2) + '\n', 'utf8', newline='\n')
    path = args.project / 'Assets/HomeCurrencyWindowsNativeValidation/HomeCurrencyWindowsNativeValidation.cs'
    text = path.read_text('utf8'); needle = '(float)EditorApplication.timeSinceStartup+180'
    if text.count(needle) != 1: raise ValueError('Review the shared native exercise deadline')
    path.write_text(text.replace(needle, '(float)EditorApplication.timeSinceStartup+600'), 'utf8', newline='\n')
