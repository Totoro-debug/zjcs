"""Stage the original confirmation fixture in an owned complete source snapshot."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from official_apk import ROOT
from prepare_home_currency_windows_validation import stage_fixture
from validation_workspace import validation_directory


def stage(work, project):
    work, project = work.resolve(), project.resolve()
    if not work.is_relative_to(validation_directory().resolve()) or project != work/'source/unity':
        raise ValueError('Use the owned complete independent source project')
    if not (work/'committed-source-snapshot.json').is_file():
        raise ValueError('The complete source snapshot receipt is required')
    shutil.copyfile(ROOT/'assets/reference/home-currency-windows-native-source-manifest.json',
                    work/'home-currency-windows-native-source-manifest.json')
    stage_fixture(work, project)
    folder = project/'Assets/HomeCurrencyWindowsNativeValidation'
    source = ROOT/'scripts/fixtures/rebate_confirmation_native_validation.cs'
    shutil.copyfile(source, folder/source.name)
    language = work/'native-rebate-confirmation/language.json'
    shutil.copyfile(language, folder/'rebate-language.json')
    definition = folder/'HomeCurrencyWindowsNativeValidation.asmdef'
    asm = json.loads(definition.read_bytes())
    asm['references'] += ['Zjcs.Official.PayRebateUI', 'Zjcs.Presentation.Commerce', 'Zjcs.Offline.Commerce']
    definition.write_text(json.dumps(asm, indent=2)+'\n', 'utf8', newline='\n')
    inputs = {}
    controller = ROOT/'unity/Assets/Game/Runtime/Official/PayRebateUI/PayRebateConfirmTakeDialog.cs'
    shutil.copyfile(controller, project/controller.relative_to(ROOT/'unity'))
    inputs[controller.relative_to(ROOT).as_posix()] = hashlib.sha256(controller.read_bytes()).hexdigest()
    for name in ('CommerceFeatureRuntime.cs', 'CommercePayRebateConfirmationServices.cs',
                 'CommercePayRebateConfirmationServices.cs.meta', 'Zjcs.Presentation.Commerce.asmdef'):
        original = ROOT/'unity/Assets/Game/Runtime/Presentation/Commerce'/name
        target = project/original.relative_to(ROOT/'unity')
        shutil.copyfile(original, target)
        inputs[original.relative_to(ROOT).as_posix()] = hashlib.sha256(original.read_bytes()).hexdigest()
    for original in (source, Path(__file__), ROOT/'scripts/fixtures/home_currency_windows_native_validation.cs'):
        inputs[original.relative_to(ROOT).as_posix()] = hashlib.sha256(original.read_bytes()).hexdigest()
    (work/'rebate-native-fixture-inputs.json').write_text(json.dumps(dict(inputs=inputs,
        scope='Actual original confirmation in the complete independent source project; real local profile and commerce transactions.'),
        indent=2)+'\n', 'utf8', newline='\n')
    print('REBATE_NATIVE_FIXTURE_STAGED', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    stage(args.work, args.project)
