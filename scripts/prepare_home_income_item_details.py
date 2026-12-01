"""Decode source item-detail inputs for the native bed and Cart income UI."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_home_mainline_task_data import read_texts
from prepare_pet_item_detail_native import enum_names

PAYLOAD = ROOT / 'unity/Assets/Game/Resources/Home/income-item-details.json'
RECEIPT = ROOT / 'assets/reference/home-income-item-details-source-manifest.json'
TABLES = ('hang_up', 'hang_up_reward', 'reward_rule', 'item', 'game_settings',
          'item_source', 'item_map_location', 'item_count_limit',
          'trading_post_item', 'arena_season_limited_treasure', 'treasure',
          'quick_buy', 'item_merge', 'cooking', 'random_reward', 'treasure_gacha', 'profession_base',
          'stage', 'gacha', 'chest')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode('utf8')


def write_generated(path, data):
    # Editors can memory-map generated inputs on Windows. Replacing a complete
    # sibling file avoids truncating either mapped or already-current content.
    if path.is_file() and path.read_bytes() == data:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=path.name + '.', delete=False) as stream:
        temporary = Path(stream.name)
        stream.write(data)
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def possible_random_items(row, tables):
    """Keep every possible output without applying player-dependent filters."""
    treasure_pieces = {row['TreasurePieceId'] for row in tables['treasure']}
    profession_skills = {item for row in tables['profession_base'] for item in (row['Skills'] or [])}
    selector = row['RandomItemRangeSelector']
    if not selector:
        # IdList takes precedence. Unioning both branches only enlarges this proof.
        item_types = set(row['ItemTypes'] or [])
        return set(row['IdList'] or []) | {
            item['ClassId'] for item in tables['item'] if item['ItemType'] in item_types}
    if selector['_type'] == 'RandomItemRangeTreasureGachaSelector':
        return {item for info in tables['treasure_gacha'] for item in (info['ChestGachaItems'] or [])} | treasure_pieces
    if selector['_type'] == 'RandomItemRangeProfessionSkillSelector':
        return profession_skills | {item + 2000 for item in profession_skills}
    raise ValueError('Inspect the original random range selector: ' + selector['_type'])


def source_free_items(tables, item_ids, settings, types):
    """Prove absence using supersets; never treat a filtered source as absent."""
    items = tables['item']
    random_type = next(number for number, name in types.items() if name == 'RandomReward')
    treasure_ids = {row['ClassId'] for row in tables['treasure']}
    treasure_pieces = {row['TreasurePieceId'] for row in tables['treasure']}
    random_outputs = set().union(*(possible_random_items(row, tables) for row in tables['random_reward']))
    skill_types = set(settings['SkillTypes']) | set(settings['SkillPieceTypes'])
    nation_types = set(settings['NationShopItemSourceAttentionItemType'])
    # Register's first eight agents. Filters, player conditions, stage rewards
    # and trader contents only narrow these sets. Stage and element chests
    # expand RandomReward; they cannot emit a box absent from every range.
    before_ignore = {row['ItemId'] for row in tables['quick_buy']}
    before_ignore |= {row['Id'] for row in tables['item_source']}
    before_ignore |= {row['ProductId'] for row in tables['item_merge']}
    before_ignore |= {row['Id'] for row in tables['cooking']}
    before_ignore |= {row['ClassId'] for row in items if row['ItemType'] in skill_types}
    before_ignore |= treasure_ids | treasure_pieces | random_outputs
    before_ignore |= {row['ClassId'] for row in items if row['ItemType'] != random_type}
    before_ignore |= {row['ClassId'] - 2000 for row in items if row['ItemType'] in settings['SkillPieceTypes']}
    before_ignore |= {row['ClassId'] for row in items if row['ItemType'] in nation_types}
    before_ignore -= set(settings['IgnoreSourceItemIdList'])
    # The final six agents run after ignore removal. Pet/legion yield no data.
    after_ignore = {row['ItemId'] for row in tables['item_map_location']} | treasure_ids
    after_ignore |= {row['ClassId'] for row in tables['trading_post_item'] if row['ShowItemSource']}
    treasure_by_piece = {row['TreasurePieceId']: row['ClassId'] for row in tables['treasure']}
    for row in tables['arena_season_limited_treasure']:
        piece = row['SlotItemIds'].get(0, 0)
        if piece > 0:
            after_ignore.add(piece)
            after_ignore.add(treasure_by_piece.get(piece, 0))
    return sorted(item_ids - (before_ignore | after_ignore))


def verified_source_rows(tables, item_ids, settings, types, source_types, achievement_types):
    """Emit complete QuickBuy/config/map rows only after excluding all other agents."""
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
    other_early = {row['ProductId'] for row in tables['item_merge']} | {row['Id'] for row in tables['cooking']}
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
        raise ValueError('Migrate additional original income source agents: ' + ', '.join(map(str, sorted(unbound))))
    source_ids = {name: number for number, name in source_types.items()}
    result = {item: [] for item in sorted(item_ids)}
    for row in tables['quick_buy']:
        if row['ItemId'] in result:
            result[row['ItemId']].append(dict(Type=source_ids['QuickBuy'], Parameter='', BlockCondition=0))
    for row in tables['item_source']:
        if row['Id'] in result:
            result[row['Id']].append(dict(Type=row['ItemSourceType'], Parameter=row['Param'], BlockCondition=row['BlockCondition']))
    for item in settings['IgnoreSourceItemIdList']:
        if item in result:
            result[item].clear()
    for row in tables['item_map_location']:
        if row['ItemId'] in result:
            result[row['ItemId']].append(dict(Type=source_ids['MapResource'], Parameter='', BlockCondition=0))
    return [dict(ItemId=item, Rows=rows) for item, rows in result.items()]


def build(runtime_snapshots=None):
    runtime_snapshots = {path: subprocess.check_output(
        ['git', 'rev-parse', '--verify', commit + '^{commit}'], cwd=ROOT).decode().strip()
        for path, commit in (runtime_snapshots or {}).items()}
    with Apk.current() as apk:
        code = ROOT / '.tools/source-packages/current' / apk.version / 'official-code'
        constructors = Constructors(code)
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
                   re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        tables, proofs = {}, {}
        for bundle in ('defaultpackage_assets_config_luban.bundle', 'defaultpackage_assets_config_luban_map.bundle',
                       'defaultpackage_assets_config_luban_arena.bundle'):
            for obj in apk.objects(bundle):
                if obj.type.name != 'TextAsset':
                    continue
                value = obj.read()
                name = value.m_Name.rsplit('/', 1)[-1].removesuffix('.g')
                if name not in TABLES:
                    continue
                if name in tables:
                    raise ValueError('Ambiguous original table: ' + name)
                raw = value.m_Script.encode('utf8', 'surrogateescape')
                tables[name] = constructors.table(raw, mapping[name])
                proofs[name] = dict(source=apk.provenance(obj), payload_sha256=digest(raw), constructor=mapping[name])
        if set(tables) != set(TABLES):
            raise ValueError('Original income detail tables are incomplete: ' + ', '.join(sorted(set(TABLES) - tables.keys())))
        # HomeSettings.BedHangUpId is 1; Cart uses EFurniture.Cart (10).
        income = [row for row in tables['hang_up'] if row['Id'] == 1 or row['BindFurniture'] == 10]
        reward_ids = {row['RewardId'] for row in income}
        rule_ids = {row['RewardRuleId'] for row in tables['hang_up_reward'] if row['Id'] in reward_ids}
        item_ids = {item for row in tables['reward_rule'] if row['Id'] in rule_ids for item in row['IdList']}
        items = [row for row in tables['item'] if row['ClassId'] in item_ids]
        if {row['ClassId'] for row in items} != item_ids:
            raise ValueError('Original income rewards reference absent items')
        types = enum_names(code / 'common-source/Common/ItemType.cs')
        qualities = enum_names(code / 'common-source/Common/Quality.cs')
        source_types = enum_names(code / 'common-source/Common/ItemSourceType.cs')
        achievement_types = enum_names(code / 'common-source/Common/AchievementType.cs')
        if enum_names(code / 'common-source/Common/StageResetType.cs').get(0) != 'None':
            raise ValueError('Inspect the original non-resettable stage source branch')
        settings = tables['game_settings']
        special = set(settings['EquipTypes']) | set(settings['MonsterSkillTypes']) | set(settings['SkillPieceTypes'])
        special |= set(settings['HomeDecorationTypes']) | set(settings['AppearanceTypes']) | set(settings['SkillTypes'])
        factory_types = {'Gem', 'CommonItemPiece', 'CommonEquipPiece', 'RandomTreasurePiece', 'Treasure',
            'TreasurePiece', 'Cooking', 'EntitySkill', 'Pet', 'LegionHangUpMaterial', 'SkillSkin',
            'WrapItem', 'EquipAttributeReplaceItem'}
        if factory_types - set(types.values()):
            raise ValueError('Original item-detail factory enum changed')
        special |= {number for number, name in types.items() if name in factory_types}
        if any(row['CanUse'] or row['ItemType'] in special for row in items):
            raise ValueError('Migrate the selected original specialized item-detail factory branch')
        keys = {'{0}', 'FurnitureSourceTitle_4011', 'ItemSourceType.DelegateTask',
                'ItemInfoDialog.Limit.FurnitureHangUp', 'ItemInfoDialog.Limit.DelegateTask'}
        definitions = []
        for row in items:
            item_id = row['ClassId']
            entry = dict(ClassId=item_id, RawIcon=row['RawIcon'], IconEffect=row['IconEffect'],
                Quality=row['Quality'], ItemType=row['ItemType'], CanOverlap=row['CanOverlap'],
                ShowPlayerItemCount=row['ShowPlayerItemCount'], ShowUseDetail=row['ShowUseDetail'],
                NameKey=f'item_{item_id}_name', DescriptionKey=f'item_{item_id}_desc',
                FunctionDescriptionKey=f'item_{item_id}_func_desc', TypeKey='ItemType.' + types[row['ItemType']])
            definitions.append(entry)
            keys.update(entry[name] for name in ('NameKey', 'DescriptionKey', 'FunctionDescriptionKey', 'TypeKey'))
            keys.add('Quality.' + qualities[row['Quality']])
        texts, language = {}, {}
        for name in ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
                     'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile'):
            verified = apk.reader.read('WwiseBnk', name)
            texts.update(read_texts(verified.data, keys))
            language[name] = dict(source=dict(verified.provenance), payload_sha256=digest(verified.data))
        formula = constructors.source('Formula')
        if 'return skillId + 2000;' not in formula or 'return pieceId - 2000;' not in formula:
            raise ValueError('Inspect the original skill/piece source conversion')
        source_free = source_free_items(tables, item_ids, settings, types)
        sources = verified_source_rows(tables, item_ids - set(source_free), settings, types, source_types, achievement_types)
        if 50 not in source_free:
            raise ValueError('Bind the original XP item sources before opening bed reward details')
        output_items = set(settings['OutputAdditionSetting']['ItemOutputGroupTypeDict'] or {})
        limited_items = {row['ClassId'] for row in tables['item_count_limit']}
        if set(source_free) & (output_items | limited_items) or any(
                row['ShowUseDetail'] for row in items if row['ClassId'] in source_free):
            raise ValueError('Bind the selected original use, count-limit or output-addition detail branch')
        payload = dict(manifest=apk.version, Items=definitions,
            SourceRows=[row for row in tables['item_source'] if row['Id'] in item_ids],
            IgnoreSourceItems=[item for item in settings['IgnoreSourceItemIdList'] if item in item_ids],
            VerifiedSourceFreeItems=source_free,
            VerifiedSources=sources,
            MapLocations=[row for row in tables['item_map_location'] if row['ItemId'] in item_ids],
            CountLimits=[row for row in tables['item_count_limit'] if row['ClassId'] in item_ids],
            Texts=[dict(Key=key, Value=texts[key]) for key in sorted(texts)])
        inputs = [Path(__file__), ROOT / 'official-source.json', ROOT / 'scripts/official_tables.py',
            ROOT / 'scripts/prepare_home_mainline_task_data.py', ROOT / 'scripts/prepare_pet_item_detail_native.py',
            code / 'global-metadata.dat', code / 'common-source/Common/LanguageUtils.cs',
            code / 'common-source/Common/ItemSourceDataManager.cs', code / 'client-source/ItemDetailDialogFactory.cs',
            code / 'client-source/ItemDetailDialog.cs', code / 'client-source/ItemDetailDialogAddition.cs',
            code / 'client-source/GMFunction/ItemDetailGmTools.cs']
        inputs += [code / 'common-source' / name for name in (
            'ItemSourceQuickBuyAgent.cs', 'Common/ItemSourceConfigAgent.cs',
            'Common/ItemSourceItemMergeAgent.cs', 'Common/ItemSourceCookingAgent.cs',
            'Common/ItemSourceGachaAgent.cs', 'Common/ItemSourceChestGachaAgent.cs',
            'Common/ItemSourceStageAgent.cs', 'Common/ItemSourceNationShopAgent.cs',
            'Common/ItemSourceMapResourceAgent.cs', 'Common/ItemSourceWorldExploreTreasureAgent.cs',
            'Common/ItemSourcePetGachaAgent.cs', 'Common/ItemSourceLegionAgent.cs',
            'ItemSourceTradingPostAgent.cs', 'ItemSourceArenaSeasonLimitedTreasureAgent.cs',
            'Common/TreasureInfoParser.cs', 'Common/ArenaSeasonAwardSlot.cs',
            'Common/RandomRewardInfoParser.cs', 'Common/RewardRuleInfoParser.cs',
            'Common/RandomItemRangeTreasureGachaSelector.cs', 'Common/RandomItemRangeProfessionSkillSelector.cs',
            'Common/StageInfoParser.cs', 'Common/LubanKeyCsvParser.cs', 'Common/LubanParserHelper.cs',
            'Common/ParserRegister.cs', 'Common/ItemMapLocationInfoParser.cs', 'Common/StageResetType.cs',
            'Common/ItemSourceType.cs', 'Common/AchievementType.cs')]
        for name, source in constructors.sources.items():
            if source:
                path = constructors.source_root / (name + '.cs')
                if not path.is_file():
                    path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
                inputs.append(path)
        raw = encode(payload)
        runtime_inputs = [ROOT / path for path in (
            'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeIncomeItemDetails.cs',
            'unity/Assets/Game/Runtime/Presentation/Home/HomeHudView.IncomeItemDetails.cs',
            'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeBedAwards.cs',
            'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeCartServices.cs',
            'unity/Assets/Game/Runtime/Presentation/Home/OfflineHomeWindowOrder.cs',
            'unity/Assets/Game/Runtime/Offline/HomeCurrencyUI/HomeNativeWindowOrder.cs',
            'unity/Assets/Game/Runtime/Offline/HomeCurrencyUI/OfflineHomeCurrencyWindows.cs',
            'unity/Assets/Game/Resources/PetGacha/OfficialPetItemDetailAssetCatalog.asset',
            'unity/Assets/Game/Resources/Home/IncomeItemDetailImages.asset',
            'assets/reference/home-income-item-detail-images-source-manifest.json',
            'assets/reference/pet-item-detail-native-source-manifest.json',
            'assets/reference/pet-item-detail-runtime-source-manifest.json')]
        def runtime_bytes(path):
            relative = path.relative_to(ROOT).as_posix()
            if relative not in runtime_snapshots:
                return path.read_bytes()
            return subprocess.check_output(['git', 'show', runtime_snapshots[relative] + ':' + relative], cwd=ROOT)
        if runtime_snapshots.keys() - {path.relative_to(ROOT).as_posix() for path in runtime_inputs}:
            raise ValueError('Runtime snapshots must name a declared runtime binding')
        receipt = dict(manifest=apk.version, tables=proofs, language=language,
            inputs={path.relative_to(ROOT).as_posix(): digest(path.read_bytes()) for path in inputs},
            runtime_bindings={path.relative_to(ROOT).as_posix(): digest(runtime_bytes(path)) for path in runtime_inputs},
            output=dict(path=PAYLOAD.relative_to(ROOT).as_posix(), sha256=digest(raw)),
            absent_text_keys=sorted(keys - texts.keys()),
            scope='Original ordinary detail definitions for bed/Cart rewards. VerifiedSourceFreeItems have no possible original sources. VerifiedSources preserves complete QuickBuy/config/map source order only after excluding every other original agent, including stage rewards and element chest random ranges. Player-dependent source visibility, limits and navigation remain separate runtime work; source rows do not enable an unbound popup.')
        if runtime_snapshots:
            receipt['runtime_source_commits'] = runtime_snapshots
        return raw, encode(receipt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--runtime-snapshot', action='append', default=[], metavar='PATH=COMMIT',
        help='Pin a shared runtime input to a committed snapshot; --check reuses recorded choices.')
    args = parser.parse_args()
    runtime_snapshots = dict(value.rsplit('=', 1) for value in args.runtime_snapshot)
    if args.check and not runtime_snapshots:
        runtime_snapshots = json.loads(RECEIPT.read_bytes()).get('runtime_source_commits', {})
    raw, receipt = build(runtime_snapshots)
    if args.check:
        if PAYLOAD.read_bytes() != raw or RECEIPT.read_bytes() != receipt:
            raise ValueError('Original income item-detail inputs differ')
    else:
        write_generated(PAYLOAD, raw)
        write_generated(RECEIPT, receipt)
        write_generated(PAYLOAD.with_name(PAYLOAD.name + '.meta'), ('fileFormatVersion: 2\nguid: '
            + hashlib.md5(b'zjcs:home-income-item-details').hexdigest() + '\n').encode('utf8'))
    print('HOME_INCOME_ITEM_DETAIL_INPUTS_VERIFIED')
