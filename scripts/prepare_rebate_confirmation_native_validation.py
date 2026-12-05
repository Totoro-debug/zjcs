"""Stage the original confirmation fixture in an owned complete source snapshot."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path

from official_apk import ROOT
from prepare_home_currency_windows_validation import stage_fixture
from validation_workspace import validation_directory


def stage(work, project, *, fixture_name='rebate_confirmation_native_validation.cs',
          language_folder='native-rebate-confirmation', inputs_name='rebate-native-fixture-inputs.json',
          additional_runtime=(), additional_references=()):
    work, project = work.resolve(), project.resolve()
    if not work.is_relative_to(validation_directory().resolve()) or project != work/'source/unity':
        raise ValueError('Use the owned complete independent source project')
    if not (work/'committed-source-snapshot.json').is_file():
        raise ValueError('The complete source snapshot receipt is required')
    shutil.copyfile(ROOT/'assets/reference/home-currency-windows-native-source-manifest.json',
                    work/'home-currency-windows-native-source-manifest.json')
    stage_fixture(work, project)
    folder = project/'Assets/HomeCurrencyWindowsNativeValidation'
    for old_name in ('rebate_confirmation_native_validation.cs', 'rebate_formula_native_validation.cs', 'rebate_rig_native_validation.cs', 'rebate_table_native_validation.cs', 'rebate_items_native_validation.cs'):
        old = folder/old_name
        if old_name == fixture_name or not old.is_file(): continue
        known = {hashlib.sha256((ROOT/'scripts/fixtures'/old_name).read_bytes()).hexdigest()}
        for receipt_name in ('rebate-native-fixture-inputs.json', 'rebate-formula-fixture-inputs.json', 'rebate-rig-fixture-inputs.json', 'rebate-table-fixture-inputs.json', 'rebate-items-fixture-inputs.json'):
            receipt = work/receipt_name
            if receipt.is_file():
                prior = json.loads(receipt.read_bytes())['inputs'].get('scripts/fixtures/'+old_name)
                if prior: known.add(prior)
        if hashlib.sha256(old.read_bytes()).hexdigest() not in known:
            raise ValueError('Preserve an unexpected validation partial: '+str(old))
        old.unlink()
        Path(str(old)+'.meta').unlink(missing_ok=True)
    source = ROOT/'scripts/fixtures'/fixture_name
    shutil.copyfile(source, folder/source.name)
    language = work/language_folder/'language.json'
    shutil.copyfile(language, folder/'rebate-language.json')
    definition = folder/'HomeCurrencyWindowsNativeValidation.asmdef'
    asm = json.loads(definition.read_bytes())
    asm['references'] += ['Zjcs.Official.PayRebateUI', 'Zjcs.Official.PayRebatePageUI',
        'Zjcs.Official.ProfessionUI', 'Zjcs.Presentation.Commerce', 'Zjcs.Offline.Commerce',
        'Zjcs.Offline.ProfessionUI', 'Zjcs.Offline.PartnersUI']
    asm['references'] += list(additional_references)
    asm['references'] = list(dict.fromkeys(asm['references']))
    definition.write_text(json.dumps(asm, indent=2)+'\n', 'utf8', newline='\n')
    inputs = {}
    official = ROOT/'unity/Assets/Game/Runtime/Official/PayRebateUI'
    for controller in official.iterdir():
        if not controller.is_file(): continue
        shutil.copyfile(controller, project/controller.relative_to(ROOT/'unity'))
        inputs[controller.relative_to(ROOT).as_posix()] = hashlib.sha256(controller.read_bytes()).hexdigest()
    rules = ROOT/'unity/Assets/Game/Runtime/Offline/Commerce/OfflineCashRebateRules.cs'
    shutil.copyfile(rules, project/rules.relative_to(ROOT/'unity'))
    inputs[rules.relative_to(ROOT).as_posix()] = hashlib.sha256(rules.read_bytes()).hexdigest()
    commerce_asmdef = ROOT/'unity/Assets/Game/Runtime/Offline/Commerce/Zjcs.Offline.Commerce.asmdef'
    commerce_target = project/commerce_asmdef.relative_to(ROOT/'unity')
    shutil.copyfile(commerce_asmdef, commerce_target)
    inputs[commerce_asmdef.relative_to(ROOT).as_posix()] = hashlib.sha256(commerce_asmdef.read_bytes()).hexdigest()
    for name in ('CommerceFeatureRuntime.cs', 'CommercePayRebateConfirmationServices.cs', 'CommercePayRebateTakeServices.cs',
                 'CommercePayRebateConfirmationServices.cs.meta', 'CommercePayRebateTakeServices.cs.meta',
                 'Zjcs.Presentation.Commerce.asmdef'):
        original = ROOT/'unity/Assets/Game/Runtime/Presentation/Commerce'/name
        target = project/original.relative_to(ROOT/'unity')
        shutil.copyfile(original, target)
        inputs[original.relative_to(ROOT).as_posix()] = hashlib.sha256(original.read_bytes()).hexdigest()
    for original in (source, Path(__file__), ROOT/'scripts/fixtures/home_currency_windows_native_validation.cs'):
        inputs[original.relative_to(ROOT).as_posix()] = hashlib.sha256(original.read_bytes()).hexdigest()
    for relative in additional_runtime:
        original = ROOT/'unity/Assets/Game/Runtime'/relative
        target = project/original.relative_to(ROOT/'unity')
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, target)
        inputs[original.relative_to(ROOT).as_posix()] = hashlib.sha256(original.read_bytes()).hexdigest()
    (work/inputs_name).write_text(json.dumps(dict(inputs=inputs,
        scope='Actual original confirmation in the complete independent source project; real local profile and commerce transactions.'),
        indent=2)+'\n', 'utf8', newline='\n')
    print('REBATE_NATIVE_FIXTURE_STAGED', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    args = parser.parse_args()
    stage(args.work, args.project)
