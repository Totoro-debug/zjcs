"""Exercise the actual direct rebate item details with the shared native owner."""
import argparse
from pathlib import Path
from prepare_rebate_confirmation_native_validation import stage

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True);parser.add_argument('--project',type=Path,required=True)
    args=parser.parse_args()
    stage(args.work,args.project,fixture_name='rebate_items_native_validation.cs',
        language_folder='native-rebate-item-details',inputs_name='rebate-items-fixture-inputs.json',
        additional_runtime=['Presentation/Home/OfflineNativeItemDetails.cs','Presentation/Home/OfflineNativeItemDetailWindows.cs'],
        additional_references=['Zjcs.Official.ItemDetailUI','Zjcs.Offline.HomeUI'])
