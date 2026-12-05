"""Exercise actual saved player appearances in the complete native rebate subtree."""
import argparse
from pathlib import Path
from official_apk import ROOT
from prepare_rebate_confirmation_native_validation import stage

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--project',type=Path,required=True)
    args=parser.parse_args()
    runtime=ROOT/'unity/Assets/Game/Runtime'
    sources=[path.relative_to(runtime).as_posix() for path in sorted((runtime/'Official/PayRebatePageUI').iterdir()) if path.is_file()]
    for name in ('OfflinePartnerActorUiRuntime.cs','OfflineNativePlayerSequenceBindings.cs','OfflineNativePlayerSequenceBindings.cs.meta',
                 'NativeUiAnimationPose.cs','NativeUiAnimationPose.cs.meta','PartnerNativeUiPose.cs',
                 'OfflineNativeUiPartBindings.cs','OfflineNativeUiPartBindings.cs.meta'):
        sources.append('Offline/PartnersUI/'+name)
    sources.extend('Offline/ProfessionUI/'+name for name in ('ProfessionNativeUiGraphic.Parts.cs','ProfessionNativeUiGraphic.Parts.cs.meta'))
    sources.append('Official/PayRebatePageUI.meta')
    sources.append('Official/BattleSpinePlayables/AttachmentFollower.cs')
    stage(args.work,args.project,fixture_name='rebate_rig_native_validation.cs',language_folder='native-rebate-take',
          inputs_name='rebate-rig-fixture-inputs.json',additional_runtime=sources,
          additional_references=['Zjcs.Official.PayRebatePageUI','Zjcs.Offline.PartnersUI','Zjcs.Offline.PartnersNpc',
              'Zjcs.Official.PartnerDetailUI','Zjcs.Official.TeamUI'])
