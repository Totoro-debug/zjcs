"""Stage the complete original rebate introduction with its confirmed permanent local schedule."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from home_native_prefab import register_script
from prepare_home_airship_rebate_take import RebateTakeResources
from prepare_home_airship_rebate_confirmation import stage,transfer,install

FOLDER='native-rebate-introduction'
RECEIPT=ROOT/'assets/reference/home-airship-rebate-introduction-source-manifest.json'


class IntroductionResources(RebateTakeResources):
    output_folder=FOLDER
    extra_text_keys=(*RebateTakeResources.extra_text_keys,'pay_top_up_rebate_condition_get_award_tip')
    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'TopUpRebatePanel':'Official/PayRebatePageUI/TopUpRebatePanel.cs',
            'ShowRemainTimeInfo':'Official/WorldUI/WorldShowRemainTimeInfo.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime'/path)


def prepare(work):
    stage(work,name='TopUpRebatePanel',folder_name=FOLDER,resources=IntroductionResources,
        text_asset='pay-rebate-introduction-texts.json',native_adaptations=[dict(
            operation='The confirmed local introduction is permanent: keep the original remaining-time node inactive, retain personal entry conditions, and replace the account statistics RPC with current successful local cash orders and zero historical account amount. Prefix the unchanged original activity text with the confirmed local incremental-claim, cash-statistics and permanent-entry rules so its original once-per-account/server-deadline paragraphs cannot be mistaken for local restrictions.',
            retained='Complete original hierarchy and serialized bindings, original preview clone, band order and arithmetic, cumulative voucher display, locked remaining-amount text, child buttons, asynchronous alpha-zero/alpha-one boundary and close lifetime.')])
    path=work/FOLDER/'source-manifest.json';proof=json.loads(path.read_bytes());source=OfficialSource()
    proof['introduction_source']=source.verify_code_files([source.prepared_path/'official-code/client-source'/(name+'.cs')
        for name in ('TopUpRebatePanel','PayRebateTakePanel','TopUpRebateItem','FirstPayPreviewAppearance')])
    path.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')


def record(work):
    proof=json.loads((work/FOLDER/'source-manifest.json').read_bytes())
    result=json.loads((work/'rebate-introduction-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the real original introduction interaction first')
    fixture=json.loads((work/'rebate-introduction-fixture-inputs.json').read_bytes())
    for path,digest in fixture['inputs'].items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Introduction validation input changed: '+path)
    outputs=json.loads((work/FOLDER/'installed-outputs.json').read_bytes())
    for path,digest in outputs.items():
        if identity(ROOT/path)['sha256']!=digest:raise ValueError('Installed introduction changed: '+path)
    for row in proof['runtime_scripts'].values():
        if identity(ROOT/row['path'])['sha256']!=row['sha256']:
            raise ValueError('Restage the current introduction component: '+row['path'])
    runtime=ROOT/'unity/Assets/Game/Runtime'
    sources=[Path(__file__),ROOT/'scripts/prepare_rebate_introduction_native_validation.py',
        ROOT/'scripts/fixtures/rebate_introduction_native_validation.cs',
        ROOT/'scripts/prepare_rebate_confirmation_native_validation.py',ROOT/'scripts/test_rebate_confirmation_native.ps1',
        runtime/'Official/PayRebatePageUI.meta',
        *sorted(path for path in (runtime/'Official/PayRebatePageUI').iterdir() if path.is_file())]
    for relative in ('Presentation/Commerce/CommercePayRebatePageServices.cs',
        'Presentation/Commerce/CommercePayRebatePageServices.cs.meta',
        'Presentation/Commerce/CommercePayRebateIntroductionServices.cs',
        'Presentation/Commerce/CommercePayRebateIntroductionServices.cs.meta',
        'Presentation/Commerce/CommercePayRebateTakeServices.cs',
        'Presentation/Commerce/Zjcs.Presentation.Commerce.asmdef',
        'Presentation/Home/OfflineHomePayRebateIntroduction.cs',
        'Presentation/Home/OfflineHomePayRebateIntroduction.cs.meta',
        'Presentation/Home/OfflineHomePayRebateWindows.cs',
        'Presentation/Home/OfflineHomePayRebateWindows.cs.meta',
        'Presentation/Home/Zjcs.Presentation.Home.asmdef',
        'Presentation/Home/OfflineNativeItemDetails.cs',
        'Presentation/Home/OfflineNativeItemDetailWindows.cs',
        'Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs'):
        sources.append(runtime/relative)
    selection=dict(proof['prefabs'][0]['selection'])
    for key in ('output','subtree'):selection.pop(key,None)
    data=dict(manifest=proof['manifest'],apk_sha256=proof['apk_sha256'],
        original_code=proof['introduction_source'],original_prefab=selection,
        module_sources={row['path']:row['sha256'] for row in map(identity,sources)},
        installed_outputs=outputs,runtime_scripts=proof['runtime_scripts'],language=proof['language'],
        language_texts_sha256=proof['language_texts_sha256'],audio=proof['audio'],
        adaptations=proof['native_adaptations'],
        scope='Complete original introduction and real native rule/formula/appearance/payment-detail child interactions installed and verified with actual male/female isolated profiles, successful local cash orders, original preview, asynchronous display, immutable session ownership and unchanged read-only saves. Airship entry/unlock, take-page awards and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')


def verify():
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:
        raise ValueError('Use the fixed original rebate introduction')
    for field in ('module_sources','installed_outputs','original_code'):
        for path,digest in proof[field].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Rebate introduction input changed: '+path)
    print('NATIVE_REBATE_INTRODUCTION_SOURCE_VERIFIED',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--project',type=Path);parser.add_argument('--install',action='store_true')
    parser.add_argument('--record',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify();raise SystemExit(0)
    if args.work is None:parser.error('--work is required')
    work=args.work.resolve()
    if args.install:install(work,folder_name=FOLDER,result_name='rebate-introduction-result.json')
    elif args.record:record(work)
    elif args.project:transfer(work,args.project,folder_name=FOLDER)
    else:prepare(work)
