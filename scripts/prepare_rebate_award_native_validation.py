"""Exercise the shared native award panel with committed local rebate receipts."""
import argparse
import hashlib
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_rebate_confirmation_native_validation import stage

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--project',type=Path,required=True);args=parser.parse_args()
    runtime=ROOT/'unity/Assets/Game/Runtime'
    sources=[]
    for name in ('AwardPanel','AwardContent','AwardPanelItemBase','AwardPanelItem','HomeAwardPanelServices','HomeCartAwardPanelServices'):
        sources.extend('Official/HomeCartWindowsUI/'+name+suffix for suffix in ('.cs','.cs.meta'))
    for name in ('OfflineHomeAwardPanel','OfflineHomeAwardPanelServices','OfflineHomeNativeLanguage'):
        sources.extend('Presentation/Home/'+name+suffix for suffix in ('.cs','.cs.meta'))
    sources+=['Presentation/Home/OfflineHomeBedAwards.cs','Presentation/Home/OfflineHomeCartServices.cs',
              'Presentation/Home/HomeFeatureRuntime.NativeStorage.cs']
    stage(args.work,args.project,fixture_name='rebate_award_native_validation.cs',
        language_folder='native-award-panel-current',inputs_name='rebate-award-fixture-inputs.json',
        additional_runtime=sources,additional_references=['Zjcs.Official.HomeCartWindowsUI','Zjcs.Official.HomeAwardUI',
            'Zjcs.Official.BattleResultUI','Zjcs.Official.ItemDetailUI'])
    source=OfficialSource();original=source.prepared_path/'official-code/common-source/Common/FormulaHandler.cs'
    verified=source.verify_code_files([original]);text=original.read_text('utf-8-sig')
    methods=[original_method(text,signature) for signature in (
        'public void MergeAward(List<AwardData> awardList, AwardData award,',
        'public void MergeAward(List<AwardData> awardList)',
        'public void SortAward(',
        'public int GetAwardItemTypeScoreForSortAward(')]
    reference='''using System.Collections.Generic;
using Zjcs.Official.HomeAwardUI;
namespace CurrentAwardSourceReference {
public static class Parsers { public static OriginalParserBag Instance=new OriginalParserBag(); }
public sealed class OriginalParserBag { public OriginalItemParser ItemInfoParser=new OriginalItemParser(); }
public sealed class OriginalItemParser { public IHomeAwardCatalog Catalog; public ItemInfo Get(int id)=>Catalog.GetItemInfo(id); }
public sealed class OriginalFormula {
'''+ '\n'.join(methods)+'\n} }\n'
    path=args.project/'Assets/HomeCurrencyWindowsNativeValidation/CurrentAwardSourceReference.cs'
    path.write_text(reference,'utf8',newline='\n')
    receipt=args.work/'rebate-award-fixture-inputs.json';proof=json.loads(receipt.read_bytes())
    proof['inputs'].update(verified);proof['original_merge_reference_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    receipt.write_text(json.dumps(proof,indent=2)+'\n','utf8',newline='\n')
