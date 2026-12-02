"""Conservative input bounds used only to prove that an official source agent cannot emit an item."""


def possible_random_items(row, tables):
    """Keep every possible output; runtime generation must use the exact original selector instead."""
    selector = row['RandomItemRangeSelector']
    if not selector:
        item_types = set(row['ItemTypes'] or [])
        return set(row['IdList'] or []) | {
            item['ClassId'] for item in tables['item'] if item['ItemType'] in item_types}
    if selector['_type'] == 'RandomItemRangeTreasureGachaSelector':
        series = {info['ChestGachaId'] for info in tables['treasure_gacha']}
        if set(selector['DefaultGachaIds'] or []) - series:
            raise ValueError('Bind every original fallback treasure series before bounding its source range')
        return {item for info in tables['treasure_gacha'] for item in (info['ChestGachaItems'] or [])} | {
            row['TreasurePieceId'] for row in tables['treasure']}
    if selector['_type'] == 'RandomItemRangeProfessionSkillSelector':
        skills = {item for row in tables['profession_base'] for item in (row['Skills'] or [])}
        return skills | {item + 2000 for item in skills}
    raise ValueError('Inspect the original random range selector: ' + selector['_type'])
