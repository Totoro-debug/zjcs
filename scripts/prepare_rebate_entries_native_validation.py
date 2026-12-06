"""Exercise the original activity list and rebate widgets in the full source project."""
import argparse
import hashlib
import json
import re
import shutil
from pathlib import Path
from official_apk import ROOT
from prepare_rebate_takeflow_native_validation import stage
from prepare_home_activity_entry_tip_graph import transfer as transfer_tip_graph, OUTPUT as TIP_OUTPUT, FOLDER as TIP_FOLDER

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    transfer_tip_graph(args.work, args.project)
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    sources = []
    for module in ('Official/HomeActivityEntryUI', 'Offline/HomeActivityEntryUI', 'Offline/HomeRebateEntries'):
        sources.append(module + '.meta')
        sources += [path.relative_to(runtime).as_posix() for path in (runtime / module).iterdir() if path.is_file()]
    sources += ['Official/HomeHudInfrastructureUI/ActivityEntryBtn.cs', 'Official/HomeHudInfrastructureUI/ActivityEntryBtn.cs.meta',
        'Official/ProfessionUI/IDynamicTipDotNodeManager.cs',
        'Offline/Commerce/OfflineCommerceTransaction.cs', 'Presentation/Commerce/CommerceCashRebateAvailability.cs',
        'Presentation/Commerce/CommerceCashRebateAvailability.cs.meta']
    for name in ('HomeFeatureRuntime', 'HomeFeatureRuntime.HomeTipDots', 'HomeFeatureRuntime.RebateActivities', 'HomeFeatureRuntime.Airship', 'HomeFeatureRuntime.NativeStorage',
                 'HomeHudView', 'HomeHudView.NativeFunctionMenu', 'HomeHudView.NativePlayer', 'HomeHudView.RebateActivities'):
        sources += ['Presentation/Home/' + name + suffix for suffix in ('.cs', '.cs.meta')]
    sources += ['Offline/HomeSceneInput/OfflineHomeSceneInput.cs', 'Presentation/Home/Zjcs.Presentation.Home.asmdef',
        'Official/PayRebatePageUI/PayRebatePageContent.cs',
        'Offline/HomeAirshipUI/OfflineHomeAirshipActivitySource.cs', 'Offline/HomeAirshipUI/Zjcs.Offline.HomeAirshipUI.asmdef']
    proof = json.loads((args.work / 'native-rebate-entries/source-manifest.json').read_bytes())
    used = set()
    for row in proof['outputs']:
        asset = ROOT / row['staged']['path']
        if asset.suffix != '.meta' and asset.read_bytes().startswith(b'%YAML'):
            used.update(re.findall(r'm_Script: \{[^\n}]*guid: ([0-9a-f]{32})', asset.read_text('utf8')))
    for binding in proof['runtime_scripts'].values():
        if binding['pointer']['guid'] not in used:
            continue
        original = ROOT / binding['path']
        if original.is_relative_to(runtime):
            relative = original.relative_to(runtime).as_posix()
            sources += [relative, relative + '.meta']
    sources = list(dict.fromkeys(sources))
    stage(args.work, args.project, fixture_name='rebate_entries_native_validation.cs',
        language_folder='native-rebate-entries', inputs_name='rebate-entries-fixture-inputs.json',
        additional_runtime=sources, additional_references=['Zjcs.Official.HomeActivityEntryUI', 'Zjcs.Offline.HomeActivityEntryUI',
            'Zjcs.Offline.HomeRebateEntries', 'Zjcs.Offline.HomeHudUI', 'Zjcs.Official.HomeHudUI',
            'Zjcs.Official.HomeFunctionMenuUI', 'Zjcs.Official.HomeMainUiControls', 'Zjcs.Official.HomeHudInfrastructureUI',
            'Zjcs.Offline.HomeNativeAssets', 'Zjcs.Official.Partners',
            'Zjcs.Official.BagTipDots', 'Zjcs.Official.PayRebatePageUI', 'Zjcs.Official.HomeCartWindowsUI',
            'Zjcs.Official.CombatAppearance', 'Zjcs.Official.PartnerDetailUI', 'Zjcs.Official.TeamUI',
            'Zjcs.Offline.PartnersNpc', 'Zjcs.Official.World.MainlineMiniMapHud',
            'Zjcs.Official.PartnerRosterUI', 'Zjcs.Official.HomeTipDots'])
    path = args.project / 'Assets/HomeCurrencyWindowsNativeValidation/HomeCurrencyWindowsNativeValidation.cs'
    text = path.read_text('utf8')
    path.write_text(text.replace('(float)EditorApplication.timeSinceStartup+180', '(float)EditorApplication.timeSinceStartup+600'), 'utf8', newline='\n')
    inputs_path = args.work / 'rebate-entries-fixture-inputs.json'
    inputs = json.loads(inputs_path.read_bytes())
    for original in (ROOT / 'unity/Assets/Game/Validation/HomeAirship').iterdir():
        if not original.is_file():
            continue
        relative = original.relative_to(ROOT / 'unity')
        tested = args.project / relative
        shutil.copyfile(original, tested)
        inputs['inputs']['unity/' + relative.as_posix()] = hashlib.sha256(tested.read_bytes()).hexdigest()
    for name in ('HomeValidationInput.cs', 'HomeValidationInput.cs.meta'):
        relative = Path('Assets/Game/Validation/HomeCommon') / name
        shutil.copyfile(ROOT / 'unity' / relative, args.project / relative)
        inputs['inputs']['unity/' + relative.as_posix()] = hashlib.sha256((args.project / relative).read_bytes()).hexdigest()
    for name, digest in json.loads((args.work / TIP_FOLDER / 'source-manifest.json').read_bytes())['outputs'].items():
        relative = TIP_OUTPUT.with_name(name)
        tested = args.project / relative.relative_to('unity')
        if hashlib.sha256(tested.read_bytes()).hexdigest() != digest:
            raise ValueError('The tested original activity graph changed')
        inputs['inputs'][relative.as_posix()] = digest
    inputs_path.write_text(json.dumps(inputs, indent=2) + '\n', 'utf8', newline='\n')
