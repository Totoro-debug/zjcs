"""Preserve every original item-source agent for current treasures and fragments, with proved exclusions."""
import argparse
import hashlib
import json
import re
import os
import tempfile
from pathlib import Path
from item_source_analysis import possible_random_items
from official_apk import Apk
from official_manifest import read_asset_manifest
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_pet_item_detail_native import enum_names
from prepare_pet_score_chest_preview import original_method
from npc_travel_language import language

TABLES = ('item','game_settings','item_source','quick_buy','item_merge','cooking','treasure','treasure_gacha',
    'gacha','chest','stage','reward_rule','random_reward','profession_base','item_map_location','map_region',
    'arena_season_limited_treasure','trading_post_item','navigate','conditions')
DATA = ROOT/'unity/Assets/Game/Resources/Treasure/treasure-item-sources.json'
RECEIPT = ROOT/'assets/reference/treasure-item-sources-source-manifest.json'
RULES = ROOT/'unity/Assets/Game/Runtime/Official/ItemSources'


def sha(raw): return hashlib.sha256(raw).hexdigest()


def write_output(path,raw):
    if path.exists() and path.read_bytes()==raw:return
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix=path.name+'.',delete=False) as stream:
        temporary=Path(stream.name);stream.write(raw)
    try:os.replace(temporary,path)
    finally:temporary.unlink(missing_ok=True)


