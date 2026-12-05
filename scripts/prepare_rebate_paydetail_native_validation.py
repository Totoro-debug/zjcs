"""Select the original anchored payment detail in the complete source project."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_rebate_confirmation_native_validation import stage

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True);parser.add_argument('--project',type=Path,required=True)
    args=parser.parse_args();runtime=ROOT/'unity/Assets/Game/Runtime'
    sources=[path.relative_to(runtime).as_posix() for path in (runtime/'Official/PayRebatePayDetailUI').iterdir() if path.is_file()]
    sources+=['Official/PayRebatePayDetailUI.meta','Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs',
              'Official/HomeCartWindowsUI/HomeCartWindowServices.cs']
    stage(args.work,args.project,fixture_name='rebate_paydetail_native_validation.cs',
        language_folder='native-rebate-pay-detail',inputs_name='rebate-paydetail-fixture-inputs.json',
        additional_runtime=sources,additional_references=['Zjcs.Official.PayRebatePayDetailUI','Zjcs.Official.HomeCartWindowsUI'])
    source=OfficialSource();original=source.prepared_path/'official-code/client-source/UIUtils.cs'
    verified=source.verify_code_files([original]);text=original.read_text('utf-8-sig')
    methods=[original_method(text,'public static '+signature+'(') for signature in (
        'Vector2 GetRealCanvasSize','float GetCanvasScaleFactor','Vector2 ClampRectPosInScreenByCorner')]
    reference='using UnityEngine;\nusing UnityEngine.UI;\nnamespace RebatePayDetailSourceReference { public static class OriginalRectUtils {\n'
    reference+='\n'.join(re.sub(r'^\s*//IL_[^\n]+\n','',method,flags=re.M) for method in methods)+'\n} }\n'
    target=args.project/'Assets/HomeCurrencyWindowsNativeValidation/RebatePayDetailGeometryReference.cs'
    target.write_text(reference,'utf8',newline='\n')
    receipt=args.work/'rebate-paydetail-fixture-inputs.json';proof=json.loads(receipt.read_bytes())
    proof['inputs'].update(verified)
    proof['original_geometry_reference_sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
    receipt.write_text(json.dumps(proof,indent=2)+'\n','utf8',newline='\n')
