"""Migrate original cooking descriptions, effect tiers and permanent-property math."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

from official_source import ROOT, OfficialSource
from prepare_pet_item_detail_native import enum_names
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/Cooking/OfficialCookingEffects.cs'
RECEIPT = ROOT / 'assets/reference/cooking-effect-rules-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_methods(source):
    code = source.prepared_path / 'official-code/common-source/Common'
    signatures = {
        'CookingExtraInfoRecovery.cs': ['public override string GetCookingExtraInfoDesc('],
        'CookingExtraInfoBuff.cs': ['public override string GetCookingExtraInfoDesc('],
        'CookingExtraInfoProp.cs': ['public override string GetCookingExtraInfoDesc('],
        'CookingPropEffectFullInfo.cs': ['public long GetEffectCount(', 'public bool InRange('],
        'CookingPropEffectFullInfoParser.cs': ['protected override void PostParse(', 'public bool TryGetInfoInRange(', 'public bool TryGetInfos('],
        'FormulaHandler.cs': ['public string GetPercentText(int val)', 'public string GetPercentText(float value)'],
        'StatusEffectInfo.cs': ['public List<int> GetVaildShowScopes('],
        'StatusEffectScopeInfoParser.cs': ['public bool IsLimit('],
        'EnumExt.cs': ['public static PropType ToBasePropType('],
        'PropEnumerationExtensions.cs': ['public static void VisitProps<TVisitor>('],
        'IPropVisitor.cs': ['public interface IPropVisitor'],
        'BattleFormulaHandler.cs': ['public void CalcCookingPropValue(',
            'public void MergePropsInPlace(Dictionary<PropType, long> dest, (PropType, long) add)',
            'public void MergePropsInPlace(Dictionary<PropType, long> dest, IReadOnlyDictionary<PropType, long> add)',
            'public Dictionary<PropType, long> CalcSkillProps(GroupLevelPropCfg propCfg, int rank, int level, SubRank subRank)',
            'public Dictionary<PropType, long> CalcSkillProps(int rankPropId', 'private void CalcSkillProps(int rankPropId',
            'public void ScaleSrcProps(', 'public long GetRawProp(Dictionary<PropType, long> props, PropType type)',
            'public Dictionary<PropType, long> CalcAllCookingProps(', 'public void CalcCookingProps(',
            'private readonly struct MergePropsVisitor'],
        'Formula.cs': ['public static float Int2Float(', 'public static double Long2Double('],
        'LanguageUtils.cs': ['public static void SetCookingFormulaDesc(', 'public static string GetPropTypeNameKey(',
            'public static string GetStatusEffectScopeNameKey(', 'public static string GetItemDescKey(',
            'public static string GetCookingVaildShowScopesName(', 'public static string GetStatusEffectVaildShowScopesName('],
    }
    paths = [code / name for name in signatures]
    paths.extend(code / name for name in ('PropType.cs', 'StatusEffectActivateModeType.cs', 'ItemType.cs'))
    inputs = source.verify_code_files(paths)
    methods = {name: {signature: original_method((code / name).read_text('utf-8-sig'), signature)
        for signature in wanted} for name, wanted in signatures.items()}
    return code, inputs, methods


def render(code, methods):
    def method(name, signature):
        return methods[name][signature]
    names = {name: value for value, name in enum_names(code / 'PropType.cs').items()}
    modes = {name: value for value, name in enum_names(code / 'StatusEffectActivateModeType.cs').items()}
    scopes = method('StatusEffectInfo.cs', 'public List<int> GetVaildShowScopes(')
    scopes = scopes.replace('Player player', 'Func<int, bool> limited')
    scopes = scopes.replace('StatusEffectScopeInfoParser statusEffectScopeInfoParser = Parsers.Instance.StatusEffectScopeInfoParser;', '')
    scopes = scopes.replace('statusEffectScopeInfoParser.IsLimit(player, num)', 'limited(num)')
    recovery = method('CookingExtraInfoRecovery.cs', 'public override string GetCookingExtraInfoDesc(')
    recovery = recovery.replace('public override string GetCookingExtraInfoDesc(int cookId)',
        'public static string Recovery(float CurePercent, double CureValue, ICookingDescriptionServices services)')
    recovery = recovery.replace('LanguageManager.Instance.GetTextFormated(', 'services.Format(')
    buff = method('CookingExtraInfoBuff.cs', 'public override string GetCookingExtraInfoDesc(')
    buff = buff.replace('public override string GetCookingExtraInfoDesc(int cookId)',
        'public static string Buff(int StatusEffectId, ICookingDescriptionServices services)')
    buff = buff.replace('StatusEffectInfo statusEffectInfo = Parsers.Instance.StatusEffectInfoParser.Get(StatusEffectId);',
        'CookingDescriptionStatus statusEffectInfo = services.Status(StatusEffectId);')
    buff = buff.replace('statusEffectInfo.GetVaildShowScopes(MeManager.MainPlayer)', 'statusEffectInfo.GetVaildShowScopes(services.ScopeLimited)')
    buff = buff.replace('EntityProp propCfg = Parsers.Instance.EntityPropParser.Get(fightStatusId);', '')
    buff = buff.replace('Dictionary<PropType, long> dictionary = BattleFormula.Instance.CalcSkillProps(propCfg, 1, 1, SubRank.Norank);',
        'IReadOnlyDictionary<int, long> dictionary = services.SkillProperties(fightStatusId);')
    for name, value in modes.items():
        buff = buff.replace('StatusEffectActivateModeType.' + name, str(value))
    buff = buff.replace('LanguageManager.Instance.GetText(LanguageUtils.GetPropTypeNameKey(type.ToBasePropType()))',
        'services.PropertyName(ToBasePropType(type))')
    buff = buff.replace('LanguageManager.Instance.GetText(LanguageUtils.GetStatusEffectScopeNameKey(id))',
        'services.Text("status_effect_scope_name_" + id)')
    buff = buff.replace('LanguageManager.Instance.GetTextFormated(', 'services.Format(')
    buff = buff.replace('LanguageManager.Instance.GetText(', 'services.Text(')
    buff = re.sub(r'\bPropType\b', 'int', buff)
    permanent = method('CookingExtraInfoProp.cs', 'public override string GetCookingExtraInfoDesc(')
    permanent = permanent.replace('public override string GetCookingExtraInfoDesc(int cookId)',
        'public static string Permanent(int cookId, ICookingDescriptionServices services)')
    permanent = permanent.replace('CookingInfo info = Parsers.Instance.CookingInfoParser.Get(cookId);', '')
    permanent = permanent.replace('Dictionary<PropType, long> propDict = new Dictionary<PropType, long>();\n\t\tBattleFormula.Instance.CalcCookingPropValue(info, 1L, ref propDict);',
        'IReadOnlyDictionary<int, long> propDict = services.PermanentProperties(cookId);')
    permanent = permanent.replace('LanguageManager.Instance.GetText(LanguageUtils.GetPropTypeNameKey(type.ToBasePropType()))',
        'services.PropertyName(ToBasePropType(type))')
    permanent = permanent.replace('LanguageManager.Instance.GetTextFormated(', 'services.Format(')
    permanent = re.sub(r'\bPropType\b', 'int', permanent)
    calc = method('BattleFormulaHandler.cs', 'public void CalcCookingPropValue(')
    calc = calc.replace('public void CalcCookingPropValue(CookingInfo info, long count, ref Dictionary<PropType, long> propDict)',
        'public static void CalcCookingPropValue(CookingPermanentRecipe info, long count, ref Dictionary<int, long> propDict,\n'
        '        IReadOnlyDictionary<int, List<CookingEffectTier>> tiers, Func<int, int, int, long> readProp)')
    calc = calc.replace('CookingExtraInfoProp extraInfo = info.GetExtraInfo<CookingExtraInfoProp>(CookingEffectType.Prop);',
        'CookingPermanentEffect extraInfo = info.Effect;')
    calc = calc.replace('Parsers.Instance.CookingPropEffectFullInfoParser.TryGetInfos(info.Id, out var infos)',
        'tiers.TryGetValue(info.Id, out var infos)')
    calc = calc.replace('LevelPropParser levelPropParser = Parsers.Instance.LevelPropParser;', '')
    calc = calc.replace('levelPropParser.GetProp(extraInfo.PropId, info.ItemInfo.Rank, propType)', 'readProp(extraInfo.PropId, info.Rank, propType)')
    calc = calc.replace('CookingPropEffectFullInfo', 'CookingEffectTier').replace('Formula.Int2Float(', 'Int2Float(')
    calc = re.sub(r'\bPropType\b', 'int', calc)
    merge = method('BattleFormulaHandler.cs', 'public void MergePropsInPlace(Dictionary<PropType, long> dest, (PropType, long) add)')
    merge = merge.replace('public void ', 'private static void ')
    merge = re.sub(r'\bPropType\b', 'int', merge)
    tiers = method('CookingPropEffectFullInfoParser.cs', 'protected override void PostParse(')
    tiers = tiers.replace('protected override void PostParse(CookingPropEffectFullInfo[] configs)',
        'public static Dictionary<int, List<CookingEffectTier>> PrepareTiers(IEnumerable<CookingEffectTier> configs)')
    tiers = tiers.replace('base.PostParse(configs);', '')
    tiers = tiers.replace('mCooking2FullInfos =', 'var mCooking2FullInfos =', 1)
    tiers = tiers.replace('CookingPropEffectFullInfo', 'CookingEffectTier')
    tiers = tiers.replace('Utils.AddToDictCollection(mCooking2FullInfos, cookingPropEffectFullInfo.CookingId, cookingPropEffectFullInfo);',
        'if (!mCooking2FullInfos.TryGetValue(cookingPropEffectFullInfo.CookingId, out var list))\n'
        '                mCooking2FullInfos.Add(cookingPropEffectFullInfo.CookingId, list = new List<CookingEffectTier>());\n'
        '            list.Add(cookingPropEffectFullInfo);')
    tiers = tiers[:tiers.rfind('}')] + 'return mCooking2FullInfos;\n    }'
    base_type = method('EnumExt.cs', 'public static PropType ToBasePropType(').replace('this PropType type', 'int type')
    base_type = base_type.replace('public static PropType ', 'public static int ')
    base_type = re.sub(r'PropType\.(\w+)', lambda match: str(names[match[1]]), base_type)
    int2float = method('Formula.cs', 'public static float Int2Float(')
    tier_query = method('CookingPropEffectFullInfoParser.cs', 'public bool TryGetInfoInRange(')
    tier_query = tier_query.replace('public bool TryGetInfoInRange(int cookingId, long count, out CookingPropEffectFullInfo info)',
        'public static bool TryGetTierInRange(IReadOnlyDictionary<int, List<CookingEffectTier>> tiers, int cookingId, long count, out CookingEffectTier info)')
    tier_query = tier_query.replace('TryGetInfos(cookingId, out var infos)', 'tiers.TryGetValue(cookingId, out var infos)')
    tier_query = tier_query.replace('CookingPropEffectFullInfo', 'CookingEffectTier')
    percentages = '\n'.join(methods['FormulaHandler.cs'].values()).replace('public string GetPercentText(', 'public static string GetPercentText(')
    percentages = percentages.replace('Formula.Int2Float(', 'Int2Float(')
    body = '''using System;
using System.Collections.Generic;

namespace Zjcs.Official.Cooking
{
    [Serializable] public sealed class CookingEffectTier
    {
        public int CookingId, Efficiency;
        public long StartCount, EndCount;
        public bool HasEnd => EndCount > 0;
''' + method('CookingPropEffectFullInfo.cs', 'public long GetEffectCount(') + '\n' + method('CookingPropEffectFullInfo.cs', 'public bool InRange(') + '''
    }
    [Serializable] public sealed class CookingPermanentEffect
    {
        public int PropId;
        public List<int> PropTypes;
    }
    [Serializable] public sealed class CookingPermanentRecipe
    {
        public int Id, Rank;
        public CookingPermanentEffect Effect;
    }
    [Serializable] public sealed class CookingDescriptionStatus
    {
        public int ClassId, MaxActivateTimes, ActivateModeType;
        public bool IsReduceOncePerPlay;
        public List<int> Scopes, FightStatusIds;
''' + scopes + '''
    }
    public interface ICookingDescriptionServices
    {
        string Text(string key);
        string Format(string key, params object[] args);
        string PropertyName(int baseProperty);
        CookingDescriptionStatus Status(int id);
        bool ScopeLimited(int id);
        IReadOnlyDictionary<int, long> SkillProperties(int entityId);
        IReadOnlyDictionary<int, long> PermanentProperties(int cookingId);
    }
    // Original method bodies. Current parser/player/window owners supply data,
    // localization and scope qualification through explicit ports.
    public static class OfficialCookingEffects
    {
''' + '\n\n'.join((tiers, tier_query, calc, merge, int2float, percentages, recovery, buff, permanent, base_type)) + '\n    }\n}\n'
    for token in ('Parsers.', 'LanguageManager.', 'BattleFormula.', 'MeManager.', 'LanguageUtils.',
                  'PropType', 'CookingInfo ', 'Utils.', 'SubRank.'):
        if token in body.replace('PropTypes', '').replace('ToBasePropType', ''):
            raise ValueError('Bind original cooking effect dependency: ' + token)
    return ("\n".join(line.rstrip() for line in body.splitlines()) + "\n").encode()


def reference_source(code, methods):
    def method(name, signature):
        return methods[name][signature]
    prop_enum = original_method((code / 'PropType.cs').read_text('utf-8-sig'), 'public enum PropType')
    mode_enum = original_method((code / 'StatusEffectActivateModeType.cs').read_text('utf-8-sig'), 'public enum StatusEffectActivateModeType')
    item_enum = original_method((code / 'ItemType.cs').read_text('utf-8-sig'), 'public enum ItemType')
    visitor = method('BattleFormulaHandler.cs', 'private readonly struct MergePropsVisitor')
    visitor = visitor.replace('MergePropsVisitor(Dictionary<PropType, long> props)', 'MergePropsVisitor')
    visitor = visitor.replace('private readonly Dictionary<PropType, long> mProps = props;',
        'private readonly Dictionary<PropType, long> mProps;\n        public MergePropsVisitor(Dictionary<PropType, long> props) { mProps = props; }')
    source = '''using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
namespace CookingEffectReference {
''' + prop_enum + '\n' + mode_enum + '\n' + item_enum + '''
public enum CookingEffectType { Recovery, Buff, Prop }
public enum SubRank { None, Norank }
public sealed class Player { }
public sealed class Condition { public Func<bool> Met; public bool IsMet(DataHub hub)=>Met();public sealed class DataHub { public DataHub(Player player){} } }
public sealed class StatusEffectScopeInfo { public Condition Condition; }
public sealed class StatusEffectScopeInfoParser {
 public readonly Dictionary<int,StatusEffectScopeInfo> Rows=new Dictionary<int,StatusEffectScopeInfo>();
 public StatusEffectScopeInfo Get(int id)=>Rows.TryGetValue(id,out var value)?value:null;
''' + method('StatusEffectScopeInfoParser.cs', 'public bool IsLimit(').replace('ICondition.DataHub', 'Condition.DataHub') + '''
}
public sealed class StatusEffectInfo {
 public int ClassId,MaxActivateTimes;public bool IsReduceOncePerPlay;public StatusEffectActivateModeType ActivateModeType;
 public List<int> Scopes=new List<int>(),FightStatusIds=new List<int>();
''' + method('StatusEffectInfo.cs', 'public List<int> GetVaildShowScopes(') + '''
}
public sealed class StatusEffectInfoParser { public readonly Dictionary<int,StatusEffectInfo> Rows=new Dictionary<int,StatusEffectInfo>();public StatusEffectInfo Get(int id)=>Rows.TryGetValue(id,out var value)?value:null; }
public sealed class EntityPropParser { public readonly Dictionary<int,EntityProp> Rows=new Dictionary<int,EntityProp>();public EntityProp Get(int id)=>Rows.TryGetValue(id,out var value)?value:null; }
public sealed class EntityPropGroupLevelInfo { public int LevelPropId; }
public sealed class EntityPropGroupLevelInfoParser { public readonly Dictionary<(int,int),EntityPropGroupLevelInfo> Rows=new Dictionary<(int,int),EntityPropGroupLevelInfo>();public EntityPropGroupLevelInfo Get(int group,SubRank subrank)=>Rows.TryGetValue((group,(int)subrank),out var value)?value:null; }
public class GroupLevelPropCfg { public int GroupLevelPropId,RankPropId;public Dictionary<PropType,long> PropFactors;
 public int GetLevelPropId(SubRank subRank)=>Parsers.Instance.EntityPropGroupLevelInfoParser.Get(GroupLevelPropId,subRank)?.LevelPropId??0;
}
public sealed class EntityProp:GroupLevelPropCfg { }
public sealed class LevelPropParser {
 public readonly Dictionary<int,Dictionary<int,Dictionary<PropType,long>>> Rows=new Dictionary<int,Dictionary<int,Dictionary<PropType,long>>>();
 public readonly Dictionary<int,int> Maximum=new Dictionary<int,int>();
 public readonly Dictionary<int,(List<PropType> Types,long Value)> Defaults=new Dictionary<int,(List<PropType>,long)>();
 public IReadOnlyDictionary<PropType,long> GetProps(int id,int level) {
  if(!Rows.TryGetValue(id,out var rows))return null;
  if(!rows.TryGetValue(level,out var values)) {if(level<Maximum[id]||!rows.TryGetValue(Maximum[id],out values))return null;}
  if(Defaults.TryGetValue(id,out var defaults))foreach(var prop in defaults.Types)if(!values.ContainsKey(prop))values.Add(prop,defaults.Value);
  return values;
 }
 public long GetProp(int id,int level,PropType type){var values=GetProps(id,level);return values!=null&&values.TryGetValue(type,out var value)?value:0;}
}
public class Formula {
''' + method('Formula.cs', 'public static float Int2Float(') + '\n' + method('Formula.cs', 'public static double Long2Double(') + '''
}
public class FormulaHandler {
''' + '\n'.join(methods['FormulaHandler.cs'].values()) + '''
}
public static class ListPool<T> { public static List<T> Rent()=>new List<T>();public static void Return(List<T> list){} }
''' + method('IPropVisitor.cs', 'public interface IPropVisitor') + '''
public sealed class PropDictionaryForCustom:Dictionary<PropType,long> { }
public static class PropEnumerationExtensions {
''' + method('PropEnumerationExtensions.cs', 'public static void VisitProps<TVisitor>(') + '''
}
public sealed class GLoggerErrorInterpolatedStringHandler { readonly StringBuilder value=new StringBuilder();public GLoggerErrorInterpolatedStringHandler(int a,int b,out bool enabled){enabled=true;}public void AppendLiteral(string text)=>value.Append(text);public void AppendFormatted<T>(T item,int alignment,string format,string expression)=>value.Append(item);public override string ToString()=>value.ToString(); }
public static class Log { public static readonly List<string> Errors=new List<string>();public static void Error(ref GLoggerErrorInterpolatedStringHandler message,object context,string member,string path,int line)=>Errors.Add(message.ToString()); }
public sealed class CookingPropEffectFullInfo {
 public int CookingId,Efficiency;public long StartCount,EndCount;public bool HasEnd=>EndCount>0;
''' + method('CookingPropEffectFullInfo.cs', 'public long GetEffectCount(') + '\n' + method('CookingPropEffectFullInfo.cs', 'public bool InRange(') + '''
}
public class LubanCsvParser<T> { protected virtual void PostParse(T[] configs){} }
public static class Utils { public static void AddToDictCollection<TKey,TValue>(Dictionary<TKey,List<TValue>> values,TKey key,TValue value){if(!values.TryGetValue(key,out var list))values.Add(key,list=new List<TValue>());list.Add(value);} }
public sealed class CookingPropEffectFullInfoParser:LubanCsvParser<CookingPropEffectFullInfo> {
 private Dictionary<int,List<CookingPropEffectFullInfo>> mCooking2FullInfos;
 public void Initialize(CookingPropEffectFullInfo[] rows)=>PostParse(rows);
''' + '\n'.join(methods['CookingPropEffectFullInfoParser.cs'].values()) + '''
}
public abstract class CookingExtraInfoBase { public abstract string GetCookingExtraInfoDesc(int cookId); }
public sealed class CookingExtraInfoRecovery:CookingExtraInfoBase {
 public float CurePercent;public double CureValue;
''' + method('CookingExtraInfoRecovery.cs', 'public override string GetCookingExtraInfoDesc(') + '''
}
public sealed class CookingExtraInfoBuff:CookingExtraInfoBase {
 public int StatusEffectId;
''' + method('CookingExtraInfoBuff.cs', 'public override string GetCookingExtraInfoDesc(') + '''
}
public sealed class CookingExtraInfoProp:CookingExtraInfoBase {
 public int PropId;public List<PropType> PropTypes;
''' + method('CookingExtraInfoProp.cs', 'public override string GetCookingExtraInfoDesc(') + '''
}
public sealed class ItemInfo { public int Rank;public ItemType ItemType; }
public sealed class ItemInfoParser { public readonly Dictionary<int,ItemInfo> Rows=new Dictionary<int,ItemInfo>();public ItemInfo Get(int id)=>Rows[id]; }
public sealed class GameSettings { public readonly HashSet<ItemType> SkillPieceTypes=new HashSet<ItemType>(); }
public sealed class CookingInfo { public int Id;public ItemInfo ItemInfo;public Dictionary<CookingEffectType,CookingExtraInfoBase> EffectInfos=new Dictionary<CookingEffectType,CookingExtraInfoBase>();
 public T GetExtraInfo<T>(CookingEffectType type) where T:CookingExtraInfoBase=>EffectInfos.TryGetValue(type,out var value)?value as T:null;
 public bool HaveEffect(CookingEffectType type)=>EffectInfos.ContainsKey(type);
}
public sealed class PlayerCookingDataWrap { public CookingInfo Info;public long UseTimes; }
public sealed class CookingInfoParser { public readonly Dictionary<int,CookingInfo> Rows=new Dictionary<int,CookingInfo>();public CookingInfo Get(int id)=>Rows.TryGetValue(id,out var value)?value:null; }
public sealed class Parsers {
 public static readonly Parsers Instance=new Parsers();
 public static readonly GameSettings GameSettings=new GameSettings();
 public readonly ItemInfoParser ItemInfoParser=new ItemInfoParser();
 public readonly CookingInfoParser CookingInfoParser=new CookingInfoParser();
 public readonly CookingPropEffectFullInfoParser CookingPropEffectFullInfoParser=new CookingPropEffectFullInfoParser();
 public readonly StatusEffectScopeInfoParser StatusEffectScopeInfoParser=new StatusEffectScopeInfoParser();
 public readonly StatusEffectInfoParser StatusEffectInfoParser=new StatusEffectInfoParser();
 public readonly EntityPropParser EntityPropParser=new EntityPropParser();
 public readonly EntityPropGroupLevelInfoParser EntityPropGroupLevelInfoParser=new EntityPropGroupLevelInfoParser();
 public readonly LevelPropParser LevelPropParser=new LevelPropParser();
}
public sealed class BattleFormula:Formula {
 public static readonly BattleFormula Instance=new BattleFormula();
''' + visitor + '\n' + '\n'.join(body for signature, body in methods['BattleFormulaHandler.cs'].items()
    if signature != 'private readonly struct MergePropsVisitor') + '''
}
public static class MeManager { public static Player MainPlayer; }
public sealed class LanguageManager {
 public static readonly LanguageManager Instance=new LanguageManager();
 public Func<string,string> Text;public Func<string,object[],string> Format;
 public string GetText(string key)=>Text(key);public string GetTextFormated(string key,params object[] args)=>Format(key,args);
}
public static class EnumExt {
''' + method('EnumExt.cs', 'public static PropType ToBasePropType(') + '''
}
public sealed class MultiLanguageText { public string Key;public object[] Args;public void SetKey(string key,params object[] args){Key=key;Args=args;} }
public static class LanguageUtils {
''' + '\n'.join(methods['LanguageUtils.cs'].values()) + '\n}\n}\n'
    return '\n'.join(line.rstrip() for line in source.splitlines()) + '\n'


def prepare(check=False, reference_work=None):
    source = OfficialSource()
    code, inputs, methods = source_methods(source)
    raw = render(code, methods)
    guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:cooking-effect-rules:' + DEST.relative_to(ROOT).as_posix()).hex
    outputs = {DEST: raw, Path(str(DEST) + '.meta'): ('fileFormatVersion: 2\nguid: ' + guid + '\n').encode()}
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    for path, value in outputs.items():
        if path.exists() and path.read_bytes() == value:
            continue
        if check or path.exists() and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve or reconcile cooking effect rules: ' + str(path))
        path.write_bytes(value)
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    record = dict(manifest=source.version, inputs=inputs,
        methods={name: {signature: sha(body.encode()) for signature, body in wanted.items()} for name, wanted in methods.items()},
        outputs={path.relative_to(ROOT).as_posix(): sha(value) for path, value in outputs.items()},
        adaptations=['Numeric property identities replace the original enum; the original base-property mapping is retained.',
            'Current property/parser/player/localization owners are explicit callbacks; original descriptions retain grouping, punctuation, signs and float formatting.',
            'Permanent-property accumulation retains zero entries and original unchecked long arithmetic.',
            'Tier initialization retains source sorting and reverse end-count construction; scope descriptions always include their first configured scope.'])
    encoded = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
    if check:
        if RECEIPT.read_bytes() != encoded:
            raise ValueError('Cooking effect rule provenance differs')
    else:
        RECEIPT.write_bytes(encoded)
    if reference_work is not None:
        work = reference_work.resolve()
        if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
            raise ValueError('Use an owned cooking validation workspace')
        (work / 'CookingEffectReference.cs').write_text(reference_source(code, methods), encoding='utf8', newline='\n')
    print('Verified original cooking effect methods:', sum(map(len, methods.values())), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--reference-work', type=Path)
    args = parser.parse_args()
    prepare(args.check, args.reference_work)
