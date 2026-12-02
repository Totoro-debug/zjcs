"""Shared source projection; unsupported agents must be proven unable to emit selected items."""
from item_source_analysis import possible_random_items


def verified_source_rows(tables, item_ids, settings, types, source_types, achievement_types):
    """Keep complete QuickBuy/config/merge/map rows after excluding all other agents."""
    items = {row['ClassId']: row for row in tables['item']}
    random_type = next(number for number, name in types.items() if name == 'RandomReward')
    random_rules = {row['Id']: row for row in tables['random_reward']}
    treasure_ids = {row['ClassId'] for row in tables['treasure']}
    treasure_pieces = {row['TreasurePieceId'] for row in tables['treasure']}

    def award_items(rule_ids):
        rules = [row for row in tables['reward_rule'] if row['Id'] in rule_ids]
        if set(rule_ids) - {row['Id'] for row in rules}:
            raise ValueError('Original item sources reference an absent reward rule')
        result = set()
        for rule in rules:
            for item_id in rule['IdList'] or []:
                if item_id not in items:
                    raise ValueError('Original item source reward references an absent item')
                if items[item_id]['ItemType'] == random_type:
                    if item_id not in random_rules:
                        raise ValueError('Original item source reward has no random range')
                    result.update(possible_random_items(random_rules[item_id], tables))
                else:
                    result.add(item_id)
        return result

    stage_rules = {rule for row in tables['stage']
        if (row['Repeat'] == -1 or row['Reset'] != 0) and row['UserStart'] for rule in row['Awards'] or []}
    stage_items = award_items(stage_rules)
    stage_items |= {item - 2000 for item in stage_items if item in items
        and items[item]['ItemType'] in settings['SkillPieceTypes']}
    element_count = next(number for number, name in achievement_types.items() if name == 'OpenElementChestCount')
    chest_ids = {row['ChestId'] for row in tables['gacha'] if row['CountAchievementType'] == element_count}
    chests = [row for row in tables['chest'] if row['ClassId'] in chest_ids]
    if chest_ids - {row['ClassId'] for row in chests} or any(not row['RewardRules'] for row in chests):
        raise ValueError('Original element chest source has no bound first reward rule')
    element_items = award_items({row['RewardRules'][0] for row in chests})
    skill_types = set(settings['SkillTypes']) | set(settings['SkillPieceTypes'])
    nation_types = set(settings['NationShopItemSourceAttentionItemType'])
    other_early = {row['Id'] for row in tables['cooking']}
    other_early |= {item for item, row in items.items() if row['ItemType'] in skill_types | nation_types}
    other_early |= treasure_ids | treasure_pieces | stage_items | element_items
    other_early -= set(settings['IgnoreSourceItemIdList'])
    other_late = treasure_ids | {row['ClassId'] for row in tables['trading_post_item'] if row['ShowItemSource']}
    treasure_by_piece = {row['TreasurePieceId']: row['ClassId'] for row in tables['treasure']}
    for row in tables['arena_season_limited_treasure']:
        piece = row['SlotItemIds'].get(0, 0)
        if piece > 0:
            if piece not in treasure_by_piece:
                raise ValueError('Inspect the original arena source treasure/piece conversion')
            other_late.update((piece, treasure_by_piece[piece]))
    unbound = item_ids & (other_early | other_late)
    if unbound:
        raise ValueError('Migrate additional original item source agents: ' + ', '.join(map(str, sorted(unbound))))
    source_ids = {name: number for number, name in source_types.items()}
    result = {item: [] for item in sorted(item_ids)}
    for row in tables['quick_buy']:
        if row['ItemId'] in result:
            result[row['ItemId']].append(dict(Type=source_ids['QuickBuy'], Parameter='', BlockCondition=0))
    for row in tables['item_source']:
        if row['Id'] in result:
            result[row['Id']].append(dict(Type=row['ItemSourceType'], Parameter=row['Param'], BlockCondition=row['BlockCondition']))
    for row in tables['item_merge']:
        if row['ProductId'] in result:
            result[row['ProductId']].append(dict(Type=source_ids['ItemMerge'], Parameter='', BlockCondition=0))
    for item in settings['IgnoreSourceItemIdList']:
        if item in result:
            result[item].clear()
    # GetAllLocationInfos enumerates one dictionary entry per item, in first-seen order.
    for item_id in dict.fromkeys(row['ItemId'] for row in tables['item_map_location']):
        if item_id in result:
            result[item_id].append(dict(Type=source_ids['MapResource'], Parameter='', BlockCondition=0))
    return [dict(ItemId=item, Rows=rows) for item, rows in result.items()]
