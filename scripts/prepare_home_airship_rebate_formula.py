"""Recover the selected original formula dialog through shared rebate resource staging."""
import argparse
import json
from pathlib import Path

from home_native_prefab import register_script
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_home_airship_rebate_confirmation import RebateConfirmationResources, stage, transfer, install

FOLDER = 'native-rebate-formula'
NAME = 'TopUpRebateFormulaDialog'
RECEIPT = ROOT/'assets/reference/home-airship-rebate-formula-source-manifest.json'


class RebateFormulaResources(RebateConfirmationResources):
    output_folder = FOLDER

    def register_scripts(self):
        super().register_scripts()
        register_script(self, NAME, ROOT/'unity/Assets/Game/Runtime/Official/PayRebateUI'/f'{NAME}.cs')


def prepare(work):
    stage(work, name=NAME, folder_name=FOLDER, resources=RebateFormulaResources,
          text_asset='pay-rebate-formula-texts.json', native_adaptations=[dict(
              operation='Bind the existing selected native formula calculator and saved cash value through the local host.',
              retained='Complete original subtree, InitWrapper activation flow, text key/arguments and original formula formatting and arithmetic; shared native window, mask, fonts and input host.')])


def record(work):
    proof = json.loads((work/FOLDER/'source-manifest.json').read_bytes())
    installed = json.loads((work/FOLDER/'installed-outputs.json').read_bytes())
    for path, digest in installed.items():
        if identity(ROOT/path)['sha256'] != digest:
            raise ValueError('The installed native formula changed: '+path)
    sources = [Path(__file__).resolve(), ROOT/'scripts/prepare_home_airship_rebate_confirmation.py',
        ROOT/'scripts/prepare_rebate_formula_native_validation.py', ROOT/'scripts/fixtures/rebate_formula_native_validation.cs',
        ROOT/'scripts/test_rebate_formula_native.ps1',
        ROOT/'scripts/test_rebate_confirmation_native.ps1', ROOT/'scripts/prepare_rebate_confirmation_native_validation.py',
        ROOT/'unity/Assets/Game/Runtime/Offline/Commerce/OfflineCashRebateRules.cs',
        ROOT/'unity/Assets/Game/Runtime/Official/PayRebateUI'/f'{NAME}.cs',
        ROOT/'unity/Assets/Game/Runtime/Official/PayRebateUI'/f'{NAME}.cs.meta',
        ROOT/'unity/Assets/Game/Runtime/Official/PayRebateUI/Zjcs.Official.PayRebateUI.asmdef']
    result = dict(manifest=proof['manifest'], apk_sha256=proof['apk_sha256'], original_code=proof['confirmation_source'],
        original_prefab=proof['prefabs'][0]['selection'], adaptations=proof['native_adaptations'],
        language=proof['language'], original_audio=proof['audio'], images=proof['images'], font=proof['language_font'],
        installed_outputs=installed, module_sources={row['path']:row['sha256'] for row in map(identity,sources)},
        original_hierarchy=identity(ROOT/'assets/reference/home-airship-rebate-native-source-manifest.json'),
        calculator=identity(ROOT/'assets/reference/pay-rebate-calculator-source-manifest.json'),
        scope='Original formula dialog and actual selected native calculator; independent complete Unity source project verifies rendering, original close input, activation/reinitialization, boundary formulas, real saved cash and read-only profile lifetime. Parent rebate pages, airship entry and Player remain pending.')
    for field in ('output', 'subtree'): result['original_prefab'].pop(field, None)
    RECEIPT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')


def verify():
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:
        raise ValueError('Use the selected original rebate formula')
    for field in ('module_sources','installed_outputs'):
        for path,digest in proof[field].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Formula input changed: '+path)
    for field in ('original_hierarchy','calculator'):
        row=proof[field]
        if identity(ROOT/row['path'])!=row:raise ValueError('Formula provenance changed: '+row['path'])
    calculator=json.loads((ROOT/proof['calculator']['path']).read_bytes())
    for path,digest in calculator['outputs'].items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Native calculator changed: '+path)
    print('NATIVE_REBATE_FORMULA_SOURCE_VERIFIED',flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path)
    parser.add_argument('--project',type=Path)
    parser.add_argument('--install',action='store_true')
    parser.add_argument('--record',action='store_true')
    parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    if args.verify:verify();raise SystemExit(0)
    if args.work is None:parser.error('--work is required')
    work=args.work.resolve()
    if args.record:record(work)
    elif args.install:install(work,folder_name=FOLDER,result_name='rebate-formula-result.json')
    elif args.project:transfer(work,args.project,folder_name=FOLDER)
    else:prepare(work)
