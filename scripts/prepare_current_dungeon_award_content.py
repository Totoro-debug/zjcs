"""Generate the full current award-content controller with explicit item services."""
import argparse
import json
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity


def expected():
    source=OfficialSource();original=source.prepared_path/'official-code/client-source/AwardContent.cs'
    source.verify_code_files([original]);text=original.read_text('utf-8-sig')
    replacements={
        'using Common;':'using Zjcs.Official.HomeAwardUI;\nusing Zjcs.Official.BattleResultUI;\nusing Zjcs.Official.WorldUI;\nusing ItemAwardIcon = Zjcs.Official.HomeAwardUI.HomeAwardIcon;\nusing Object = UnityEngine.Object;',
        'public class AwardContent :':'public class DailyDungeonAwardContent :',
        '\tprivate ItemInfoParser mInfoParser;\n':'',
        '\t\tif (mInfoParser == null)\n\t\t{\n\t\t\tmInfoParser = Parsers.Instance.ItemInfoParser;\n\t\t}\n':'',
        'Formula.Instance.MergeAward(mAwardList)':'Host.MergeAwardData(mAwardList)',
        'AwardUtils.IsIgnoreShowAward(':'Host.IsIgnoreShowAward(',
        'MeManager.MainPlayer != null':'Host.HasLocalPlayer',
        'AwardPanelItemBase':'AwardPanelItem',
        'component.Init(mAwardList[idx], mInitItemIcon, mIsSelf)':'Host.InitAwardItem(component, mAwardList[idx], mInitItemIcon, mIsSelf)',
        'TryDequeue(ref awardItem)':'TryDequeue(out awardItem)',
    }
    for before,after in replacements.items():
        if before not in text:raise ValueError('Review the changed current AwardContent source: '+before)
        text=text.replace(before,after)
    start=text.index('public class DailyDungeonAwardContent')
    text=text[:start]+'namespace Zjcs.Official.DungeonSettlementUI\n{\n'+text[start:].rstrip()+'\n}\n'
    needle='public class DailyDungeonAwardContent : MonoBehaviour, LoopScrollDataSource\n{'
    text=text.replace(needle,needle+'\n\tpublic IDailyDungeonAwardContentHost Host { get; set; }')
    return text,original


def verify():
    text,original=expected();port=ROOT/'unity/Assets/Game/Runtime/Official/DungeonSettlementUI/DailyDungeonAwardContent.cs'
    if port.read_text('utf-8-sig')!=text:raise ValueError('The complete current AwardContent body differs')
    return dict(original=identity(original),port=identity(port),
        adapters='Full current controller; namespace/type aliases, explicit player/merge/filter/item-init services, unused parser cache removed, and Queue.TryDequeue out syntax. Original layout, delay, state, queue order, visibility and cleanup retained.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write',action='store_true');args=parser.parse_args()
    if args.write:
        text,_=expected();path=ROOT/'unity/Assets/Game/Runtime/Official/DungeonSettlementUI/DailyDungeonAwardContent.cs'
        if path.exists():raise ValueError('Review an existing port before regenerating')
        path.write_bytes(text.encode());path.with_suffix('.cs.meta').write_text('fileFormatVersion: 2\nguid: '+uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-dungeon-award-content').hex+'\n',encoding='utf-8')
    print(json.dumps(verify(),ensure_ascii=False,indent=2))