def selected_sources(t, code):
    items={row['ClassId']:row for row in t['item']}
    treasures={row['ClassId']:row for row in t['treasure']}
    by_piece={row['TreasurePieceId']:row['ClassId'] for row in t['treasure']}
    wanted=set(treasures)|set(by_piece)
    settings=t['game_settings']
    types=enum_names(code/'common-source/Common/ItemType.cs')
    source_types=enum_names(code/'common-source/Common/ItemSourceType.cs');source_ids={v:k for k,v in source_types.items()}
    achievement=enum_names(code/'common-source/Common/AchievementType.cs')
    random_type=next(k for k,v in types.items() if v=='RandomReward')
    selected_types={items[key]['ItemType'] for key in wanted}
    selected_skill_types=set(map(int,settings['SkillTypes']))|set(settings['SkillPieceTypes'])
    excluded={
        'ItemSourceQuickBuyAgent':{row['ItemId'] for row in t['quick_buy']}&wanted,
        'ItemSourceItemMergeAgent':{row['ProductId'] for row in t['item_merge']}&wanted,
        'ItemSourceCookingAgent':{row['Id'] for row in t['cooking']}&wanted,
        'ItemSourceGachaAgent':selected_types&selected_skill_types,
        'ItemSourceNationShopAgent':selected_types&set(settings['NationShopItemSourceAttentionItemType']),
        'ItemSourceMapResourceAgent':{row['ItemId'] for row in t['item_map_location']}&wanted,
        'ItemSourceTradingPostAgent':{row['ClassId'] for row in t['trading_post_item'] if row['ShowItemSource']}&wanted,
    }
    reward_rows={}
    for row in t['reward_rule']: reward_rows.setdefault(row['Id'],[]).append(row)
    random_rows={row['Id']:row for row in t['random_reward']}
    stage_rewards={rule for row in t['stage'] if (row['Repeat']==-1 or row['Reset']!=0) and row['UserStart'] for rule in row['Awards'] or []}
    stage_possible=set()
    for rule_id in stage_rewards:
        for row in reward_rows[rule_id]:
            for item_id in row['IdList'] or []:
                if items[item_id]['ItemType']==random_type: stage_possible.update(possible_random_items(random_rows[item_id],t))
                else: stage_possible.add(item_id)
    stage_possible.update(item-2000 for item in list(stage_possible) if items[item]['ItemType'] in settings['SkillPieceTypes'])
    excluded['ItemSourceStageAgent']=stage_possible&wanted
    if any(excluded.values()):
        raise ValueError('Migrate newly applicable original source agents: '+repr({k:sorted(v) for k,v in excluded.items() if v}))
    # All retained outputs follow original Register/BindAgent order. Do not deduplicate records.
    agents={name:[] for name in ('ItemSourceQuickBuyAgent','ItemSourceConfigAgent','ItemSourceItemMergeAgent',
        'ItemSourceCookingAgent','ItemSourceGachaAgent','ItemSourceChestGachaAgent','ItemSourceStageAgent',
        'ItemSourceNationShopAgent','ItemSourceMapResourceAgent','ItemSourceWorldExploreTreasureAgent',
        'ItemSourcePetGachaAgent','ItemSourceLegionAgent','ItemSourceTradingPostAgent','ItemSourceArenaSeasonLimitedTreasureAgent')}
    register=original_method((code/'common-source/Common/ItemSourceDataManager.cs').read_text('utf-8-sig'),'private void Register(')
    order=re.findall(r'BindAgent\(new (\w+)\(\)\)|BindAgent\((mDefaultAgent)\)',register)
    actual=[kind or 'ItemSourceConfigAgent' for kind,_ in order]
    if actual!=list(agents) or register.index('foreach (int ignoreItemId in IgnoreItemIds)')<register.index('BindAgent(new ItemSourceNationShopAgent())'):
        raise ValueError('Review original agent registration order and ignore boundary')
    def add(agent,item,kind,**parameters):
        if item in wanted: agents[agent].append(dict(ItemId=item,Type=source_ids[kind],**parameters))
    for row in t['item_source']:
        if row['Id'] in wanted:
            add('ItemSourceConfigAgent',row['Id'],source_types[row['ItemSourceType']],Parameter=row['Param'],BlockCondition=row['BlockCondition'])
    gacha_items={item for series in t['treasure_gacha'] for item in series['ChestGachaItems']}
    for row in t['item']:
        item=row['ClassId'];base=by_piece.get(item,item)
        if item in wanted and base in gacha_items: add('ItemSourceChestGachaAgent',item,'PreciousChestGacha')
    element_count=next(k for k,v in achievement.items() if v=='OpenElementChestCount')
    chests={row['ClassId']:row for row in t['chest']}
    consumed_rules=[];consumed_random=[]
    for gacha in t['gacha']:
        if gacha['CountAchievementType']!=element_count: continue
        rule_id=chests[gacha['ChestId']]['RewardRules'][0];rules=reward_rows[rule_id]
        if len(rules)!=1: raise ValueError('Port original conditional reward selection for element source generation')
        rule=rules[0]
        if rule['Condition'] is not None or rule['Order']!=-1 or rule['LevelCountId'] or rule['SubRankCountId']:
            raise ValueError('Review original source preview reward context')
        if len(rule['IdList'])!=len(rule['WeightList']) or not any(w>0 for w in rule['WeightList']):
            raise ValueError('Review original element source weight branches')
        consumed_rules.append(rule)
        for item_id,weight in zip(rule['IdList'],rule['WeightList']):
            if weight<=0: continue
            if items[item_id]['ItemType']!=random_type:
                add('ItemSourceChestGachaAgent',item_id,'ElementChestGacha',Element=items[item_id]['ElementType']);continue
            package=random_rows[item_id];selector=package['RandomItemRangeSelector']
            if not selector or selector['_type']!='RandomItemRangeTreasureGachaSelector':
                raise ValueError('Migrate added original element-source random range')
            consumed_random.append(package)
            # Original preview passes a null DataHub. IsNeedMet therefore never filters a series here.
            candidates={}
            for series in t['treasure_gacha']:
                if selector['MapClassId']!=-1 and series['MapClassId']!=selector['MapClassId']:continue
                for treasure in series['ChestGachaItems']:
                    key=treasures[treasure]['TreasurePieceId'] if selector['IsPiece'] else treasure
                    info=items.get(key)
                    if info and info['Quality']==selector['Quality'] and (not selector['ElementTypes'] or info['ElementType'] in selector['ElementTypes']): candidates.setdefault(key,info)
            if not candidates: raise ValueError('Port original fallback-series branch before changing element source inputs')
            for key,info in candidates.items():add('ItemSourceChestGachaAgent',key,'ElementChestGacha',Element=info['ElementType'])
    drops={}
    for row in t['map_region']:
        for item in row['DropItems'] or []: drops[item]=row
    for row in t['treasure']:
        if row['ClassId'] in drops:
            region=drops[row['ClassId']]
            add('ItemSourceWorldExploreTreasureAgent',row['ClassId'],'WorldExploreTreasure')
    slot_names=enum_names(code/'common-source/Common/ArenaSeasonAwardSlot.cs')
    if slot_names.get(0)!='LimitedTreasurePiece':raise ValueError('Review original limited arena slot identity')
    seen=set()
    for row in t['arena_season_limited_treasure']:
        piece=row['SlotItemIds'].get(0,row['SlotItemIds'].get('0',0))
        if piece>0:
            for item in (piece,by_piece.get(piece,0)):
                if item>0 and item not in seen:
                    seen.add(item);add('ItemSourceArenaSeasonLimitedTreasureAgent',item,'ArenaSeasonLimitedTreasure')
    result={item:[] for item in wanted}
    ignored=set(settings['IgnoreSourceItemIdList'])
    for name,rows in agents.items():
        for row in rows:result[row['ItemId']].append(row)
        if name=='ItemSourceNationShopAgent':
            for item in ignored&wanted:result[item]=[]
    navigate_keys={'ArenaPanel'}
    for rows in result.values():
        for row in rows:
            if source_types[row['Type']]=='Navigate':
                parameters=json.loads(row['Parameter'].replace("'",'"'))
                if 'NavigateKey' in parameters:navigate_keys.add(parameters['NavigateKey'])
    navigate_rows=[row for row in t['navigate'] if row['NavigateKey'] in navigate_keys]
    if {row['NavigateKey'] for row in navigate_rows}!=navigate_keys:
        raise ValueError('Migrate missing original item-source navigation keys')
    condition_rows={row['ClassId']:row for row in t['conditions']}
    condition_ids=set();pending=[key for row in t['treasure_gacha'] for key in row['Condition'].get('Ids',[]) or []]
    while pending:
        key=pending.pop()
        if key in condition_ids:continue
        condition_ids.add(key)
        pending.extend(condition_rows[key]['Condition'].get('Ids',[]) or [])
    return dict(Items=[dict(ItemId=item,Sources=result[item]) for item in sorted(wanted)],
        AgentRows=agents,IgnoreItemIds=sorted(ignored&wanted),
        Regions=[row for row in t['map_region'] if set(row['DropItems'] or [])&wanted],
        Gachas=t['treasure_gacha'],Arena=t['arena_season_limited_treasure'],
        SourceSettings=dict(ChestGachaItemId=settings['ChestGachaItemId']),NavigateRows=navigate_rows,
        GachaConditions=[row for row in t['conditions'] if row['ClassId'] in condition_ids],
        TreasurePairs=[dict(ClassId=row['ClassId'],TreasurePieceId=row['TreasurePieceId']) for row in t['treasure']]),dict(
            excluded_agents={name:dict(selected_matches=sorted(values)) for name,values in excluded.items()},
            element_rules=consumed_rules,element_packages=consumed_random)


