"""Decode source item-detail inputs for the native bed and Cart income UI."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_home_mainline_task_data import read_texts
from prepare_pet_item_detail_native import enum_names

PAYLOAD = ROOT / 'unity/Assets/Game/Resources/Home/income-item-details.json'
RECEIPT = ROOT / 'assets/reference/home-income-item-details-source-manifest.json'
TABLES = ('hang_up', 'hang_up_reward', 'reward_rule', 'item', 'game_settings',
          'item_source', 'item_map_location', 'item_count_limit',
          'trading_post_item', 'arena_season_limited_treasure', 'treasure')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode('utf8')


def build():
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
        keys = {'{0}'}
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
        # Register removes ignored items before the final six source agents.
        # Conservatively exclude every treasure even if its region has no drop;
        # only the remaining ignored IDs are proven to have an empty final list.
        ignored = set(settings['IgnoreSourceItemIdList']) & item_ids
        post_ignore_ids = {row['ItemId'] for row in tables['item_map_location']}
        post_ignore_ids |= {row['ClassId'] for row in tables['treasure']}
        post_ignore_ids |= {row['ClassId'] for row in tables['trading_post_item'] if row['ShowItemSource']}
        treasure_by_piece = {row['TreasurePieceId']: row['ClassId'] for row in tables['treasure']}
        for row in tables['arena_season_limited_treasure']:
            piece = row['SlotItemIds'].get(0, 0)
            if piece > 0:
                post_ignore_ids.add(piece)
                post_ignore_ids.add(treasure_by_piece.get(piece, 0))
        source_free = sorted(ignored - post_ignore_ids)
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
            'Common/ItemSourceMapResourceAgent.cs', 'Common/ItemSourceWorldExploreTreasureAgent.cs',
            'Common/ItemSourcePetGachaAgent.cs', 'Common/ItemSourceLegionAgent.cs',
            'ItemSourceTradingPostAgent.cs', 'ItemSourceArenaSeasonLimitedTreasureAgent.cs',
            'Common/TreasureInfoParser.cs', 'Common/ArenaSeasonAwardSlot.cs')]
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
            'assets/reference/pet-item-detail-native-source-manifest.json',
            'assets/reference/pet-item-detail-runtime-source-manifest.json')]
        receipt = dict(manifest=apk.version, tables=proofs, language=language,
            inputs={path.relative_to(ROOT).as_posix(): digest(path.read_bytes()) for path in inputs},
            runtime_bindings={path.relative_to(ROOT).as_posix(): digest(path.read_bytes()) for path in runtime_inputs},
            output=dict(path=PAYLOAD.relative_to(ROOT).as_posix(), sha256=digest(raw)),
            absent_text_keys=sorted(keys - texts.keys()),
            scope='Original ordinary detail definitions and raw source configuration for bed/Cart rewards; VerifiedSourceFreeItems are ignored IDs with no final source after the post-ignore agents. Their production popup uses the shared original native detail catalog. Other item-source generation, conditions and navigation remain separate runtime work.')
        return raw, encode(receipt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw, receipt = build()
    if args.check:
        if PAYLOAD.read_bytes() != raw or RECEIPT.read_bytes() != receipt:
            raise ValueError('Original income item-detail inputs differ')
    else:
        PAYLOAD.write_bytes(raw)
        RECEIPT.write_bytes(receipt)
        PAYLOAD.with_name(PAYLOAD.name + '.meta').write_text('fileFormatVersion: 2\nguid: '
            + hashlib.md5(b'zjcs:home-income-item-details').hexdigest() + '\n', encoding='utf8', newline='\n')
    print('HOME_INCOME_ITEM_DETAIL_INPUTS_VERIFIED')
