"""Compile selected original player methods and full default score bodies in an isolated test namespace."""
import re
from official_source import OfficialSource
from prepare_pet_score_chest_preview import original_method


def oracle():
    source=OfficialSource();code=source.prepared_path/'official-code/common-source'
    files={name:(code/path) for name,path in {
        'player':'Common/Player.cs','base':'ItemComparerBase.cs','treasure':'Common/TreasureComparer.cs',
        'piece':'Common/TreasurePieceComparer.cs','suit':'Common/TreasureSuitComparer.cs','enum':'Common/EnumUtils.cs'}.items()}
    source.verify_code_files(list(files.values()))
    texts={name:path.read_text('utf-8-sig') for name,path in files.items()}
    def method(name,signature):return original_method(texts[name],signature)
    def priority(name):return re.search(r'protected (?:virtual|override) List<.*?DefaultComparerPriorityList.*?\};',texts[name],re.S)[0]
    out='''using System;
using System.Linq;
using System.Collections.Generic;
namespace PanelDataReference {
using ItemInfo=Zjcs.Official.TreasurePanelData.PanelItemInfo;
using PlayerItemDataWrap=Zjcs.Official.TreasurePanelData.PanelItem;
using TreasureSuitInfo=Zjcs.Official.TreasurePanelData.PanelSuitInfo;
using ElementType=Zjcs.Official.TreasurePanelData.ElementType;
using Quality=Zjcs.Official.TreasurePanelData.Quality;
using ItemType=Zjcs.Official.TreasurePanelData.ItemType;
using ItemComparerType=Zjcs.Official.TreasurePanelData.ItemComparerType;
using ComparerOrderType=Zjcs.Official.TreasurePanelData.ComparerOrderType;
using TreasureRowData=Zjcs.Official.TreasurePanelUI.TreasureRowData;
using Source=Zjcs.Official.TreasurePanelData.ITreasurePanelDataSource;
internal sealed class ItemParamTreasure {}
internal sealed class PlayerItemParamTreasureWrap {public bool Active;public int Star;}
internal static class ItemAdapters {
 public static TView GetParam<TParam,TView>(this PlayerItemDataWrap item) where TView:class
  =>item.State==null?null:new PlayerItemParamTreasureWrap{Active=item.State.Active,Star=item.State.Star} as TView;
 public static Zjcs.Official.TreasureCultivation.TreasureState GetItemParamTreasure(this PlayerItemDataWrap item)=>item.State;
 public static Quality GetQuality(this PlayerItemDataWrap item)=>item.Info.Quality;
 public static int GetRank(this PlayerItemDataWrap item)=>throw new Exception("Rank is outside the default source priority lists.");
}
internal sealed class Parser {
 private readonly Source source;public Parser(Source source){this.source=source;}
 public Parser ItemInfoParser=>this;public Parser TreasureSuitInfoParser=>this;public Parser TreasureUpgradeInfoParser=>this;
 public IEnumerable<ItemInfo> GetItemsByType(ItemType type)=>source.GetItemsByType(type);
 public int GetSuitClassIdByTreasure(int id)=>source.GetSuitClassIdByTreasure(id);
 public IEnumerable<TreasureSuitInfo> GetAll()=>source.GetSuits();
 public ItemInfo Get(int id)=>source.GetItemInfo(id);
 public long GetNeedPieceAmountFromTreasurePiece(int id)=>source.GetTotalPieceRequirement(id);
}
internal class ItemComparerBase {
 protected readonly Player mPlayer;public ItemComparerBase(Player player=null){mPlayer=player;}
'''
    out+=priority('base')+'\n'
    for signature in ('public virtual int DefaultComparer(PlayerItemDataWrap x,', 'public virtual int DefaultComparer(ItemInfo x,',
            'protected virtual long GetScore(PlayerItemDataWrap itemData,','protected virtual long GetScore(ItemInfo itemInfo,',
            'protected int Comparer(PlayerItemDataWrap x,','protected int Comparer(ItemInfo x,',
            'public static int ComparerResult(', 'public static int ConvertLong2IntForSort('):
        body=method('base',signature)
        # These metadata paths are unreachable under all three original default priority lists.
        body=body.replace('Parsers.GameSettings.PlayerExpItemId','0').replace('itemInfo.Rank','0')
        body=body.replace('DateTime? dateTime = itemData.AddUpdateTime;','DateTime? dateTime = null;')
        if signature.startswith('public static int ComparerResult'):
            body=re.sub(r'\t\tdefault:\s*\{.*?\n\t\t\}',
                '\t\tdefault: UnityEngine.Debug.LogError("unsupport comparerOrderType : " + type); return 0;',body,flags=re.S)
        out+=body+'\n'
    out+='''}
internal sealed class TreasureComparer:ItemComparerBase {
 public TreasureComparer(Player player):base(player){}
 private long GetPropScore(ItemInfo info)=>throw new Exception("Nondefault property sort.");
 private bool CanUpgradeTreasure(PlayerItemDataWrap data,bool autoMerge)=>throw new Exception("Nondefault upgrade sort.");
 private bool CanWakeUpTreasure(PlayerItemDataWrap data,bool autoMerge)=>throw new Exception("Nondefault awakening sort.");
'''+priority('treasure')+'\n'+method('treasure','public int DefaultComparer(int x,')+'\n'+method('treasure','protected override long GetScore(PlayerItemDataWrap itemData,')+'\n}\n'
    out+='internal sealed class TreasurePieceComparer:ItemComparerBase {public TreasurePieceComparer(Player player):base(player){}\n'+priority('piece')+'\n'
    for sig in ('public int DefaultComparer(int x,','protected override long GetScore(ItemInfo itemInfo,'):
        out+=method('piece',sig).replace('Parsers.Instance','mPlayer.Parser')+'\n'
    out+='}\ninternal sealed class TreasureSuitComparer:ItemComparerBase {public static readonly TreasureSuitComparer sDefault=new TreasureSuitComparer();\n'+priority('suit')+'\n}\n'
    out+='''internal sealed class Player {
 private readonly Source source;public readonly Parser Parser;
 private readonly TreasureComparer mTreasureComparer;private readonly TreasurePieceComparer mTreasurePieceComparer;
 private List<int> mTreasures;private readonly List<int> mNonSuitTreasures=new List<int>();private List<ItemInfo> mOrderedSuit;
 private bool TreasureSummaryIsDirty=true,TreasurePieceTabIsDirty=true;
 public readonly List<TreasureRowData> TreasureSummaryDatum=new List<TreasureRowData>();
 public readonly List<int> TreasurePiecesDatum=new List<int>();
 public readonly Dictionary<ElementType,Dictionary<Quality,List<int>>> TreasureElementCatalog=new Dictionary<ElementType,Dictionary<Quality,List<int>>>();
 public readonly Dictionary<ElementType,int> TreasureElementCount=new Dictionary<ElementType,int>();
 private static readonly IEnumerable<ElementType> sElementTypes=EnumUtils.GetEnumValuesExceptSomeValues<ElementType>(ElementType.None,ElementType.Abyss);
 private static readonly IEnumerable<Quality> sQualityWithOrder=EnumUtils.GetEnumReverseValuesExceptSomeValues<Quality>(default(Quality));
 public Action<PlayerItemDataWrap> OnTreasureAdd;public Action<PlayerItemDataWrap,bool> OnTreasurePiecesRefresh;
 public Player(Source source){this.source=source;Parser=new Parser(source);mTreasureComparer=new TreasureComparer(this);mTreasurePieceComparer=new TreasurePieceComparer(this);InitTreasureSummary();InitTreasureElement();}
 public PlayerItemDataWrap GetItemById(int id)=>source.GetItemById(id);
 public long GetItemAmount(int id)=>source.GetItemAmount(id);
 public long GetOwnedTreasurePieceAmount(int id)=>source.GetItemAmount(id);
 private bool HasItem(int id,long count)=>GetItemAmount(id)>=count;
 private IEnumerable<PlayerItemDataWrap> FindItemsByType(ItemType type)=>source.FindItemsByType(type);
 private void RemoveTreasureFromAllPlans(int id){}
 public int CompareTreasure(int x,int y)=>mTreasureComparer.DefaultComparer(x,y);
 public int ComparePiece(int x,int y)=>mTreasurePieceComparer.DefaultComparer(x,y);
'''
    for sig in ('private void InitTreasureSummary()', 'private void InitTreasureElement()', 'public void RefreshTreasures()',
            'private void DoRefreshTreasureSummary()', 'private void RefreshTreasureSummarySuit()',
            'private void RefreshTreasureSummaryNonSuit()', 'private void RefreshTreasurePieces()',
            'private void AppendTreasure(', 'private void Player_OnTreasureRefresh1(', 'private void Player_OnItemCountUpdate1('):
        body=method('player',sig).replace('Parsers.Instance','Parser').replace('LanguageUtils.GetItemNameKey(', 'source.GetItemNameKey(')
        body=body.replace('private void Player_OnTreasureRefresh1(', 'public void TreasureRefresh(')
        body=body.replace('private void Player_OnItemCountUpdate1(', 'public void ItemCountUpdate(').replace('AwardSourceData sourceData','object sourceData=null')
        if sig=='private void InitTreasureElement()':body=body[:body.index('\n\t\tOnTreasureRefresh +=')]+'\n\t}'
        out+=body+'\n'
    out+='}\ninternal static class EnumUtils {\n'
    for sig in ('public static T[] GetEnumValues<T>()','public static IEnumerable<T> GetEnumValuesExceptSomeValues<T>(',
            'public static IEnumerable<T> GetEnumReverseValuesExceptSomeValues<T>('):out+=method('enum',sig)+'\n'
    return out+'}\n}\n'
