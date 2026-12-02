"""Port original source availability and arena reward-season cache without inventing server state."""
import argparse
import hashlib
import json
import re
from pathlib import Path
from official_source import ROOT,OfficialSource
from prepare_pet_score_chest_preview import original_method
from prepare_treasure_properties import logs
from prepare_treasure_item_sources import write_output

DEST=ROOT/'unity/Assets/Game/Runtime/Official/ItemSources'
RECEIPT=ROOT/'assets/reference/treasure-source-rules-source-manifest.json'
HANDLERS=('ItemSourceChestGachaHandler','ItemSourcePreciousChestGachaHandler','ItemSourceElementChestGachaHandler',
    'ItemSourceWorldExploreTreasureHandler','ItemSourceArenaSeasonLimitedTreasureHandler','ItemSourceNavigateHandler')


def build():
    source=OfficialSource();root=source.prepared_path/'official-code';consumed=[]
    def read(name):
        path=root/'common-source/Common'/(name+'.cs');consumed.append(path);return path.read_text('utf-8-sig')
    outputs={}
    for name in ('ItemSourceLimitCode','ArenaSeasonAwardSlot'):
        body=original_method(read(name),'public enum '+name)
        outputs[DEST/(name+'.cs')]=('namespace Zjcs.Official.ItemSources {\n'+body+'\n}\n').encode()
    for name in ('ItemSourceData','ItemSourceBlockData','ItemSourceHandler')+HANDLERS:
        raw=read(name);body=re.sub(r'(?m)^using [^\n]+\n','',raw).replace('namespace Common;','')
        # Chest source's decompiler also reuses enabled as its real return temporary.
        # Preserve that variable while replacing only the logger infrastructure.
        result_temp=bool(re.search(r'\benabled\s*=|return enabled;',body))
        if result_temp:body=body.replace('bool enabled;','bool sourceResult;')
        body=logs(body,'Tables')
        if result_temp:body=re.sub(r'\benabled\b','sourceResult',body)
        body=body.replace('Player player','IItemSourcePlayer player').replace('ICondition blockCondition','IItemSourceCondition blockCondition')
        body=body.replace('public ICondition BlockCondition','public IItemSourceCondition BlockCondition')
        body=body.replace(' : IItemSourceHandler','')
        body=body.replace('Parsers.GameSettings.ChestGachaItemId','Tables.ChestGachaItemId')
        body=body.replace('FurnitureInfo furnitureInfo = Parsers.Instance.FurnitureInfoParser.Get(', 'ItemSourceFurnitureInfo furnitureInfo = Tables.GetFurniture(')
        body=body.replace('TreasureGachaInfoParser treasureGachaInfoParser = Parsers.Instance.TreasureGachaInfoParser;', 'IItemSourceGachaTable treasureGachaInfoParser = Tables.Gachas;')
        body=body.replace('treasureGachaInfoParser.Get(item).Condition.IsMet(player)', 'treasureGachaInfoParser.IsConditionMet(item, player)')
        body=body.replace('MapRegionInfo infoByDropItemId = Parsers.Instance.MapRegionInfoParser.GetInfoByDropItemId(', 'ItemSourceRegionInfo infoByDropItemId = Tables.GetRegionByDropItemId(')
        body=body.replace('ArenaSeasonLimitedTreasureInfoParser arenaSeasonLimitedTreasureInfoParser = Parsers.Instance.ArenaSeasonLimitedTreasureInfoParser;', 'ArenaSeasonLimitedTreasureInfoParser arenaSeasonLimitedTreasureInfoParser = Tables.Arena;')
        body=body.replace('player.IsFunctionLimit(FunctionType.Arena)','player.IsArenaFunctionLimited')
        if name=='ItemSourceHandler':
            at=body.index('{')+1
            body=body[:at]+'''\n        protected readonly IItemSourceTables Tables;
        protected ItemSourceHandler(IItemSourceTables tables) { Tables=tables??throw new ArgumentNullException(nameof(tables)); }
'''+body[at:]
        elif name in HANDLERS:
            at=body.index('{')+1
            body=body[:at]+'\n        public '+name+'(IItemSourceTables tables):base(tables){}\n'+body[at:]
        if any(token in body for token in ('Parsers.','FunctionType.','GLogger','Log.Error','IItemSourceHandler')) or re.search(r'\bPlayer player',body):
            raise ValueError('Unbound original source rule: '+name)
        outputs[DEST/(name+'.cs')]=('using System; using System.Collections.Generic;\nnamespace Zjcs.Official.ItemSources {\n'+body+'\n}\n').encode()
    raw=read('ArenaSeasonLimitedTreasureInfoParser')
    methods='\n'.join(original_method(raw,sig) for sig in (
        'public int GetSeasonInterval(', 'public int GetSlotItemId(', 'public ArenaSeasonLimitedTreasureInfo GetInfoBySeasonId(',
        'public bool IsSeasonIntervalBound(', 'public bool TryGetDisplaySeasonInterval(', 'public bool IsArenaSeasonBound(',
        'private void BuildCache(', 'private void AddCacheEntry('))
    methods=logs(methods,'this').replace('TreasureInfo[] all = ((ParserBase)this).ConfigManager.GetParser<TreasureInfoParser>().GetAll();',
        'ItemSourceTreasureInfo[] all = treasures;').replace('foreach (TreasureInfo treasureInfo in all)','foreach (ItemSourceTreasureInfo treasureInfo in all)')
    if any(token in methods for token in ('ParserBase','Parsers.','GLogger')):raise ValueError('Unbound original season cache')
    model='''using System; using System.Collections.Generic; using System.Linq;
namespace Zjcs.Official.ItemSources {
public sealed class ArenaSeasonLimitedTreasureInfoParser {
    private readonly Dictionary<int,ArenaSeasonLimitedTreasureInfo> configs;
    private readonly ItemSourceTreasureInfo[] treasures;
    private readonly Action<string> report;
    private readonly Dictionary<int,List<int>> mItemIdToSeasonIntervals = new Dictionary<int,List<int>>();
    private List<int> mSortedSeasonIntervals = new List<int>();
    public ArenaSeasonLimitedTreasureInfoParser(IEnumerable<ArenaSeasonLimitedTreasureInfo> rows,
        IEnumerable<ItemSourceTreasureInfo> treasures,Action<string> report) {
        configs=rows?.ToDictionary(row=>row.SeasonInterval,row=>new ArenaSeasonLimitedTreasureInfo {
            SeasonInterval=row.SeasonInterval, SlotItemIds=row.SlotItemIds==null?null:new Dictionary<ArenaSeasonAwardSlot,int>(row.SlotItemIds) });
        this.treasures=treasures?.Select(row=>new ItemSourceTreasureInfo {ClassId=row.ClassId,TreasurePieceId=row.TreasurePieceId}).ToArray()
            ??throw new ArgumentNullException(nameof(treasures));
        this.report=report??throw new ArgumentNullException(nameof(report));BuildCache();
    }
    private void ReportError(string method)=>report(method);
'''+methods+'\n}\n}\n'
    outputs[DEST/'ArenaSeasonLimitedTreasureInfoParser.cs']=model.encode()
    for path in list(outputs):
        guid=hashlib.md5(('zjcs:treasure-source-rules:'+path.name).encode()).hexdigest()
        outputs[Path(str(path)+'.meta')]=('fileFormatVersion: 2\nguid: '+guid+'\nMonoImporter:\n  externalObjects: {}\n').encode()
    inputs=source.verify_code_files(consumed)
    for path in (Path(__file__),ROOT/'scripts/prepare_treasure_properties.py',ROOT/'scripts/prepare_treasure_item_sources.py',
        DEST/'ItemSourceRulePorts.cs',DEST/'ItemSourceRulePorts.cs.meta',ROOT/'docs/travel-notes/arena.md',ROOT/'docs/character/inventory.md',
        ROOT/'scripts/test_treasure_source_rules.ps1',ROOT/'scripts/prepare_treasure_source_rule_reference.py',
        ROOT/'scripts/fixtures/treasure_source_rule_reference_ports.cs',ROOT/'scripts/fixtures/treasure_source_rules_validation.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/Progression/OfflineArenaRewardSeason.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/Progression/OfflineArenaRewardSeason.cs.meta'):
        inputs[path.relative_to(ROOT).as_posix()]=hashlib.sha256(path.read_bytes()).hexdigest()
    outputs[RECEIPT]=(json.dumps(dict(manifest=source.version,inputs=inputs,
        outputs={p.relative_to(ROOT).as_posix():hashlib.sha256(raw).hexdigest() for p,raw in outputs.items()},
        adaptations=['Original source-type branches, condition call order, limit codes, block-condition hiding and arena interval/cache methods retained.',
            'Explicit table/player interfaces replace globals; existing log-format adaptation reports original method identity.',
            'Arena reward-season identity is supplied by the confirmed local-season-first/person-season-fallback owner; the original rule never chooses server or local time.']),ensure_ascii=False,indent=2)+'\n').encode()
    return outputs


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');args=parser.parse_args()
    outputs=build();prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path,raw in outputs.items():
        if path.exists() and path.read_bytes()==raw:continue
        if args.check:raise ValueError('Original source availability rule differs: '+str(path))
        if path!=RECEIPT and path.exists() and hashlib.sha256(path.read_bytes()).hexdigest()!=prior.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve another source-rule edit: '+str(path))
    if not args.check:
        for path,raw in outputs.items():
            write_output(path,raw)
    print('TREASURE_SOURCE_RULES_VERIFIED')
