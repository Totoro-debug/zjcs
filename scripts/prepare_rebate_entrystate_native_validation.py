"""Stage real profile, condition and commerce tests for the shared rebate entries."""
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
    args = parser.parse_args()
    runtime = ROOT / 'unity/Assets/Game/Runtime'
    sources = ['Offline/HomeRebateEntries.meta']
    sources += [path.relative_to(runtime).as_posix() for path in (runtime / 'Offline/HomeRebateEntries').iterdir() if path.is_file()]
    sources += ['Offline/Commerce/OfflineCommerceTransaction.cs',
                'Presentation/Commerce/CommerceCashRebateAvailability.cs',
                'Presentation/Commerce/CommerceCashRebateAvailability.cs.meta']
    stage(args.work, args.project, fixture_name='rebate_entrystate_native_validation.cs',
        language_folder='native-rebate-take', inputs_name='rebate-entrystate-fixture-inputs.json',
        additional_runtime=sources, additional_references=['Zjcs.Offline.HomeRebateEntries',
            'Zjcs.Offline.HomeHudUI', 'Zjcs.Official.HomeFunctionMenuUI',
            'Zjcs.Official.HomeHudUI', 'Zjcs.Official.HomeMainUiControls', 'Zjcs.Official.Partners'])
    receipt = args.work / 'rebate-entrystate-fixture-inputs.json'
    inputs = json.loads(receipt.read_bytes())
    for relative in ('unity/Assets/Game/Resources/HomeAirship/Rebate/rebate-entry-config.json',
                     'unity/Assets/Game/Resources/HomeAirship/Rebate/rebate-entry-config.json.meta',
                     'unity/Assets/Official/Home/home-rules-current.json',
                     'unity/Assets/Official/Home/home-rules-current.json.meta'):
        original = ROOT / relative
        raw = original.read_bytes()
        (args.project / Path(relative).relative_to('unity')).write_bytes(raw)
        inputs['inputs'][relative] = hashlib.sha256(raw).hexdigest()
    receipt.write_text(json.dumps(inputs, indent=2) + '\n', 'utf8', newline='\n')
