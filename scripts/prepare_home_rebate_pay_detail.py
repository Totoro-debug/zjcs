"""Restore the original anchored payment detail used by the permanent rebate introduction."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from prepare_home_pay_info_table import metadata
from home_native_prefab import register_script
from prepare_home_airship_rebate_confirmation import RebateConfirmationResources,stage,transfer,install

FOLDER='native-rebate-pay-detail'
NAME='TopUpRebatePayDetailDialog'
MODULE='unity/Assets/Game/Runtime/Official/PayRebatePayDetailUI'
RECEIPT=ROOT/'assets/reference/home-rebate-pay-detail-source-manifest.json'


class PayDetailResources(RebateConfirmationResources):
    output_folder=FOLDER
    def register_scripts(self):
        super().register_scripts()
        register_script(self,NAME,ROOT/MODULE/(NAME+'.cs'))


def prepare(work):
    folder=ROOT/MODULE
    for path in (folder/(NAME+'.cs'),folder/'Zjcs.Official.PayRebatePayDetailUI.asmdef'):
        if path.suffix=='.asmdef':
            path.write_text(json.dumps(dict(name=path.stem,references=['Unity.ugui','Zjcs.Official.WorldUI',
                'Zjcs.Official.HomeCartWindowsUI']),indent=2)+'\n','utf8',newline='\n')
        meta=Path(str(path)+'.meta')
        if not meta.exists():meta.write_bytes(metadata(path.relative_to(ROOT).as_posix()))
    parent=Path(str(folder)+'.meta')
    if not parent.exists():parent.write_bytes(metadata(MODULE,True))
    stage(work,name=NAME,folder_name=FOLDER,resources=PayDetailResources,text_asset='pay-rebate-pay-detail-texts.json',
        native_adaptations=[dict(operation='Bind the actual scene UI camera, pointer subscription and owning close callback before activation. Reuse the already ported original UIUtils canvas-size, corner placement and point-inside helpers.',
            retained='Complete original subtree, canvas and content references, previous/current value formatting order, corner-selection order including the fourth branch upward Y offset after checking lower space, inside/outside branch and enable/disable subscription lifetime.')])


def record(work):
    proof=json.loads((work/FOLDER/'source-manifest.json').read_bytes())
    runtime=json.loads((work/'rebate-paydetail-result.json').read_bytes())
    if not runtime.get('passed'):raise ValueError('Complete the original anchored payment detail exercise first')
    fixture=json.loads((work/'rebate-paydetail-fixture-inputs.json').read_bytes());tested=fixture['inputs']
    for path,digest in tested.items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Payment-detail validation input changed: '+path)
    reference=work/'source/unity/Assets/HomeCurrencyWindowsNativeValidation/RebatePayDetailGeometryReference.cs'
    if hashlib.sha256(reference.read_bytes()).hexdigest()!=fixture['original_geometry_reference_sha256']:
        raise ValueError('The compiled unchanged original geometry reference changed')
    outputs=json.loads((work/FOLDER/'installed-outputs.json').read_bytes())
    for path,digest in outputs.items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Installed original payment detail changed: '+path)
    source=OfficialSource();original=source.verify_code_files([source.prepared_path/'official-code/client-source'/(name+'.cs')
        for name in (NAME,'UIUtils')])
    selection=dict(proof['prefabs'][0]['selection'])
    for key in ('output','subtree'):selection.pop(key,None)
    sources=[Path(__file__),ROOT/'scripts/prepare_rebate_paydetail_native_validation.py',
        ROOT/'scripts/fixtures/rebate_paydetail_native_validation.cs',ROOT/'scripts/prepare_rebate_confirmation_native_validation.py',
        ROOT/'scripts/test_rebate_confirmation_native.ps1',ROOT/'unity/Assets/Game/Runtime/Official/HomeCartWindowsUI/HomeCartWindowServices.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs',ROOT/(MODULE+'.meta'),
        *sorted((ROOT/MODULE).iterdir())]
    data=dict(manifest=proof['manifest'],apk_sha256=proof['apk_sha256'],original_code=original,original_prefab=selection,
        installed_outputs=outputs,module_sources={row['path']:row['sha256'] for row in map(identity,sources)},
        language=proof['language'],adaptations=proof['native_adaptations'],
        scope='Original payment detail, source-equivalent corner placement and pointer lifecycle installed and verified in the independent complete Unity project. The fourth corner branch retains its original upward Y offset. Actual introduction-button composition is verified by the introduction module; building entry and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')


def verify():
    data=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if data['manifest']!=source.version or data['apk_sha256']!=source.apk_sha256:raise ValueError('Use the selected original payment detail')
    for key in ('module_sources','installed_outputs','original_code'):
        for path,digest in data[key].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Original payment detail changed: '+path)
    print('NATIVE_REBATE_PAY_DETAIL_SOURCE_VERIFIED',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--project',type=Path);parser.add_argument('--install',action='store_true')
    parser.add_argument('--record',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify();raise SystemExit(0)
    if args.work is None:parser.error('--work is required')
    work=args.work.resolve()
    if args.install:install(work,folder_name=FOLDER,result_name='rebate-paydetail-result.json')
    elif args.record:record(work)
    elif args.project:transfer(work,args.project,folder_name=FOLDER)
    else:prepare(work)
