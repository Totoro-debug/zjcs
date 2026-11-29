"""Port the current award row, preserving the existing battle-entry adapter."""
import argparse
import hashlib
import json
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity


LEGACY='''
    public Component Component => this;
    private ItemAwardIcon legacyAwardIcon;
    public void Init(IBattleAwardIconHost host, OfficialBattleAwardEntry data)
    {
        if (legacyAwardIcon == null) legacyAwardIcon = host.InstantiateAward(mAnchor, data);
        else legacyAwardIcon.Init(host, data);
    }
'''


def expected():
    source=OfficialSource();original=source.prepared_path/'official-code/client-source/AwardPanelItem.cs'
    source.verify_code_files([original]);text=original.read_text('utf-8-sig')
    changes={
        'using Common;':'using Zjcs.Official.HomeAwardUI;\nusing Zjcs.Official.ProfessionUI;\nusing Object = UnityEngine.Object;',
        'using Framework.DependencyInjection;\n':'',
        'public class AwardPanelItem : AwardPanelItemBase, IGameObjectPoolItem':'public sealed class AwardPanelItem : MonoBehaviour, IOfficialBattleAwardListItem, IGameObjectPoolItem',
        'private ItemAwardIcon mAwardIcon':'private HomeAwardIcon mAwardIcon',
        '\t[Inject]\n\tprivate IItemAwardIconManager ItemIconManager { get; set; }':'\tpublic ICurrentBattleAwardIconHost ItemIconManager { get; set; }',
        'public override void':'public void',
        'Action<ItemAwardIcon, AwardData>':'Action<HomeAwardIcon, AwardData>',
        '\tprivate void OnDisable()\n\t{':'\tprivate void OnDisable()\n\t{\n        if (legacyAwardIcon != null) legacyAwardIcon.Clear();',
    }
    for before,after in changes.items():
        if before not in text:raise ValueError('Review the current award-row source: '+before)
        text=text.replace(before,after)
    prefix='''namespace Zjcs.Official.BattleResultUI
{
    public interface IBattleAwardIconHost
    {
        ItemAwardIcon InstantiateAward(Transform parent, OfficialBattleAwardEntry data);
        ItemIcon GetIcon(int itemId, Transform parent);
        void RecycleIcon(ItemIcon icon);
    }
    public interface ICurrentBattleAwardIconHost
    {
        HomeAwardIcon InstantiateAward(Transform parent, AwardData data,
            Action<HomeAwardIcon, AwardData> initializeIcon, bool autoTransition, bool isSelf);
    }
'''
    start=text.index('public sealed class AwardPanelItem');text=text[:start]+prefix+text[start:].rstrip()+'\n}\n'
    anchor='public sealed class AwardPanelItem : MonoBehaviour, IOfficialBattleAwardListItem, IGameObjectPoolItem\n{'
    if text.count(anchor)!=1:raise ValueError('Review the native award-row declaration')
    return text.replace(anchor,anchor+LEGACY),original


def verify():
    text,original=expected();port=ROOT/'unity/Assets/Game/Runtime/Official/BattleResultUI/AwardPanelItem.cs'
    if port.read_text('utf-8-sig')!=text:raise ValueError('Complete current award-row source differs')
    return dict(original=identity(original),port=identity(port),
        adapters='Complete current row body; explicit current item manager, shared HomeAwardIcon/AwardData types and existing pool/list interfaces. The prior battle-entry Init overload and its independently owned legacy icon remain for existing consumers; both icons clear on disable.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--write',action='store_true');args=parser.parse_args()
    if args.write:
        text,_=expected();path=ROOT/'unity/Assets/Game/Runtime/Official/BattleResultUI/AwardPanelItem.cs'
        if path.exists()and path.read_text('utf-8-sig')!=text and hashlib.sha256(path.read_bytes()).hexdigest()!='f39573f41b1133799ad0cbb8d094701af6b30e6e8317aa10dcbd567d907da1c7':
            raise ValueError('Review the changed award-row provider before replacing it')
        path.write_bytes(text.encode())
        assembly=path.parent/'Zjcs.Official.BattleResultUI.asmdef';data=json.loads(assembly.read_bytes())
        if 'Zjcs.Official.HomeAwardUI'not in data['references']:data['references'].append('Zjcs.Official.HomeAwardUI')
        assembly.write_bytes((json.dumps(data,indent=2)+'\n').encode())
    print(json.dumps(verify(),ensure_ascii=False,indent=2))
