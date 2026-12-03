"""Bind the current workbench map-source parser closure without approximating rewards."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from official_tables import Constructors
from prepare_treasure_item_sources import write_output
from prepare_pet_score_chest_preview import original_method
from npc_travel_language import language

DATA = ROOT / 'unity/Assets/Game/Resources/Treasure/workbench-map-sources.json'
RECEIPT = ROOT / 'assets/reference/workbench-map-sources-source-manifest.json'
TABLES = ('item', 'item_map_location', 'reward_rule', 'random_reward', 'map_world', 'map_region')


def map_queries(code):
    original = (code / 'common-source/Common/Player.cs').read_text('utf-8-sig')
    methods = '\n'.join(original_method(original, signature) for signature in (
        'public bool TryFindItemMapAndAreaInfo(', 'public bool TryGetMaxPublicArea(',
        'public bool CanGetItemFromMapLocation(', 'public MapRegionStatus GetMapRegionStatus('))
    methods = methods.replace('ItemMapLocationMapAreaData', 'ItemSourceMapAreaData').replace('ItemMapLocationData', 'ItemSourceMapLocationData')
    methods = re.sub(r'\bMapRegionStatus\b', 'ItemSourceMapRegionStatus', methods)
    methods = methods.replace('MapUtils.MapCompareToAndReturnOrder(', 'maps.MapCompareToAndReturnOrder(')
    methods = methods.replace('MapRegionInfoParser mapRegionInfoParser = Parsers.Instance.MapRegionInfoParser;', 'IItemSourceMapTables mapRegionInfoParser = maps;')
    methods = methods.replace('MapRegionInfo byArea', 'ItemSourceRegionInfo byArea')
    methods = methods.replace('this.IsFunctionLimit(FunctionType.Map,', 'player.IsFunctionLimit(ItemSourceFunctionType.Map,')
    return ('''using System;
using System.Collections.Generic;
namespace Zjcs.Official.ItemSources
{
    public sealed class ItemSourceMapQueries
    {
        readonly IItemSourceMapTables maps;
        readonly IItemSourceMapPlayer player;
        public ItemSourceMapQueries(IItemSourceMapTables maps, IItemSourceMapPlayer player)
        {
            this.maps = maps ?? throw new ArgumentNullException(nameof(maps));
            this.player = player ?? throw new ArgumentNullException(nameof(player));
        }
        bool IsMapAccessible(int map) => player.IsMapAccessible(map);
        bool TryGetMapRegionVisibilityList(int map, out List<ItemSourceMapRegionStatus> visibility)
            => player.TryGetMapRegionVisibilityList(map, out visibility);
        bool TryGetMapRegionStatusList(int map, out List<ItemSourceMapRegionStatus> visibility)
            => player.TryGetMapRegionVisibilityList(map, out visibility);
''' + methods + '\n    }\n}\n').encode()


def build(reference_work=None):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    parsers = {name.rsplit('/', 1)[-1]: kind for kind, name in
               re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    definition = ROOT / 'unity/Assets/Game/Resources/Treasure/workbench-item-details.json'
    definition_receipt = ROOT / 'assets/reference/workbench-item-details-source-manifest.json'
    previous = json.loads(definition_receipt.read_bytes())
    sha = lambda raw: hashlib.sha256(raw).hexdigest()
    if previous['outputs'].get(definition.relative_to(ROOT).as_posix()) != sha(definition.read_bytes()):
        raise ValueError('Verify the original workbench source projection before binding its parsers')
    selected = json.loads(definition.read_bytes())
    if selected['manifest'] != source.version:
        raise ValueError('Workbench source configuration does not use the selected current input')
    tables, proofs = {}, {}
    with Apk.current() as apk:
        assets = read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))
        for name in TABLES:
            entry, = [row for row in assets if row['path'].casefold().endswith('/' + name + '.g.bytes')]
            obj = apk.asset(entry['bundle'], '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, parsers[name])
            proofs[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=parsers[name])
    if reference_work:
        work = reference_work.resolve()
        if not work.is_relative_to(ROOT / 'output/validation') or not (work / '.zjcs-validation.json').is_file():
            raise ValueError('Use an owned reference directory')
        (work / 'map-source-reference-tables.json').write_text(json.dumps(dict(tables=tables, proofs=proofs), ensure_ascii=False), encoding='utf8', newline='\n')
    ids = {row['ClassId'] for row in selected['Items']}
    locations = [row for row in tables['item_map_location'] if row['ItemId'] in ids]
    if locations != selected['MapLocations']:
        raise ValueError('Original source area/rule order differs from the verified workbench projection')
    rule_ids = {rule for row in locations for rule in row['Data']['RuleIds']}
    rules = [row for row in tables['reward_rule'] if row['Id'] in rule_ids]
    # These are complete current rows, not a synthesized probability table. The
    # bounded runtime bridge must reject any future conditional branch closure.
    if len(rules) != len(rule_ids) or {row['Id'] for row in rules} != rule_ids or any(
            row['Order'] != -1 or row['Condition'] is not None for row in rules):
        raise ValueError('Bind original conditional reward selection before extending this closure')
    items = {row['ClassId']: row for row in tables['item']}
    reward_items = {item for row in rules for item in row['IdList']}
    package_ids = {item for item in reward_items if items[item]['ItemType'] == 110}
    packages = [row for row in tables['random_reward'] if row['Id'] in package_ids]
    if {row['Id'] for row in packages} != package_ids or any(
            row['RandomItemRangeSelector'] is not None or not row['IdList'] or
            len(row['WeightOfIdList']) not in (0, len(row['IdList'])) for row in packages):
        raise ValueError('Bind the original range-selector/type-filter package branch before extending this closure')
    reward_items.update(item for row in packages for item in row['IdList'])
    map_ids = {area['MapClassId'] for row in locations for area in row['Data']['AreaDatas']}
    # The initial main map is also queried by source navigation and profile tests.
    map_ids.add(10)
    maps = [row for row in tables['map_world'] if row['ClassId'] in map_ids]
    if {row['ClassId'] for row in maps} != map_ids:
        raise ValueError('Original source maps are absent from MapWorldInfo')
    for row in maps:
        condition = row['AccessibleCondition']
        if condition is not None and (condition['_type'] != 'MapWorldActivedCondition' or condition['MapClassId'] != row['ClassId']):
            raise ValueError('Bind this original map accessibility condition: ' + str(row['ClassId']))
    regions = [row for row in tables['map_region'] if row['ClassId'] in map_ids]
    for map_id in map_ids:
        values = [row['Region'] for row in regions if row['ClassId'] == map_id]
        if sorted(values) != list(range(len(values))) or not values:
            raise ValueError('Original region indices are not contiguous: ' + str(map_id))
    payload = dict(Manifest=source.version, VerifiedItemIds=sorted(ids), Locations=locations, Rewards=rules, Packages=packages,
        MapOrders=[dict(ClassId=row['ClassId'], Order=row['Order']) for row in tables['map_world']],
        Items=[dict(ClassId=row['ClassId'], ItemType=row['ItemType']) for row in tables['item'] if row['ClassId'] in reward_items],
        Maps=[{key: row[key] for key in ('ClassId', 'Order', 'AccessibleCondition', 'IsDefaultPublicMap')} for row in maps],
        Regions=[{key: row[key] for key in ('ClassId', 'Region', 'Order', 'Areas')} for row in regions])
    outputs = {DATA: (json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n').encode()}
    outputs[Path(str(DATA) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:workbench-map-sources').hexdigest()
                                          + '\nTextScriptImporter:\n  externalObjects: {}\n').encode()
    query_path = ROOT / 'unity/Assets/Game/Runtime/Official/ItemSources/ItemSourceMapQueries.cs'
    outputs[query_path] = map_queries(code)
    outputs[Path(str(query_path) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:item-source-map-queries').hexdigest()
                                               + '\nMonoImporter:\n  externalObjects: {}\n').encode()
    runtime = ROOT / 'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceMapTables.cs'
    outputs[Path(str(runtime) + '.meta')] = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:offline-item-source-map-tables').hexdigest()
                                           + '\nMonoImporter:\n  externalObjects: {}\n').encode()
    consumed = [code / ('common-source/Common/' + name + '.cs') for name in
        ('Player', 'MapWorldActivedCondition', 'MapWorldInfo', 'MapRegionInfoParser', 'ItemMapLocationInfoParser',
         'RewardRuleInfoParser', 'RandomRewardInfoParser', 'ItemType')]
    consumed.append(code / 'common-source/MapUtils.cs')
    consumed.append(code / 'client-source/ItemIcon.cs')
    for name, text in constructors.sources.items():
        if text:
            path = constructors.source_root / (name + '.cs')
            consumed.append(path if path.is_file() else constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs'))
    inputs = source.verify_code_files(consumed)
    original_texts, language_inputs = language({'ui_ItemIcon_centerHint_canGet'}, source)
    inputs.update(language_inputs)
    for path in (Path(__file__), definition, definition_receipt, ROOT / 'scripts/official_tables.py',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceMapTables.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/ItemSources/ItemSourceOrdinaryPorts.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Official/ItemSources/ItemSourceRulePorts.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineSceneItemIconContext.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.ItemSourceMaps.cs',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/HomeFeatureRuntime.ItemSourceMaps.cs.meta',
                 ROOT / 'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.NativeTreasure.cs',
                 ROOT / 'assets/reference/home-rules-current-source-manifest.json',
                 ROOT / 'scripts/prepare_item_source_map_reference.py',
                 ROOT / 'scripts/fixtures/item_source_map_reference_ports.cs',
                 ROOT / 'scripts/fixtures/home_workbench_map_hint_validation.cs',
                 ROOT / 'scripts/fixtures/home_ordinary_item_detail_validation.cs',
                 ROOT / 'scripts/test_treasure_detail_native.ps1',
                 ROOT / 'scripts/home_native_cache_verification.py',
                 ROOT / 'docs/city-and-home/functions/relics/materials-and-gifts.md',
                 ROOT / 'scripts/fixtures/item_source_map_runtime_validation.cs',
                 ROOT / 'scripts/test_item_source_map_runtime.ps1'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    outputs[RECEIPT] = (json.dumps(dict(manifest=source.version, inputs=inputs, tables=proofs, original_texts=original_texts,
        outputs={path.relative_to(ROOT).as_posix(): sha(raw) for path, raw in outputs.items()},
        scope='Complete map locations and current parser dependency closure for ordinary workbench source queries. '
              'Live state reads the profile maps and goddess activations without changing exploration progress or saves. '
              'The actual workbench icon uses the same complete source records and live original map eligibility for its native available-source hint. '
              'Original native source rows, map navigation and collection gameplay remain separate integration requirements.'), ensure_ascii=False, indent=2) + '\n').encode()
    return outputs


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--reference-work', type=Path)
    args = parser.parse_args()
    outputs = build(args.reference_work)
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.exists() else {}
    for path, raw in outputs.items():
        if args.check:
            if not path.is_file() or path.read_bytes() != raw:
                raise ValueError('Original workbench map source differs: ' + str(path))
        else:
            if path != RECEIPT and path.is_file() and path.read_bytes() != raw and hashlib.sha256(path.read_bytes()).hexdigest() != previous.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another map source edit: ' + str(path))
            write_output(path, raw)
    print('WORKBENCH_MAP_SOURCES_VERIFIED')
