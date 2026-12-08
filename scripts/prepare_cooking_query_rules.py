"""Migrate the original cooking qualification, quantity and recovery queries."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path
from official_source import ROOT, OfficialSource
from prepare_pet_score_chest_preview import original_method
from official_apk import Apk
from official_tables import Constructors
from prepare_current_cooking_data import project

DEST = ROOT / 'unity/Assets/Game/Runtime/Official/Cooking'
RECEIPT = ROOT / 'assets/reference/cooking-query-rules-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def reference_source(methods):
    def method(file, signature): return methods[file][signature]
    condition = []
    for name in ('None', 'Always', 'MapUnlock', 'UsedItem'):
        extra = 'public int MapClassId;' if name == 'MapUnlock' else ('public int ClassId; public SourceOperate UseSourceOperate;' if name == 'UsedItem' else '')
        body = method(name+'Condition.cs', 'public override bool IsMet(')
        if name == 'UsedItem':
            body += '\n'+method('UsedItemCondition.cs', 'public override (long current, long target) GetProgress(')
            body += '\n'+method('UsedItemCondition.cs', 'private long GetValue(')
        condition.append('public class '+name+'Condition:ICondition { '+extra+' public override ConditionType Type=>ConditionType.'+name+';\n'+body+'\n}')
    return '''using System;
using System.Collections.Generic;
using System.Text;
namespace CookingQueryReference {
public enum ConditionType { None, Always, MapUnlock, UsedItem }
public enum CookingType { Recovery }
public enum CookingEffectType { Recovery }
public enum SourceOperate { None }
public enum PropType { MaxHp }
public abstract class ICondition {
 public sealed class DataHub { readonly Player player; public DataHub(Player player){this.player=player;} public bool TryGetPlayer(out Player value){value=player;return value!=null;} }
 public abstract bool IsMet(DataHub hub);public abstract ConditionType Type{get;}public virtual (long current,long target) GetProgress(DataHub hub)=>(0,0);
}
public sealed class PlayerItemUsedDataWrap { public SourceOperate SourceOperate; }
public sealed class UsedManager { public Dictionary<int,List<PlayerItemUsedDataWrap>> ItemUsedDataDict=new Dictionary<int,List<PlayerItemUsedDataWrap>>(); }
public sealed class Player {
 public readonly Dictionary<int,long> Items=new Dictionary<int,long>();public readonly HashSet<int> Maps=new HashSet<int>();
 public readonly UsedManager ItemUsedManager=new UsedManager();public double MaxHp;
 public Player BattlePropsOutFight=>this;
 public long GetItemAmount(int item)=>Items.TryGetValue(item,out var value)?value:0;
 public bool IsMapAccessible(int map)=>Maps.Contains(map);
}
public sealed class BattleFormula { public static readonly BattleFormula Instance=new BattleFormula();public double GetProp(Player player,PropType type)=>player.MaxHp; }
public static class Parsers { public sealed class Settings{public long MaxCookingCountAtATime;}public static readonly Settings GameSettings=new Settings(); }
public sealed class GLoggerErrorInterpolatedStringHandler {
 readonly StringBuilder text=new StringBuilder();public GLoggerErrorInterpolatedStringHandler(int literals,int count,out bool enabled){enabled=true;}
 public void AppendLiteral(string value)=>text.Append(value);public void AppendFormatted<T>(T value,int alignment,string format,string expression)=>text.Append(value);
 public override string ToString()=>text.ToString();
}
public static class Log { public static readonly List<string> Errors=new List<string>();public static void Error(ref GLoggerErrorInterpolatedStringHandler value,object context,string member,string path,int line)=>Errors.Add(value.ToString()); }
public abstract class CookingExtraInfoBase { }
public sealed class CookingExtraInfoRecovery:CookingExtraInfoBase {
 public float CurePercent;public double CureValue;
''' + method('CookingExtraInfoRecovery.cs','public float GetTotalCurePercent(')+'\n'+method('CookingExtraInfoRecovery.cs','public long GetTotalCureValue(')+'''
}
public sealed class CookingInfo {
 public int Id;public CookingType Type;public Dictionary<int,long> Materials;public ICondition Condition;
 public Dictionary<CookingEffectType,CookingExtraInfoBase> EffectInfos=new Dictionary<CookingEffectType,CookingExtraInfoBase>();
 public T GetExtraInfo<T>(CookingEffectType type) where T:CookingExtraInfoBase=>EffectInfos.TryGetValue(type,out var value)?value as T:null;
'''+'\n'.join(method('CookingInfo.cs',sig) for sig in ('public bool IsLimit(','public long CalcCanMakeCount(','public bool CanMake()'))+'''
}
public sealed class CookingInfoParser {
 public Dictionary<int,CookingInfo> configs=new Dictionary<int,CookingInfo>();public Dictionary<CookingType,List<CookingInfo>> CookingTypeDict=new Dictionary<CookingType,List<CookingInfo>>();
'''+'\n'.join(method('CookingInfoParser.cs',sig) for sig in ('public int GetBestUnlockedRecoveryCookingId(','public void GetUnlockedCooking(','public int GetLearnedCount('))+'''
}
public static class Formula {
'''+method('Formula.cs','public static int Float2Int(')+'\n}\n'+'\n'.join(condition)+'\n}\n'


def prepare(check=False, reference_work=None):
    source = OfficialSource()
    code = source.prepared_path / 'official-code/common-source/Common'
    signatures = {
        'CookingInfo.cs': ['public bool IsLimit(', 'public long CalcCanMakeCount(', 'public bool CanMake()'],
        'CookingInfoParser.cs': ['public int GetBestUnlockedRecoveryCookingId(', 'public void GetUnlockedCooking(', 'public int GetLearnedCount('],
        'CookingExtraInfoRecovery.cs': ['public float GetTotalCurePercent(', 'public long GetTotalCureValue('],
        'AlwaysCondition.cs': ['public override bool IsMet('],
        'NoneCondition.cs': ['public override bool IsMet('],
        'MapUnlockCondition.cs': ['public override bool IsMet('],
        'UsedItemCondition.cs': ['public override bool IsMet(', 'public override (long current, long target) GetProgress(', 'private long GetValue('],
        'Formula.cs': ['public static int Float2Int('],
    }
    inputs = source.verify_code_files([code / name for name in signatures])
    methods = {name: {sig: original_method((code / name).read_text('utf-8-sig'), sig) for sig in sigs}
               for name, sigs in signatures.items()}
    quantity = methods['CookingInfo.cs']['public long CalcCanMakeCount(']
    quantity = quantity.replace('public long CalcCanMakeCount(Player player)',
        'public static long CalcCanMakeCount(IEnumerable<KeyValuePair<int, long>> Materials, long maximum, Func<int, long> amount)')
    quantity = quantity.replace('Parsers.GameSettings.MaxCookingCountAtATime', 'maximum').replace('player.GetItemAmount(', 'amount(')
    percent = methods['CookingExtraInfoRecovery.cs']['public float GetTotalCurePercent(']
    percent = percent.replace('public float GetTotalCurePercent(Player player)',
        'public static float GetTotalCurePercent(float CurePercent, double CureValue, double maxHp)')
    percent = percent.replace('BattleFormula.Instance.GetProp(player.BattlePropsOutFight, PropType.MaxHp)', 'maxHp')
    value = methods['CookingExtraInfoRecovery.cs']['public long GetTotalCureValue(']
    value = value.replace('public long GetTotalCureValue(double maxHp)',
        'public static long GetTotalCureValue(float CurePercent, double CureValue, double maxHp)')
    best = methods['CookingInfoParser.cs']['public int GetBestUnlockedRecoveryCookingId(']
    begin = best.index('\t\tfloat num = float.MinValue;')
    best = '''public static int GetBestUnlockedRecoveryCookingId<T>(IEnumerable<T> recoveryRecipes,
        Func<T, bool> limited, Func<T, float> recovery, Func<T, int> itemId, Action<string> report)
    {
        if (recoveryRecipes == null) {
            report("CookingInfoParser GetBestUnlockedRecoveryCookingId error: cant find any cooking, type:Recovery");
            return 0;
        }
''' + best[begin:]
    best = best.replace('foreach (CookingInfo item in value)', 'foreach (T item in recoveryRecipes)')
    best = best.replace('item.IsLimit(player)', 'limited(item)').replace('item.GetExtraInfo<CookingExtraInfoRecovery>(CookingEffectType.Recovery).GetTotalCurePercent(player)', 'recovery(item)').replace('item.Id', 'itemId(item)')
    unlocked = methods['CookingInfoParser.cs']['public void GetUnlockedCooking(']
    unlocked = unlocked.replace('public void GetUnlockedCooking(Player player, ref List<CookingInfo> cookingInfos)',
        'public static void GetUnlockedCooking<T>(IEnumerable<T> recipes, Func<T, bool> limited, ref List<T> cookingInfos)')
    unlocked = unlocked.replace('CookingInfo value in configs.Values', 'T value in recipes').replace('value.IsLimit(player)', 'limited(value)')
    learned = methods['CookingInfoParser.cs']['public int GetLearnedCount(']
    learned = learned.replace('public int GetLearnedCount(Player player)',
        'public static int GetLearnedCount<T>(IEnumerable<T> recipes, Func<T, bool> limited)')
    learned = learned.replace('CookingInfo value in configs.Values', 'T value in recipes').replace('value.IsLimit(player)', 'limited(value)')
    text = '''using System;
using System.Collections.Generic;

namespace Zjcs.Official.Cooking
{
    // Original method bodies; the owning player/parser supply their actual data.
    public static class OfficialCookingQueries
    {
        public static bool IsConditionMet(string type, int map, int item, int source,
            Func<int, bool> mapAccessible, Func<int, int, bool> itemUsed)
        {
            switch (type) {
                case "NoneCondition": return true;
                case "AlwaysCondition": return false;
                case "MapUnlockCondition": return mapAccessible(map);
                case "UsedItemCondition": return itemUsed(item, source);
                default: throw new InvalidOperationException("Bind the original cooking condition: " + type);
            }
        }
''' + '\n\n'.join([quantity, percent, value, best, unlocked, learned,
    methods['Formula.cs']['public static int Float2Int(']]) + '\n    }\n}\n'
    outputs = {DEST / 'OfficialCookingQueries.cs': text.encode(), DEST / 'Zjcs.Official.Cooking.asmdef':
        (json.dumps(dict(name='Zjcs.Official.Cooking', references=[], noEngineReferences=True), indent=2)+'\n').encode()}
    for path in [DEST, *list(outputs)]:
        meta = Path(str(path) + '.meta')
        token = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:official-cooking-queries:' + path.relative_to(ROOT).as_posix()).hex
        outputs[meta] = ('fileFormatVersion: 2\nguid: '+token+'\n'+('folderAsset: yes\nDefaultImporter:' if path == DEST else
            ('AssemblyDefinitionImporter:' if path.suffix == '.asmdef' else 'MonoImporter:'))+'\n  externalObjects: {}\n').encode()
    payload = ROOT / 'unity/Assets/StreamingAssets/Cooking/cooking.json'
    proof_path = ROOT / 'assets/reference/current-cooking-data-source-manifest.json'
    proof = json.loads(proof_path.read_bytes())
    expected, = [row['sha256'] for row in proof['outputs'] if row['path'] == payload.relative_to(ROOT).as_posix()]
    if proof['manifest'] != source.version or sha(payload.read_bytes()) != expected:
        raise ValueError('Verify the current cooking payload before adapting its queries')
    with Apk.current() as apk:
        constructors = Constructors(source.prepared_path / 'official-code')
        tables, hashes, table_proofs = {}, {}, {}
        for name, kind, key in (('cooking','TbCookingInfo','cookingTable'),('item','TbItemInfo','itemTable'),('game_settings','TbGameSettings','settingsTable')):
            obj=apk.asset('config_luban','/'+name+'.g.bytes');raw=obj.read().m_Script.encode('utf8','surrogateescape')
            tables[name]=constructors.table(raw,kind);hashes[key]=sha(raw)
            table_proofs[name]=dict(source=apk.provenance(obj),sha256=sha(raw))
        current=json.loads(payload.read_bytes())
        if project(tables['cooking'],tables['item'],tables['game_settings'],source.version,hashes) != current:
            raise ValueError('The installed cooking projection differs from the pinned raw tables')
        raw_rows={row['Id']:row for row in tables['cooking']}; shapes=[]
        for row in current['recipes']:
            original=raw_rows[row['id']]['Materials']
            if dict(original or {}) != {m['itemId']:m['count'] for m in row['materials']}:
                raise ValueError('Verify original cooking materials: '+str(row['id']))
            if original is None or list(original) != [m['itemId'] for m in row['materials']]:
                raise ValueError('Migrate cooking material nullness or order before adapting the installed projection: '+str(row['id']))
            shapes.append(dict(id=row['id'],materialsNull=original is None,materialOrder=list(original) if original is not None else None))
    inputs.update({p.relative_to(ROOT).as_posix(): sha(p.read_bytes()) for p in [Path(__file__), payload, proof_path]})
    runtime_paths=[ROOT/'scripts/test_cooking_query_rules.ps1',ROOT/'scripts/fixtures/cooking_query_rules_validation.cs']
    for name in ('Offline/Cooking/OfflineCookingService.cs','Offline/Cooking/Zjcs.Offline.Cooking.asmdef',
                 'Offline/Progression/OfflineCookingUseHistory.cs','Offline/BagItemQueries/OfflineBagItemQueries.cs',
                 'Offline/BagItemQueries/Zjcs.Offline.BagItemQueries.asmdef'):
        runtime_paths.append(ROOT/'unity/Assets/Game/Runtime'/name)
    record = dict(manifest=source.version, inputs=inputs, tables=table_proofs, material_shapes=shapes, methods={name:{sig:sha(body.encode()) for sig,body in rows.items()} for name,rows in methods.items()},
        runtime_bindings={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in runtime_paths},
        outputs={p.relative_to(ROOT).as_posix():sha(raw) for p,raw in outputs.items()},
        adaptations=['Player availability remains with the caller; condition dispatch retains the original four consumed predicates.',
            'Recipe and inventory callbacks replace global parser/player ownership without changing iteration, arithmetic or tie order.',
            'Best recovery selection compares raw float percentages; display ranking separately retains Formula.Float2Int.'])
    prior = json.loads(RECEIPT.read_bytes()).get('outputs',{}) if RECEIPT.exists() else {}
    for path,raw in outputs.items():
        if path.exists() and path.read_bytes() == raw:continue
        if check:raise ValueError('Official cooking query differs: '+str(path))
        if path.exists() and sha(path.read_bytes()) != prior.get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve another cooking query edit: '+str(path))
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    raw=(json.dumps(record,ensure_ascii=False,indent=2)+'\n').encode()
    if check:
        if not RECEIPT.exists() or RECEIPT.read_bytes()!=raw:raise ValueError('Cooking query provenance differs')
    else:RECEIPT.write_bytes(raw)
    if reference_work:
        work=reference_work.resolve()
        if work.parent != ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Use an owned validation workspace')
        (work/'CookingQueryReference.cs').write_text(reference_source(methods),encoding='utf8',newline='\n')
    print('Verified original cooking query methods',sum(map(len,methods.values())),flush=True)

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');parser.add_argument('--reference-work',type=Path)
    args=parser.parse_args();prepare(args.check,args.reference_work)
