"""Verify the initial weapons against every registered original source agent.

Reward expansion deliberately over-approximates eligibility: it includes zero
weights and ignores player/level filters. An empty result therefore also proves
the original filtered result empty, without substituting an invented source.
"""
import hashlib
import re

from official_manifest import read_asset_manifest
from official_tables import Constructors


def verify(apk):
    code = apk.source.prepared_path / 'official-code'
    constructors = Constructors(code)
    tables = {name.rsplit('/', 1)[-1]: kind for kind, name in
              re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    manifest = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    proofs = {}

    def load(name):
        record, = [row for row in manifest if row['path'].endswith('/' + name + '.g.bytes')]
        obj = apk.asset(record['bundle'], '/' + name + '.g.bytes')
        proofs[name] = dict(asset=record, source=apk.provenance(obj),
                            raw_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
        return constructors.table(obj.read().m_Script.encode('utf8', 'surrogateescape'), tables[name])

    names = ('item', 'game_settings', 'item_source', 'quick_buy', 'item_merge', 'cooking',
             'item_map_location', 'shop_goods', 'trading_post_item', 'random_reward',
             'reward_rule', 'stage', 'chest', 'treasure', 'arena_season_limited_treasure')
    data = {name: load(name) for name in names}
    settings = data['game_settings']
    sources = [code / 'common-source/Common/ItemSourceDataManager.cs',
               code / 'common-source/Common/RandomRewardInfoParser.cs',
               code / 'common-source/Common/RewardRuleInfoParser.cs',
               code / 'common-source/Common/RandomItemRangeProfessionSkillSelector.cs',
               code / 'common-source/Common/RandomItemRangeTreasureGachaSelector.cs']
    agent_names = ('Config', 'ItemMerge', 'Cooking', 'Gacha', 'ChestGacha', 'Stage', 'NationShop',
                   'MapResource', 'WorldExploreTreasure', 'PetGacha', 'Legion', 'QuickBuy',
                   'TradingPost', 'ArenaSeasonLimitedTreasure')
    for agent in agent_names:
        path = code / 'common-source/Common' / ('ItemSource' + agent + 'Agent.cs')
        if not path.is_file():
            path = code / 'common-source' / path.name
        sources.append(path)
    verified = apk.source.verify_code_files(sources)
    # These two selector families emit treasure/treasure pieces and profession
    # skills respectively. Fail for a new family instead of assuming coverage.
    allowed_selectors = {'RandomItemRangeTreasureGachaSelector', 'RandomItemRangeProfessionSkillSelector'}
    if any(row['RandomItemRangeSelector'] and row['RandomItemRangeSelector']['_type'] not in allowed_selectors
           for row in data['random_reward']):
        raise ValueError('Review the new original random item range selector')
    items = {row['ClassId']: row for row in data['item']}
    result = []
    for item_id in (20000, 20500):
        item_type = items[item_id]['ItemType']
        if item_type not in (200, 201):
            raise ValueError('Review the original initial weapon item type')
        if item_type in {int(key) for key in settings['SkillTypes']} | set(settings['SkillPieceTypes']):
            raise ValueError('Initial weapon unexpectedly participates in skill gacha')
        if item_type in settings['NationShopItemSourceAttentionItemType']:
            raise ValueError('Resolve the original nation-shop source')
        # Explore-treasure and precious-chest agents only iterate TreasureInfo.
        if any(row['ClassId'] == item_id or row['TreasurePieceId'] == item_id for row in data['treasure']):
            raise ValueError('Initial weapon unexpectedly participates in treasure sources')
        matches = {}
        for table, key in (('item_source', 'Id'), ('quick_buy', 'ItemId'), ('item_merge', 'ProductId'),
                           ('cooking', 'Id'), ('item_map_location', 'ItemId'), ('shop_goods', 'ItemId'),
                           ('trading_post_item', 'ClassId')):
            matches[table] = [row for row in data[table] if row.get(key) == item_id]
        # Include all explicit package members, even weight 0; type-selected
        # equipment packages also enter the superset without applying filters.
        packages = {item_id}
        while True:
            previous = len(packages)
            for row in data['random_reward']:
                if row['RandomItemRangeSelector']:
                    continue
                if any(value in packages for value in row['IdList'] or []) or (
                        not row['IdList'] and item_type in (row['ItemTypes'] or [])):
                    packages.add(row['Id'])
            if previous == len(packages):
                break
        rules = {row['Id'] for row in data['reward_rule']
                 if any(value in packages for value in row['IdList'] or [])}
        matches['stage'] = [row['Id'] for row in data['stage'] if row['UserStart']
                            and (row['Repeat'] == -1 or row['Reset'] != 0)
                            and any(rule in rules for rule in row['Awards'] or [])]
        # No chest can yield a target in this superset, so neither can the
        # element-gacha subset selected by CountAchievementType.
        matches['chest'] = [row['Id'] for row in data['chest']
                            if any(rule in rules for rule in row['RewardRules'] or [])]
        # Arena-limited sources enumerate configured treasure pieces and their
        # actual TreasureInfo mappings; no numeric ID conversion is guessed.
        arena_items = {value for row in data['arena_season_limited_treasure'] for value in row['SlotItemIds'].values()}
        matches['arena'] = [item_id] if item_id in arena_items else []
        if any(matches.values()):
            raise ValueError('Resolve initial weapon source agents: ' + str((item_id, matches)))
        result.append(dict(ItemId=item_id, SourceTypes=[], PackageClosure=sorted(packages),
                           RewardRuleSuperset=sorted(rules)))
    return dict(Manifest=apk.version, Items=result, tables=proofs, original_sources=verified,
                scope='Verified empty source-agent result for the two initial weapon item IDs; no conclusion for other equipment.')
