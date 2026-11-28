"""Compile the original comparator bodies independently of the selected-score runtime port."""
import re
from official_source import OfficialSource
from prepare_pet_score_chest_preview import original_method


def oracle():
    source=OfficialSource();root=source.prepared_path/'official-code/common-source'
    paths={key:root/name for key,name in dict(base='ItemComparerBase.cs',treasure='Common/TreasureComparer.cs',enum='Common/EnumExt.cs').items()}
    source.verify_code_files(list(paths.values()))
    text={key:path.read_text('utf-8-sig') for key,path in paths.items()}
    code='''using System;
using System.Collections.Generic;
namespace ElementComparerReference {
using ItemInfo=Zjcs.Official.TreasurePanelData.PanelItemInfo;
using PlayerItemDataWrap=Zjcs.Official.TreasurePanelData.PanelItem;
using Quality=Zjcs.Official.TreasurePanelData.Quality;
using ItemType=Zjcs.Official.TreasurePanelData.ItemType;
using ItemComparerType=Zjcs.Official.TreasurePanelData.ItemComparerType;
using ComparerOrderType=Zjcs.Official.TreasurePanelData.ComparerOrderType;
using PropType=Zjcs.Official.ProfessionUI.ProfessionPropertyType;
using PropFilterType=Zjcs.Official.PartnersUI.PropFilterType;
using Source=Zjcs.Official.TreasurePanelData.ITreasureElementComparerSource;
internal sealed class ItemParamTreasure {}
internal sealed class PlayerItemParamTreasureWrap {public bool Active;public int Star;}
internal static class ItemAdapters {
 public static TView GetParam<TParam,TView>(this PlayerItemDataWrap item) where TView:class
  =>item.State==null?null:new PlayerItemParamTreasureWrap{Active=item.State.Active,Star=item.State.Star} as TView;
 public static Zjcs.Official.TreasureCultivation.TreasureState GetItemParamTreasure(this PlayerItemDataWrap item)=>item.State;
 public static Quality GetQuality(this PlayerItemDataWrap item)=>item.Info.Quality;
 public static int GetRank(this PlayerItemDataWrap item)=>throw new Exception("Rank is outside the element-page priorities.");
}
internal sealed class Player { public readonly Source Source; public Player(Source source){Source=source;} }
internal sealed class TreasureInfo {public int[] LevelPropTypes;}
internal sealed class Parser {
 public static Parser Instance; private readonly Source source; public Parser(Source source){this.source=source;}
 public Parser TreasureInfoParser=>this;public TreasureInfo Get(int id)=>new TreasureInfo{LevelPropTypes=new[]{source.GetFirstLevelProp(id)}};
}
internal static class Formula {public static Source Source;public static int GetTreasureIdByPieceId(int id)=>Source.GetTreasureIdByPieceId(id);}
internal class ItemComparerBase {
 protected readonly Player mPlayer; public ItemComparerBase(Player player){mPlayer=player;}
'''
    for signature in ('protected virtual long GetScore(PlayerItemDataWrap itemData,','protected int Comparer(PlayerItemDataWrap x,',
            'public static int ComparerResult(','public static int ConvertLong2IntForSort('):
        body=original_method(text['base'],signature)
        body=body.replace('Parsers.GameSettings.PlayerExpItemId','0').replace('DateTime? dateTime = itemData.AddUpdateTime;','DateTime? dateTime = null;')
        if signature.startswith('public static int ComparerResult'):
            body=re.sub(r'\t\tdefault:\s*\{.*?\n\t\t\}', '\t\tdefault: UnityEngine.Debug.LogError("unsupport comparerOrderType : "+type);return 0;',body,flags=re.S)
        code+=body+'\n'
    code+='''}
internal sealed class TreasureComparer:ItemComparerBase {
 public Func<PlayerItemDataWrap,bool,bool> OnCheckUpgradeTreasure,OnCheckWakeUpTreasure;
 public TreasureComparer(Source source):base(new Player(source)){Parser.Instance=new Parser(source);Formula.Source=source;}
'''
    # Keep the actual original priority declarations, separate from the runtime's generated tuples.
    for name in ('TreasurePanelComparerPropPriorityList','AscTreasurePanelComparerPropPriorityList',
            'TreasurePanelComparerQualityPriorityList','AscTreasurePanelComparerQualityPriorityList',
            'TreasurePanelComparerLevelPriorityList','AscTreasurePanelComparerLevelPriorityList'):
        code+=re.search(r'protected List<[^\n]+> '+name+r' .*?\};',text['treasure'],re.S)[0]+'\n'
    for signature in ('protected override long GetScore(PlayerItemDataWrap itemData,','private long GetPropScore(',
            'private bool CanUpgradeTreasure(','private bool CanWakeUpTreasure('):
        body=original_method(text['treasure'],signature).replace('Parsers.Instance','Parser.Instance')
        if signature.startswith('private long GetPropScore'):
            body=re.sub(r'\t\t\t\tGLoggerErrorInterpolatedStringHandler.*?\n\t\t\t\treturn 0L;',
                '\t\t\t\tUnityEngine.Debug.LogError("Item:"+itemInfo.ClassId+" is not treasure or treasurePiece!");\n\t\t\t\treturn 0L;',body,flags=re.S)
        code+=body+'\n'
    for label in ('Prop','Quality','Level'):
        for prefix in ('TreasurePanelComparer','AscTreasurePanelComparer'):
            code+=original_method(text['treasure'],'public int '+prefix+label+'Priority(')+'\n'
        code+=original_method(text['treasure'],'public int TreasurePanelComparer'+label+'PriorityByIsReverse(')+'\n'
    prop_filter=original_method(text['enum'],'public static PropFilterType PropTypeToPropFilterType(')
    prop_filter=re.sub(r'\t\t\tGLoggerWarnInterpolatedStringHandler.*?\n\t\t\treturn PropFilterType.Other;',
        '\t\t\tUnityEngine.Debug.LogWarning("没有配置 "+type+" 到 PropFilterType 的转换！");\n\t\t\treturn PropFilterType.Other;',prop_filter,flags=re.S)
    return code+'}\ninternal static class EnumExt {\n'+prop_filter+'\n}\n}\n'
