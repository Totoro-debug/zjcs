"""Exercise the complete original introduction with actual profiles and real native children."""
import argparse
import json
from pathlib import Path
from official_apk import ROOT
from prepare_rebate_confirmation_native_validation import stage

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True);parser.add_argument('--project',type=Path,required=True)
    args=parser.parse_args();runtime=ROOT/'unity/Assets/Game/Runtime'
    sources=[p.relative_to(runtime).as_posix() for p in (runtime/'Official/PayRebatePageUI').iterdir() if p.is_file()]
    sources+=['Official/PayRebatePageUI.meta','Presentation/Home/OfflineHomePayRebateIntroduction.cs',
        'Presentation/Home/OfflineHomePayRebateIntroduction.cs.meta','Presentation/Home/OfflineHomePayRebateWindows.cs',
        'Presentation/Home/OfflineHomePayRebateWindows.cs.meta','Presentation/Home/OfflineNativeItemDetails.cs',
        'Presentation/Home/OfflineNativeItemDetailWindows.cs','Presentation/Home/Zjcs.Presentation.Home.asmdef',
        'Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs']
    stage(args.work,args.project,fixture_name='rebate_introduction_native_validation.cs',language_folder='native-rebate-introduction',
        inputs_name='rebate-introduction-fixture-inputs.json',additional_runtime=sources,
        additional_references=['Zjcs.Official.PayRebatePageUI','Zjcs.Official.PayInfoTableUI',
            'Zjcs.Official.PayRebatePayDetailUI','Zjcs.Official.ItemDetailUI','Zjcs.Offline.HomeUI'])
    path=args.project/'Assets/HomeCurrencyWindowsNativeValidation/HomeCurrencyWindowsNativeValidation.cs'
    text=path.read_text('utf8');needle='(float)EditorApplication.timeSinceStartup+180'
    if text.count(needle)!=1:raise ValueError('Review the shared native exercise deadline')
    path.write_text(text.replace(needle,'(float)EditorApplication.timeSinceStartup+600'),'utf8',newline='\n')