def build(reference_work=None):
    source=OfficialSource();code=source.prepared_path/'official-code';constructors=Constructors(code)
    native_enum=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/ItemSourceType.cs'
    original_enum=original_method((code/'common-source/Common/ItemSourceType.cs').read_text('utf-8-sig'),'public enum ItemSourceType')
    ui_enum=original_method(native_enum.read_text('utf-8-sig'),'public enum ItemSourceType')
    if re.sub(r'\s+','',original_enum)!=re.sub(r'\s+','',ui_enum):raise ValueError('Native item-source identities differ from the current original enum')
    mapping={name.rsplit('/',1)[-1]:kind for kind,name in re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)',constructors.source('Tables'))}
    tables={};proofs={}
    with Apk(source.version,reuse_current_cache=True) as apk:
        assets=read_asset_manifest(source.manifest_bytes('DefaultPackage',apk.archive))
        for name in TABLES:
            entry,=[row for row in assets if row['path'].casefold().endswith('/'+name+'.g.bytes')]
            obj=apk.asset(entry['bundle'],'/'+name+'.g.bytes');raw=obj.read().m_Script.encode('utf8','surrogateescape')
            tables[name]=constructors.table(raw,mapping[name]);proofs[name]=dict(source=apk.provenance(obj),payload_sha256=sha(raw))
    data,analysis=selected_sources(tables,code);data['Manifest']=source.version
    source_types=enum_names(code/'common-source/Common/ItemSourceType.cs')
    keys={'ItemSourceType.'+source_types[row['Type']] for item in data['Items'] for row in item['Sources']}
    keys.update({'ui_item_source_arena_season_limited','ui_item_source_activity_limit'})
    keys.update('ItemInfoDialog.Limit.'+name for name in ('SourceNotExist','WorldExploreTreasure','ChestGacha','ArenaSeasonLimitedTreasure','ArenaFunctionLimit'))
    region_keys={f'region_{row["ClassId"]}_{row["Region"]}' for row in data['Regions']}
    season_keys={f'astrological_season_{row["SeasonInterval"]}_name' for row in data['Arena']
        if row['SlotItemIds'].get(0,row['SlotItemIds'].get('0',0))>0}
    texts,text_sources=language(keys|region_keys|season_keys,source)
    required={'ItemSourceType.PreciousChestGacha','ItemSourceType.ElementChestGacha','ItemSourceType.WorldExploreTreasure',
        'ui_item_source_arena_season_limited','ui_item_source_activity_limit'}|region_keys|season_keys
    if required-set(texts):raise ValueError('Original source descriptions are missing: '+repr(sorted(required-set(texts))))
    data['Texts']=texts
    if reference_work is not None:
        work=reference_work.resolve()
        if not work.is_relative_to(ROOT/'output/validation') or not (work/'.zjcs-validation.json').is_file():
            raise ValueError('Use an owned source validation directory')
        raw=(json.dumps(dict(manifest=source.version,tables=tables,proofs=proofs),ensure_ascii=False,separators=(',',':'))+'\n').encode()
        (work/'treasure-source-raw-tables.json').write_bytes(raw)
    consumed=[]
    for name,text in constructors.sources.items():
        if not text:continue
        path=code/'common-source/Common'/(name+'.cs')
        if not path.is_file():path=code/'common-source/Common.LubanGen'/(name+'.cs')
        consumed.append(path)
    for name in list(data['AgentRows'])+['ItemSourceDataManager','ItemSourceType','ItemSourceData','ItemSourceBlockData',
        'RewardRuleInfoParser','RandomRewardInfoParser','RandomItemRangeTreasureGachaSelector',
        'RandomItemRangeProfessionSkillSelector','TreasureGachaInfoParser','MapRegionInfoParser','Formula','ArenaSeasonAwardSlot','LanguageUtils']:
        path=code/'common-source/Common'/(name+'.cs')
        if not path.is_file():path=code/'common-source'/(name+'.cs')
        consumed.append(path)
    inputs=source.verify_code_files(consumed)
    inputs.update(text_sources)
    for path in (Path(__file__),ROOT/'scripts/item_source_analysis.py',ROOT/'scripts/official_tables.py',ROOT/'scripts/official_manifest.py',
        ROOT/'scripts/prepare_treasure_item_source_reference.py',ROOT/'scripts/fixtures/treasure_item_source_reference_ports.cs',
        ROOT/'scripts/fixtures/treasure_item_sources_validation.cs',ROOT/'scripts/test_treasure_item_sources.ps1',native_enum,
        ROOT/'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceCatalog.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceCatalog.cs.meta',
        ROOT/'unity/Assets/Game/Runtime/Offline/Progression/Zjcs.Offline.Progression.asmdef'):
        inputs[path.relative_to(ROOT).as_posix()]=sha(path.read_bytes())
    raw=(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    guid=hashlib.md5(b'zjcs:treasure-item-sources').hexdigest()
    meta=('fileFormatVersion: 2\nguid: '+guid+'\nTextScriptImporter:\n  externalObjects: {}\n').encode()
    outputs={DATA:raw,Path(str(DATA)+'.meta'):meta}
    enum=(code/'common-source/Common/ItemSourceType.cs').read_text('utf-8-sig')
    enum=enum.replace('namespace Common;', 'namespace Zjcs.Official.ItemSources\n{')+'\n}\n'
    outputs[RULES/'ItemSourceType.cs']=enum.encode()
    outputs[RULES/'Zjcs.Official.ItemSources.asmdef']=(json.dumps(dict(name='Zjcs.Official.ItemSources',references=[],autoReferenced=False,noEngineReferences=True),indent=2)+'\n').encode()
    for path in list(outputs):
        if path.parent!=RULES:continue
        guid=hashlib.md5(('zjcs:item-source-rules:'+path.name).encode()).hexdigest()
        importer='MonoImporter' if path.suffix=='.cs' else 'AssemblyDefinitionImporter'
        outputs[Path(str(path)+'.meta')]=('fileFormatVersion: 2\nguid: '+guid+'\n'+importer+':\n  externalObjects: {}\n').encode()
    outputs[Path(str(RULES)+'.meta')]=('fileFormatVersion: 2\nguid: '+hashlib.md5(b'zjcs:item-source-rules:folder').hexdigest()+'\nfolderAsset: yes\nDefaultImporter:\n  externalObjects: {}\n').encode()
    outputs[RECEIPT]=(json.dumps(dict(manifest=source.version,inputs=inputs,tables=proofs,analysis=analysis,
        outputs={p.relative_to(ROOT).as_posix():sha(v) for p,v in outputs.items()},
        scope='Complete original source rows for current treasure and fragment IDs; native handler limits, descriptions and navigation are a separate runtime boundary. Conservative bounds only prove excluded agents cannot emit selected IDs; retained element preview uses the original null-player selector.'),ensure_ascii=False,indent=2)+'\n').encode()
    return outputs


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--check',action='store_true');parser.add_argument('--reference-work',type=Path)
    args=parser.parse_args();outputs=build(args.reference_work)
    prior=json.loads(RECEIPT.read_bytes()) if RECEIPT.exists() else {}
    for path,raw in outputs.items():
        if path.exists() and path.read_bytes()==raw:continue
        if args.check:raise ValueError('Original treasure item source changed: '+str(path))
        if path!=RECEIPT and path.exists() and sha(path.read_bytes())!=prior.get('outputs',{}).get(path.relative_to(ROOT).as_posix()):
            raise ValueError('Preserve another item-source edit: '+str(path))
    if not args.check:
        for path,raw in outputs.items():write_output(path,raw)
    print('TREASURE_ITEM_SOURCES_VERIFIED')
