"""Stage the complete selected native rebate take page and its existing shared ports."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity
from home_native_prefab import register_script
from prepare_home_airship_rebate_confirmation import RebateConfirmationResources, stage, transfer, install

FOLDER='native-rebate-take'
RECEIPT=ROOT/'assets/reference/home-airship-rebate-take-source-manifest.json'


class RebateTakeResources(RebateConfirmationResources):
    output_folder=FOLDER
    extra_text_keys=('UI_CNY_Count','pay_top_up_rebate_level_1','pay_top_up_rebate_level_2',
        'pay_top_up_rebate_rule_voucher','pay_top_up_rebate_level_3_extra_rank',
        'pay_top_up_rebate_level_3_extra_award','pay_rebate_appearance_not_unlock')

    def register_scripts(self):
        super().register_scripts()
        for name,path in {
            'PayRebateTakePanel':'Official/PayRebatePageUI/PayRebateTakePanel.cs',
            'TopUpRebateItem':'Official/PayRebatePageUI/TopUpRebateItem.cs',
            'FirstPayPreviewAppearance':'Official/PayRebatePageUI/FirstPayPreviewAppearance.cs',
            'MarqueeText':'Official/PayRebatePageUI/MarqueeText.cs',
            'TMP_TypeWriterEffect':'Official/StoryBubbles/TMP_TypeWriterEffect.cs',
            'AttachmentFollower':'Official/BattleSpinePlayables/AttachmentFollower.cs',
            'AppearanceSystem.SkeletonGraphicAnimSequence':'Official/PartnersUI/Detail/SkeletonGraphicAnimSequence.cs',
            'AppearanceSystem.Runtime.AppearanceUI':'Official/CombatAppearance/AppearanceUI.cs',
            'AppearanceSystem.Runtime.AppearanceCharacter':'Official/CombatAppearance/AppearanceCharacter.cs',
            'AppearanceSystem.PlayerAnimationAppearance':'Official/CombatAppearance/PlayerAnimationAppearance.cs',
            'Spine.Unity.SkeletonGraphic':'Offline/ProfessionUI/ProfessionNativeUiGraphic.cs',
        }.items():register_script(self,name,ROOT/'unity/Assets/Game/Runtime'/path)


def record(work):
    proof=json.loads((work/FOLDER/'source-manifest.json').read_bytes())
    result=json.loads((work/'rebate-rig-result.json').read_bytes())
    if not result.get('passed'):raise ValueError('Complete the actual original player rig exercise first')
    outputs={}
    for row in proof['outputs']:
        if identity(ROOT/row['staged']['path'])!=row['staged']:
            raise ValueError('Native rebate staging changed: '+row['path'])
        outputs[row['path']]=row['staged']['sha256']
    for row in proof['runtime_scripts'].values():
        if identity(ROOT/row['path'])['sha256']!=row['sha256']:
            raise ValueError('Restage the current native component: '+row['path'])
    runtime=ROOT/'unity/Assets/Game/Runtime'
    sources=[Path(__file__),ROOT/'scripts/prepare_home_airship_rebate_confirmation.py',
        ROOT/'scripts/prepare_home_airship_rebate_preview_parts.py',
        ROOT/'scripts/prepare_rebate_confirmation_native_validation.py',ROOT/'scripts/prepare_rebate_rig_native_validation.py',
        ROOT/'scripts/test_rebate_confirmation_native.ps1',ROOT/'scripts/fixtures/rebate_rig_native_validation.cs',
        runtime/'Official/PayRebatePageUI.meta',
        *sorted(path for path in (runtime/'Official/PayRebatePageUI').iterdir() if path.is_file())]
    for name in ('OfflinePartnerActorUiRuntime.cs','OfflineNativePlayerSequenceBindings.cs','OfflineNativePlayerSequenceBindings.cs.meta',
                 'NativeUiAnimationPose.cs','NativeUiAnimationPose.cs.meta','PartnerNativeUiPose.cs',
                 'OfflineNativeUiPartBindings.cs','OfflineNativeUiPartBindings.cs.meta'):
        sources.append(runtime/'Offline/PartnersUI'/name)
    for name in ('ProfessionNativeUiGraphic.Parts.cs','ProfessionNativeUiGraphic.Parts.cs.meta'):
        sources.append(runtime/'Offline/ProfessionUI'/name)
    for relative in ('Presentation/Commerce/CommercePayRebateTakeServices.cs',
                     'Presentation/Commerce/CommercePayRebateTakeServices.cs.meta',
                     'Presentation/Commerce/CommercePayRebatePageServices.cs',
                     'Presentation/Commerce/CommercePayRebatePageServices.cs.meta',
                     'Presentation/Commerce/CommerceFeatureRuntime.cs',
                     'Presentation/Commerce/Zjcs.Presentation.Commerce.asmdef',
                     'Offline/Commerce/OfflineCashRebateRules.cs','Offline/Commerce/Zjcs.Offline.Commerce.asmdef'):
        sources.append(runtime/relative)
    official=dict(proof['confirmation_source'])
    source=OfficialSource()
    official.update(source.verify_code_files([source.prepared_path/'official-code/client-source'/(name+'.cs') for name in
        ('TopUpRebateItem','FirstPayPreviewAppearance','MarqueeText','AppearanceSkeletonPart','SkeletonGraphicFollower',
         'BaseSkeletonFollower','AppearanceSystem/AppearanceUILite','UIParticleFlipFix','AppearanceSystem.Runtime/AppearanceAnimUtils')]))
    from prepare_home_airship_rebate_preview_parts import FOLDER as parts_folder
    parts=json.loads((work/parts_folder/'source-manifest.json').read_bytes())
    part_outputs={}
    for row in parts['outputs']:
        if identity(ROOT/row['staged']['path'])!=row['staged']:raise ValueError('Native UI part staging changed')
        part_outputs[row['path']]=row['staged']['sha256']
    part_selections=[]
    for row in parts['prefabs']:
        selected=dict(row['selection'])
        for key in ('output','subtree'):selected.pop(key,None)
        part_selections.append(selected)
    selection=dict(proof['prefabs'][0]['selection'])
    for field in ('output','subtree'):selection.pop(field,None)
    data=dict(manifest=proof['manifest'],apk_sha256=proof['apk_sha256'],original_code=official,
        original_hierarchy=identity(ROOT/'assets/reference/home-airship-rebate-native-source-manifest.json'),
        original_prefab=selection,module_sources={row['path']:row['sha256'] for row in map(identity,sources)},
        native_outputs=outputs,runtime_scripts=proof['runtime_scripts'],images=proof['images'],language_font=proof['language_font'],
        language=proof['language'],language_texts_sha256=proof['language_texts_sha256'],audio=proof['audio'],
        preview_parts=dict(original_prefabs=part_selections,shared_model=parts['shared_model'],native_outputs=part_outputs),
        adaptations=proof['native_adaptations'],
        scope='Complete native take hierarchy and application controllers staged; actual saved male/female reward previews, native sequence, original close input, read-only persistence and cleanup verified in the independent complete Unity project. Take resources are not installed in the game. Take page service host, rule/item/award windows, claims, airship entry and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')


def verify():
    proof=json.loads(RECEIPT.read_bytes());source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:
        raise ValueError('Use the fixed native rebate source')
    for field in ('module_sources','original_code'):
        for path,digest in proof[field].items():
            if identity(ROOT/path)['sha256']!=digest:raise ValueError('Rebate take input changed: '+path)
    row=proof['original_hierarchy']
    if identity(ROOT/row['path'])!=row:raise ValueError('Original rebate hierarchy changed')
    row=proof['preview_parts']['shared_model']
    if identity(ROOT/row['path'])!=row:raise ValueError('Shared formal weapon provenance changed')
    print('NATIVE_REBATE_TAKE_COMPONENT_SOURCE_VERIFIED',flush=True)


if __name__=='__main__':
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
    elif args.project:transfer(work,args.project,folder_name=FOLDER)
    elif args.install:install(work,folder_name=FOLDER,result_name='rebate-take-result.json')
    else:stage(work,name='PayRebateTakePanel',folder_name=FOLDER,resources=RebateTakeResources,
        text_asset='pay-rebate-take-texts.json',native_adaptations=[dict(
            operation='Replace server payment/award boundaries with the selected real local profile and durable cumulative difference claim. Keep the original full page, rows and appearance preview; bind current formal appearance components and decoded original audio.',
            retained='Original serialized hierarchy, native band text arguments/order, highest-band appearance unlock, private preview appearance copy, button actions and award-close-before-page-close lifetime. Server account-wide other-role ownership has no occurrence in the confirmed per-save offline ledger; availability follows the actual local page/profile owner.')])
