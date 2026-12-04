"""Select the formula exercise in the shared isolated original-window fixture."""
import argparse
from pathlib import Path
from prepare_rebate_confirmation_native_validation import stage

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--project',type=Path,required=True)
    args=parser.parse_args()
    stage(args.work,args.project,fixture_name='rebate_formula_native_validation.cs',
          language_folder='native-rebate-formula',inputs_name='rebate-formula-fixture-inputs.json')
