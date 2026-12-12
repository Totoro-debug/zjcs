"""Extract every source used by the fixed delegate CanGetItems conditions."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re

import msgpack
from official_apk import Apk, ROOT
from official_tables import Constructors
from official_manifest import read_asset_manifest
from official_ec_codec import Formats
from official_map_codec import unpack, entities
from prepare_home_income_item_details import encode, write_generated

OUTPUT = ROOT / 'unity/Assets/Game/Resources/Home/home-delegate-task-sources.json'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-sources-source-manifest.json'
TABLES = {'item_source', 'item_map_location', 'item_merge', 'quick_buy', 'cooking', 'game_settings',
          'treasure', 'gacha', 'chest', 'random_reward', 'arena_season_limited_treasure',
          'trading_post_item', 'shop', 'shop_goods', 'shop_level_group', 'treasure_gacha'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(rows, key):
    result = {}
    for row in rows:
        value = row[key]
        if value in result:
            raise ValueError('Duplicate original source identity: ' + str(value))
        result[value] = row
    return result


def read_verified(receipt_path):
    receipt = json.loads(receipt_path.read_bytes())
    if receipt['manifest'] != current_version():
        raise ValueError('Review the fixed delegate source input: ' + str(receipt_path))
    path = ROOT / receipt['output']['path']
    raw = path.read_bytes()
    if sha(raw) != receipt['output']['sha256']:
        raise ValueError('Verified delegate source input differs: ' + str(path))
    return json.loads(raw), {receipt_path.relative_to(ROOT).as_posix(): sha(receipt_path.read_bytes()),
                             path.relative_to(ROOT).as_posix(): sha(raw)}


def enum_value(code, name, key):
    path = code / 'common-source/Common' / (name + '.cs')
    text = re.sub(r'//[^\n]*|/\*.*?\*/', '', path.read_text('utf-8-sig'), flags=re.S)
    body = text.split('{', 1)[1].rsplit('}', 1)[0]
    value = -1
    for entry in body.split(','):
        entry = entry.strip()
        if not entry:
            continue
        match = re.fullmatch(r'(\w+)(?:\s*=\s*(-?(?:0x[\da-fA-F]+|\d+)))?', entry)
        if match is None:
            raise ValueError('Review original enum expression before ' + name + '.' + key)
        value = int(match[2], 0) if match[2] is not None else value + 1
        if match[1] == key:
            return value
    raise ValueError('Original enum member is absent: ' + name + '.' + key)


def merchant_items(group_id, levels, shops, goods):
    result = set()
    for level in levels:
        if level['Id'] != group_id:
            continue
        shop = shops.get(level['ShopId'])
        if shop is not None:
            result.update(goods[identity]['ItemId'] for identity in shop['FixedGoodsList'] if identity in goods)
    return result


def merchant_sources(apk, manifest, tables, task, targets, proofs, formats, code):
    row, = [row for row in manifest if row['path'].casefold().endswith('/world_stage_tag_map_info.g.bytes')]
    obj = dict(apk.container(row['bundle']))[row['path']].deref()
    raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
    tags = unpack(raw)
    if not isinstance(tags, list) or len(tags) != 1 or not isinstance(tags[0], dict):
        raise ValueError('Review the WorldStageTagMapInfo formatter')
    source_rows = tags[0]['\u56fd\u5ea6\u5546\u4eba']
    if any(not isinstance(value, list) or len(value) != 4 for value in source_rows):
        raise ValueError('Review the four original merchant tag fields')
    proofs['world_stage_tag_map_info'] = dict(source=apk.provenance(obj), payload_sha256=sha(raw))
    needed = {value[3] for value in source_rows}
    templates = {}
    for path, pointer in apk.container('defaultpackage_assets_config_ec.bundle'):
        name = path.rsplit('/', 1)[-1]
        if not name.startswith(('World', 'ActionWorld', 'ActionCommon')):
            continue
        obj = pointer.deref()
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        legacy = False
        try:
            records = unpack(raw)[0]
        except (ValueError, TypeError):
            records = unpack(raw[2:])[0]
            legacy = True
        consumed = False
        for parent, identity, components in records:
            if parent or identity not in needed:
                continue
            if identity in templates and legacy and not templates[identity][1]:
                continue
            matches = [(typ, blob) for typ, blob in components if typ == 'Common.EntityExtraDataComponent']
            if len(matches) != 1:
                raise ValueError('Bind the merchant original extra-data component: ' + str(identity))
            templates[identity] = (formats.component(*matches[0]), legacy)
            consumed = True
        if consumed:
            proofs[path] = dict(source=apk.provenance(obj), payload_sha256=sha(raw))
    if needed - templates.keys():
        raise ValueError('Original merchant prefab dependencies are unbound: ' + str(needed - templates.keys()))
    key = enum_value(code, 'EntityExtraDataType', 'ShopLevelGroupId')
    groups = {}
    for identity, (component, _) in templates.items():
        group = -1
        for value in component['IntDataList']:
            if value['Key'] == key:
                group = value['Value']
        groups[identity] = group
    shops = unique(tables['shop'], 'Id')
    goods = unique(tables['shop_goods'], 'Id')
    maps = unique(task['worldMaps'], 'ClassId')
    output = {identity: [] for identity in targets}
    membership = []
    for map_id, region, lo_id, entity_id in source_rows:
        if maps[map_id]['GmOnly']:
            continue
        # Verify the region used by the original source handler against the
        # actual map placement rather than infer it from the merchant name.
        placement_row, = [r for r in manifest if r['path'].casefold().endswith('/mapinfowrap_' + str(map_id) + '.g.bytes')]
        obj = dict(apk.container(placement_row['bundle']))[placement_row['path']].deref()
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        placement = entities(raw)
        original, = [r for r in placement['entities'] if r['id'] == lo_id]
        if placement['id'] != map_id or original['region'] != region or original['entity'] != entity_id:
            raise ValueError('Merchant tag and original placement disagree')
        proofs[placement_row['path']] = dict(source=apk.provenance(obj), payload_sha256=sha(raw))
        group_id = groups[entity_id]
        if group_id == -1:
            continue
        available = merchant_items(group_id, tables['shop_level_group'], shops, goods)
        membership.append(dict(MapClassId=map_id, LoEntityId=lo_id, EntityClassId=entity_id, ShopLevelGroupId=group_id, TargetItemIds=sorted(targets & available)))
        for identity in targets & available:
            output[identity].append(dict(MapClassId=map_id, Region=region, LoEntityId=lo_id,
                                         EntityClassId=entity_id, ShopLevelGroupId=group_id))
    for values in output.values():
        values.sort(key=lambda row: (maps[row['MapClassId']]['Order'], row['LoEntityId']))
    return output, membership


def build():
    task, inputs = read_verified(ROOT / 'assets/reference/home-delegate-task-data-source-manifest.json')
    home, home_inputs = read_verified(ROOT / 'assets/reference/home-rules-current-source-manifest.json')
    inputs.update(home_inputs)
    home = home['tables']
    targets = {identity for row in task['conditions'] if row['Condition']['_type'] == 'CanGetItemsCondition'
               for identity in row['Condition']['ClassIds']}
    items = unique(home['item'], 'ClassId')
    target_types = {items[identity]['ItemType'] for identity in targets}
    if target_types - {108, 324}:
        raise ValueError('Review newly selected delegate material types')
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Review sources before changing the fixed official input')
        code = apk.source.prepared_path / 'official-code'
        c = Constructors(code)
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
            r'new (Tb\w+)\(loader\("([^"]+)"\)\)', c.source('Tables'))}
        manifest = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        selected = {}
        for name in TABLES:
            rows = [row for row in manifest if row['path'].casefold().endswith('/' + name + '.g.bytes')]
            if len(rows) != 1:
                raise ValueError('Original delegate source table absent or ambiguous: ' + name)
            selected[name] = rows[0]
        tables, proofs = {}, {}
        for bundle in sorted({row['bundle'] for row in selected.values()}):
            objects = {path.casefold(): obj for path, obj in apk.container(bundle)}
            for name, row in sorted(selected.items()):
                if row['bundle'] != bundle:
                    continue
                obj = objects[row['path'].casefold()].deref()
                raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
                tables[name] = c.table(raw, mapping[name])
                proofs[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=mapping[name])
        # Negative membership checks cover every original agent that precedes
        # or follows the selected source. They never suppress an unknown source.
        if targets & {r['ItemId'] for r in tables['quick_buy']} or targets & {r['Id'] for r in tables['cooking']}:
            raise ValueError('Migrate the newly applicable quick-buy/cooking source')
        if targets & {r['ProductId'] for r in tables['item_merge']} or targets & {r['Id'] for r in tables['item_source']}:
            raise ValueError('Migrate the newly applicable configured/merge source')
        settings = tables['game_settings']
        if target_types & (set(settings['SkillTypes']) | set(settings['SkillPieceTypes'])):
            raise ValueError('Migrate the newly applicable skill gacha source')
        if targets & set(settings['IgnoreSourceItemIdList']):
            raise ValueError('Review original source removal ordering')
        treasure_members = {identity for row in tables['treasure_gacha'] for identity in row['ChestGachaItems']}
        if targets & treasure_members:
            raise ValueError('Review treasure-selector item membership')
        if targets & {r['ClassId'] for r in tables['treasure']}:
            raise ValueError('Migrate the newly applicable treasure source')
        stage_rules = {rule for row in home['stage'] if (row['Repeat'] == -1 or row['Reset'] != 0) and row['UserStart'] for rule in row['Awards'] or []}
        stage_items = {identity for row in home['reward_rule'] if row['Id'] in stage_rules for identity in row['IdList']}
        if targets & stage_items or any(items[identity]['ItemType'] in ({110} | set(settings['SkillPieceTypes'])) for identity in stage_items):
            raise ValueError('Migrate the newly applicable repeat-stage source')
        achievement = enum_value(code, 'AchievementType', 'OpenElementChestCount')
        chests = unique(tables['chest'], 'ClassId')
        chest_rules = {chests[row['ChestId']]['RewardRules'][0] for row in tables['gacha'] if row['CountAchievementType'] == achievement}
        chest_items = {identity for row in home['reward_rule'] if row['Id'] in chest_rules for identity in row['IdList']}
        random_rows = unique(tables['random_reward'], 'Id')
        for identity in chest_items:
            if items[identity]['ItemType'] != 110:
                if identity in targets:
                    raise ValueError('Migrate the newly applicable element chest reward')
                continue
            row = random_rows[identity]
            selector = row['RandomItemRangeSelector']
            if row['IdList'] or row['ItemTypes'] or not selector or selector['_type'] != 'RandomItemRangeTreasureGachaSelector':
                raise ValueError('Review element chest source membership')
        pieces = {value for row in tables['arena_season_limited_treasure'] for value in row['SlotItemIds'].values() if value > 0}
        piece_to_treasure = {row['TreasurePieceId']: row['ClassId'] for row in tables['treasure']}
        if targets & (pieces | {piece_to_treasure.get(value, 0) for value in pieces}):
            raise ValueError('Review the arena treasure source')
        formats = Formats(code)
        nation, membership = merchant_sources(apk, manifest, tables, task, targets, proofs, formats, code)
        attention = set(settings['NationShopItemSourceAttentionItemType'])
        for identity in targets:
            if items[identity]['ItemType'] not in attention:
                nation[identity] = []
        locations = unique(tables['item_map_location'], 'ItemId')
        rules = {rule for identity in targets for rule in locations[identity]['Data']['RuleIds']}
        rewards = [row for row in home['reward_rule'] if row['Id'] in rules]
        if {row['Id'] for row in rewards} != rules or any(row['Condition'] is not None or row['Order'] != -1 for row in rewards):
            raise ValueError('Review newly conditional map reward eligibility')
        if any(items[identity]['ItemType'] == 110 for row in rewards for identity in row['IdList']):
            raise ValueError('Migrate newly nested map reward probabilities')
        data = dict(manifest=apk.version, mapFunctionType=enum_value(code, 'FunctionType', 'Map'),
                    homeRuleSha256=inputs['unity/Assets/Official/Home/home-rules-current.json'],
                    items=[dict(ClassId=identity, ItemType=items[identity]['ItemType'], MapLocation=locations[identity]['Data'], NationSources=nation[identity]) for identity in sorted(targets)],
                    rewardRules=rewards, offlineExcludedSources=['TradingPost'])
        sources = list(formats.sources.values())
        for name, value in c.sources.items():
            if not value:
                continue
            path = c.source_root / (name + '.cs')
            if not path.is_file():
                path = c.source_root.parent / 'Common.LubanGen' / (name + '.cs')
            sources.append(path)
        for name in ['ItemSourceDataManager', 'ItemSourceConfigAgent', 'ItemSourceItemMergeAgent', 'ItemSourceCookingAgent', 'ItemSourceGachaAgent', 'ItemSourceChestGachaAgent', 'ItemSourceStageAgent', 'ItemSourceNationShopAgent', 'ItemSourceMapResourceAgent', 'ItemSourceWorldExploreTreasureAgent', 'ItemSourcePetGachaAgent', 'ItemSourceLegionAgent', 'ItemSourceMapResourceHandler', 'ItemSourceNationShopHandler', 'ItemSourceHandler', 'NationShopItemSourceData', 'MapRegionInfoParser', 'RewardRuleInfoParser', 'RandomItemRangeTreasureGachaSelector', 'TreasureInfoParser', 'FunctionType', 'AchievementType', 'EntityExtraDataType', 'ItemType', 'WorldStageTagEntityInfo', 'WorldStageTagMapInfo']:
            sources.append(code / 'common-source/Common' / (name + '.cs'))
        sources.extend(code / 'common-source' / (name + '.cs') for name in ['MapUtils', 'ItemSourceQuickBuyAgent', 'ItemSourceTradingPostAgent', 'ItemSourceArenaSeasonLimitedTreasureAgent'])
        sources.extend(code / 'client-source' / name for name in ['ClientItemSourceMapResourceHandler.cs', 'ClientItemSourceNationShopHandler.cs'])
        sources.extend(code / 'common-source/MessagePack.Formatters.Common' / (name + 'Formatter.cs') for name in ['MapInfoWrap', 'MapWorldLoEntityInfoWrap', 'WorldStageTagEntityInfo', 'WorldStageTagMapInfo'])
        inputs.update(apk.source.verify_code_files(sources))
        for path in [Path(__file__), ROOT / 'scripts/official_tables.py', ROOT / 'scripts/official_manifest.py', ROOT / 'scripts/official_ec_codec.py', ROOT / 'scripts/official_map_codec.py', ROOT / 'scripts/official_apk.py', ROOT / 'scripts/official_source.py', ROOT / 'scripts/official_bundle_reader.py', ROOT / 'docs/common/offline-access.md']:
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        raw = encode(data)
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256, inputs=inputs, tables=proofs,
                       agent_coverage=dict(nation_shop=membership),
                       runtime_bindings={name: sha((ROOT / name).read_bytes()) for name in (
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskMaterialSources.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskEligibility.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskWorldData.cs')},
                       output=dict(path=OUTPUT.relative_to(ROOT).as_posix(), sha256=sha(raw)),
                       scope='Exact sources for delegate material acquisition; all original source agents checked; real-player trading excluded by confirmed offline policy. Runtime qualification binds the original home rules and saved region state; native navigation remains separate work.')
        return raw, encode(receipt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw, receipt = build()
    if args.check:
        if OUTPUT.read_bytes() != raw or RECEIPT.read_bytes() != receipt:
            raise ValueError('The original delegate source inputs differ')
    else:
        write_generated(OUTPUT, raw)
        write_generated(RECEIPT, receipt)
        write_generated(OUTPUT.with_name(OUTPUT.name + '.meta'), ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:home-delegate-task-sources').hexdigest() + '\n').encode())
    print('HOME_DELEGATE_TASK_SOURCES_VERIFIED')
