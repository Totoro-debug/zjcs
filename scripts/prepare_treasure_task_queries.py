"""Port fixed-source treasure task key construction and cumulative count queries."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_apk import Apk
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from official_manifest import read_asset_manifest
from prepare_pet_score_chest_preview import original_method

CODE = ROOT / 'unity/Assets/Game/Runtime/Official/TreasureCultivation/OfficialTreasureTaskQueries.cs'
DATA = ROOT / 'unity/Assets/Game/Resources/Treasure/treasure-task-data.json'
RECEIPT = ROOT / 'assets/reference/treasure-task-queries-source-manifest.json'
KINDS = ('TreasureData', 'TreasureDataEquipSplitTimes', 'TreasureDataEquipLevel', 'TreasureDataCostItem',
    'TreasureDataGameEndResult', 'TreasureDataBattleStatus', 'TreasureDataMapExploreData',
    'TreasureDataGameDestroyMonsterKind', 'TreasureDataTaskCompleteTimes', 'TreasureDataGetItem')
KEYS = ('BlackboardDataKey', 'BlackboardDataKeyEquipSplitTimes', 'BlackboardDataKeyEquipLevel',
    'BlackboardDataKeyCostItem', 'BlackboardDataKeyGameEndResult', 'BlackboardDataKeyBattleStatus',
    'BlackboardDataKeyMapExploreData', 'BlackboardDataKeyGameDestroyMonsterKind',
    'BlackboardDataKeyTaskCompleteTimes', 'BlackboardDataKeyGetItem')
ENUMS = ('BlackboardDataType', 'EquipPos', 'SourceOperate', 'BattleEventType', 'MapEntityWorldStageType', 'TaskType')


def sha(raw): return hashlib.sha256(raw).hexdigest()


def build():
    source = OfficialSource(); root = source.prepared_path / 'official-code'; consumed = []
    def read(name):
        path = root / 'common-source/Common' / (name + '.cs')
        consumed.append(path)
        return path.read_text('utf-8-sig')
    parts = ['// Original task queries, key identities and enum values; injected cumulative player/forest owners.',
        'using System; using System.Collections.Generic; using System.ComponentModel;',
        'namespace Zjcs.Official.TreasureTaskRules {',
        'public interface ITreasureTaskPlayer { T GetBlackboardDataValue<T>(BlackboardDataKey key); }']
    for name in ENUMS:
        parts.append(original_method(read(name), 'public enum ' + name))
    for name in KEYS:
        text = read(name).replace('using MessagePack;', '').replace('namespace Common;', '')
        text = re.sub(r'(?m)^\s*\[(?:MessagePackObject|Key|IgnoreMember)[^\n]*\]\s*\n', '', text)
        text = text.replace(' : MySerializable', '')
        for signature in re.findall(r'public (?:virtual|override) (?:AchievementDataKey|ushort) (?:GetAchievementDataKey|GetOpCode)\(', text):
            text = text.replace(original_method(text, signature), '')
        parts.append(text)
    base = read('TreasureDataBase')
    parts.append('''public abstract class TreasureDataBase {
        protected List<BlackboardDataKey> mBlackboardDataKeys;
        public BlackboardDataType BlackboardDataType;
        public WorldStageTypeForestInfoParser WorldStages;
    ''' + '\n'.join(original_method(base, signature).replace('Player player', 'ITreasureTaskPlayer player') for signature in (
        'public virtual List<BlackboardDataKey> GetBlackboardDataKeys(',
        'protected virtual void InitBlackboardDataKey(', 'public virtual long GetCurrentCount(')) + '\n}')
    for name in KINDS:
        text = read(name)
        fields = re.findall(r'(?m)^\s*public (?!const\b)([\w<>?]+) (\w+);\s*$', text)
        body = ['public ' + kind + ' ' + field + ';' for kind, field in fields]
        for signature in ('public override List<BlackboardDataKey> GetBlackboardDataKeys(', 'protected override void InitBlackboardDataKey('):
            if signature in text:
                body.append(original_method(text, signature).replace('Parsers.Instance.WorldStageTypeForestInfoParser', 'WorldStages'))
        parts.append('public sealed class ' + name + ' : TreasureDataBase {\n' + '\n'.join(body) + '\n}')
    forest = read('WorldStageTypeForestInfoParser')
    parts.append('''public sealed class WorldStageTypeForestInfo { public MapEntityWorldStageType WorldStageType, ParentType; }
    public sealed class WorldStageTypeForestInfoParser {
        private readonly Dictionary<MapEntityWorldStageType,WorldStageTypeForestInfo> configs;
        private readonly Dictionary<MapEntityWorldStageType,MapEntityWorldStageType> mWorldStageTypeParentDic = new Dictionary<MapEntityWorldStageType,MapEntityWorldStageType>();
        private readonly Dictionary<MapEntityWorldStageType,HashSet<MapEntityWorldStageType>> mWorldStageTypeChildrenSetDic = new Dictionary<MapEntityWorldStageType,HashSet<MapEntityWorldStageType>>();
        public WorldStageTypeForestInfoParser(IEnumerable<WorldStageTypeForestInfo> rows) {
            configs=new Dictionary<MapEntityWorldStageType,WorldStageTypeForestInfo>();
            foreach(var row in rows)configs.Add(row.WorldStageType,row); PostParse();
        }
    ''' + original_method(forest, 'public override void PostParse(').replace('public override', 'private').replace('((ParserBase)this).PostParse();', '')
        + '\n' + original_method(forest, 'public HashSet<MapEntityWorldStageType> GetWorldstageTypeChildren(') + '\n}')
    parts.append('}')
    generated = '\n'.join(parts) + '\n'
    if any(word in generated for word in ('Parsers.', 'Luban', 'MessagePack', 'MySerializable', 'GetAchievementDataKey')):
        raise ValueError('Unbound original task infrastructure')
    constructors = Constructors(root); tables = {}
    with Apk(source.version, reuse_current_cache=True) as apk:
        assets=read_asset_manifest(source.manifest_bytes('DefaultPackage',apk.archive))
        def table(name, kind):
            entry, = [row for row in assets if row['path'].casefold().endswith('/' + name + '.g.bytes')]
            obj = apk.asset(entry['bundle'], '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw))
            return constructors.table(raw, kind)
        treasures = table('treasure', 'TbTreasureInfo')
        forests = table('world_stage_type_forest', 'TbWorldStageTypeForestInfo')
    actual_kinds = {row['TreasureData']['_type'] for row in treasures if row['TreasureData'] is not None}
    if actual_kinds != set(KINDS):
        raise ValueError('Review added or removed original task counter kinds: ' + repr(actual_kinds))
    payload = dict(Manifest=source.version, Treasures=[dict(ClassId=row['ClassId'], Data=row['TreasureData']) for row in treasures], Forest=forests)
    for name, text in constructors.sources.items():
        if not text: continue
        path = constructors.source_root / (name + '.cs')
        if not path.is_file(): path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        consumed.append(path)
    consumed += [root/'common-source/Common/Player.cs', root/'common-source/Common/TreasureInfo.cs',
        root/'client-source/TreasureDummyPropProvider.cs', root/'common-source/MsgPlayerTreasureHitcoutUpdate.cs']
    inputs = source.verify_code_files(consumed)
    for path in (Path(__file__), ROOT/'scripts/official_tables.py', ROOT/'scripts/official_manifest.py', ROOT/'scripts/prepare_pet_score_chest_preview.py',
        ROOT/'unity/Assets/Game/Runtime/Offline/Progression/OfflineTreasureTaskCatalog.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/Progression/OfflineTreasureTaskCatalog.cs.meta',
        ROOT/'scripts/prepare_treasure_task_reference.py', ROOT/'scripts/fixtures/treasure_tasks_validation.cs',
        ROOT/'scripts/test_treasure_tasks.ps1'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs = {CODE: generated.encode(), DATA: (json.dumps(payload, ensure_ascii=False, indent=2)+'\n').encode()}
    for path in list(outputs):
        token = hashlib.md5(('zjcs:treasure-task-queries:' + path.relative_to(ROOT).as_posix()).encode()).hexdigest()
        outputs[Path(str(path)+'.meta')] = ('fileFormatVersion: 2\nguid: '+token+'\n'+('MonoImporter' if path.suffix=='.cs' else 'TextScriptImporter')+':\n  externalObjects: {}\n').encode()
    outputs[RECEIPT] = (json.dumps(dict(manifest=source.version, inputs=inputs, tables=tables,
        outputs={path.relative_to(ROOT).as_posix():sha(raw) for path,raw in outputs.items()},
        adaptations=['Original key ParamsKey, constructors, enum identities, sum order and cached/per-call key construction retained.',
            'Only the player and world-stage parser globals become explicit local dependencies. The original forest includes direct children, without recursively expanding grandchildren.',
            'Server push timing is separate from these read-only original queries; offline synchronization follows the confirmed full-history policy.']),ensure_ascii=False,indent=2)+'\n').encode()
    return outputs


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    outputs=build()
    for path,raw in outputs.items():
        if path.is_file() and path.read_bytes()==raw: continue
        if args.check: raise ValueError('Original treasure task query output differs: '+str(path))
        if path!=RECEIPT and path.exists() and sha(path.read_bytes())!=prior.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve another task query edit: '+str(path))
    if not args.check:
        for path,raw in outputs.items(): path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    print('TREASURE_TASK_QUERIES_SOURCE_VERIFIED')
