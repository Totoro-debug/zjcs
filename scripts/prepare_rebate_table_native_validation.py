"""Select the complete native payment table exercise in the shared window host."""
import argparse
from pathlib import Path
from official_apk import ROOT
from prepare_rebate_confirmation_native_validation import stage

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True);parser.add_argument('--project',type=Path,required=True)
    args=parser.parse_args()
    base=ROOT/'unity/Assets/Game/Runtime'
    sources=[p.relative_to(base).as_posix() for p in (base/'Official/PayInfoTableUI').iterdir() if p.is_file()]
    sources+=['Official/PayInfoTableUI.meta','Offline/Commerce/OfflinePayInfoTableData.cs','Offline/Commerce/OfflinePayInfoTableData.cs.meta']
    sources+=['Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs']
    stage(args.work,args.project,fixture_name='rebate_table_native_validation.cs',language_folder='native-pay-info-table-assets',
        inputs_name='rebate-table-fixture-inputs.json',additional_runtime=sources,additional_references=['Zjcs.Official.PayInfoTableUI'])
