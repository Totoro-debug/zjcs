"""Restore complete current source-agent rows for cooking, formulas and materials."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_apk import Apk, ROOT
from official_ec_codec import Formats
from official_manifest import read_asset_manifest
from official_map_codec import unpack
from official_tables import Constructors
from item_source_projection import verified_source_rows
from npc_travel_language import language
from prepare_cooking_formula_sources import TABLES
from prepare_home_delegate_task_sources import merchant_sources, read_verified
from prepare_pet_item_detail_native import enum_names
from prepare_pet_score_chest_preview import original_method

DEST = ROOT / 'unity/Assets/Game/Resources/Cooking/cooking-item-sources-current.json'
RECEIPT = ROOT / 'assets/reference/cooking-item-sources-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def project(tables, ids, code, nation):
    common = code / 'common-source/Common'
    types = enum_names(common / 'ItemType.cs')
    source_types = enum_names(common / 'ItemSourceType.cs')
    source_ids = {name: number for number, name in source_types.items()}
    items = {row['ClassId']: row for row in tables['item']}
    settings = tables['game_settings']
    # Reuse the complete exclusion checks for every other agent. Only the three
    # agents implemented below are removed from that negative-membership query.
    remaining = dict(tables)
    remaining['game_settings'] = dict(settings)
    remaining['cooking'] = []
    remaining['game_settings']['NationShopItemSourceAttentionItemType'] = []
    remaining['trading_post_item'] = []
    base = verified_source_rows(remaining, ids, remaining['game_settings'], types, source_types,
                                enum_names(common / 'AchievementType.cs'))
    agents = {name: [] for name in (
        'ItemSourceQuickBuyAgent', 'ItemSourceConfigAgent', 'ItemSourceItemMergeAgent',
        'ItemSourceCookingAgent', 'ItemSourceGachaAgent', 'ItemSourceChestGachaAgent', 'ItemSourceStageAgent',
        'ItemSourceNationShopAgent', 'ItemSourceMapResourceAgent', 'ItemSourceWorldExploreTreasureAgent',
        'ItemSourcePetGachaAgent', 'ItemSourceLegionAgent', 'ItemSourceTradingPostAgent', 'ItemSourceArenaSeasonLimitedTreasureAgent')}
    register = original_method((common / 'ItemSourceDataManager.cs').read_text('utf-8-sig'), 'private void Register(')
    order = [name or 'ItemSourceConfigAgent' for name, _ in re.findall(r'BindAgent\(new (\w+)\(\)\)|BindAgent\((mDefaultAgent)\)', register)]
    if order != list(agents) or not register.index('BindAgent(new ItemSourceNationShopAgent())') < register.index('foreach (int ignoreItemId') < register.index('BindAgent(new ItemSourceMapResourceAgent())'):
        raise ValueError('Review original source registration and ignore ordering')

    def add(agent, item, kind, **fields):
        if item in ids:
            agents[agent].append(dict(ItemId=item, Type=source_ids[kind], **fields))

    for row in tables['quick_buy']:
        add('ItemSourceQuickBuyAgent', row['ItemId'], 'QuickBuy')
    for row in tables['item_source']:
        add('ItemSourceConfigAgent', row['Id'], source_types[row['ItemSourceType']],
            Parameter=row['Param'], BlockCondition=row['BlockCondition'])
    for row in tables['item_merge']:
        add('ItemSourceItemMergeAgent', row['ProductId'], 'ItemMerge')
    for row in tables['cooking']:
        if row['Condition']['_type'] != 'AlwaysCondition':
            add('ItemSourceCookingAgent', row['Id'], 'Cooking')
    attention = set(settings['NationShopItemSourceAttentionItemType'])
    for item, rows in nation.items():
        if items[item]['ItemType'] in attention:
            for row in rows:
                add('ItemSourceNationShopAgent', item, 'NationShop', **row)
    for item in dict.fromkeys(row['ItemId'] for row in tables['item_map_location']):
        add('ItemSourceMapResourceAgent', item, 'MapResource')
    for row in tables['trading_post_item']:
        if row['ShowItemSource']:
            add('ItemSourceTradingPostAgent', row['ClassId'], 'TradingPost')
    result = {item: [] for item in sorted(ids)}
    for agent, rows in agents.items():
        for row in rows:
            result[row['ItemId']].append(row)
        if agent == 'ItemSourceNationShopAgent':
            for item in set(settings['IgnoreSourceItemIdList']) & ids:
                result[item].clear()
    # Confirm reuse of QuickBuy/config/merge/map generation even when config
    # rows use another agent's source type. Do not classify records by Type.
    base_result = {item: [] for item in sorted(ids)}
    for agent in ('ItemSourceQuickBuyAgent', 'ItemSourceConfigAgent', 'ItemSourceItemMergeAgent', 'ItemSourceMapResourceAgent'):
        for row in agents[agent]:
            normalized = {key: row.get(key, default) for key, default in (('Type', 0), ('Parameter', ''), ('BlockCondition', 0))}
            base_result[row['ItemId']].append(normalized)
    if any(base_result[row['ItemId']] != row['Rows'] for row in base):
        raise ValueError('Shared source-agent projection differs')
    return [dict(ItemId=item, Sources=rows) for item, rows in result.items()], agents


def build(reference_work=None):
    task, inputs = read_verified(ROOT / 'assets/reference/home-delegate-task-data-source-manifest.json')
    cooking_path = ROOT / 'unity/Assets/StreamingAssets/Cooking/cooking.json'
    current_proof = ROOT / 'assets/reference/current-cooking-data-source-manifest.json'
    cooking = json.loads(cooking_path.read_bytes())
    proof = json.loads(current_proof.read_bytes())
    outputs = proof['outputs']
    if isinstance(outputs, list):
        outputs = {row['path']: row['sha256'] for row in outputs}
    if cooking['manifest'] != current_version() or outputs[cooking_path.relative_to(ROOT).as_posix()] != sha(cooking_path.read_bytes()):
        raise ValueError('Use the verified complete current cooking input')
    ids = {row['id'] for row in cooking['items']}
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
        constructors = Constructors(code)
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
            r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        manifest = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        tables, proofs = {}, {}
        for name in sorted(set(TABLES) | {'shop', 'shop_goods', 'shop_level_group'}):
            selected, = [row for row in manifest if row['path'].casefold().endswith('/' + name + '.g.bytes')]
            obj = dict(apk.container(selected['bundle']))[selected['path']].deref()
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            proofs[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=mapping[name])
        formats = Formats(code)
        nation, membership = merchant_sources(apk, manifest, tables, task, ids, proofs, formats, code)
        rows, agents = project(tables, ids, code, nation)
        types = enum_names(code / 'common-source/Common/ItemSourceType.cs')
        keys = {'ItemSourceType.' + types[source['Type']] for row in rows for source in row['Sources']}
        keys.update('Mainland_' + str(row['MapClassId']) for entries in nation.values() for row in entries)
        texts, origins = language(keys, apk.source)
        if keys - texts.keys():
            raise ValueError('Restore original cooking source language: ' + repr(keys - texts.keys()))
        inputs.update(origins)
        consumed = list(formats.sources.values())
        for name in constructors.sources:
            path = constructors.source_root / (name + '.cs')
            consumed.append(path if path.is_file() else constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs'))
        for name in list(agents) + ['ItemSourceDataManager', 'ItemSourceType', 'ItemSourceData', 'ItemSourceBlockData',
            'NationShopItemSourceData', 'IItemSourceAgent', 'CookingInfo', 'AlwaysCondition', 'ConditionType', 'WorldStageTagMapInfoParser',
            'WorldStageTagEntityInfo', 'WorldStageTagMapInfo', 'ShopLevelGroupInfoParser', 'EntityExtraDataType', 'LanguageUtils']:
            path = code / 'common-source/Common' / (name + '.cs')
            consumed.append(path if path.is_file() else code / 'common-source' / (name + '.cs'))
        consumed += [code / 'common-source/MessagePack.Formatters.Common' / (name + 'Formatter.cs') for name in (
            'MapInfoWrap', 'MapWorldLoEntityInfoWrap', 'WorldStageTagEntityInfo', 'WorldStageTagMapInfo')]
        inputs.update(apk.source.verify_code_files(consumed))
        for path in (Path(__file__), cooking_path, current_proof, ROOT / 'scripts/prepare_home_delegate_task_sources.py',
            ROOT / 'scripts/item_source_projection.py', ROOT / 'scripts/item_source_analysis.py',
            ROOT / 'scripts/official_ec_codec.py', ROOT / 'scripts/official_map_codec.py',
            ROOT / 'scripts/prepare_cooking_source_reference.py', ROOT / 'scripts/test_cooking_item_sources.ps1',
            ROOT / 'scripts/fixtures/cooking_source_reference_ports.cs', ROOT / 'scripts/fixtures/cooking_item_sources_validation.cs',
            ROOT / 'scripts/fixtures/cooking_merchant_sources_validation.cs',
            ROOT / 'unity/Assets/Game/Runtime/Offline/CookingUI/OfflineCookingMerchantSources.cs',
            ROOT / 'unity/Assets/Game/Runtime/Offline/Commerce/OfflineCommerceSession.cs',
            ROOT / 'unity/Assets/Game/Runtime/Offline/Commerce/OfflineNationShopService.cs',
            ROOT / 'unity/Assets/Game/Runtime/Offline/CookingUI/OfflineCookingItemSources.cs',
            ROOT / 'unity/Assets/Game/Runtime/Offline/CookingUI/OfflineCookingItemSources.cs.meta',
            ROOT / 'unity/Assets/Game/Runtime/Offline/CookingUI/Zjcs.Offline.CookingUI.asmdef',
            ROOT / 'unity/Assets/Game/Runtime/Offline/Progression/OfflineItemSourceCatalog.cs'):
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
        group_ids = {source['ShopLevelGroupId'] for row in rows for source in row['Sources'] if 'ShopLevelGroupId' in source}
        levels = [row for row in tables['shop_level_group'] if row['Id'] in group_ids]
        shop_ids = {row['ShopId'] for row in levels}
        shops = [row for row in tables['shop'] if row['Id'] in shop_ids]
        goods_ids = {identity for row in shops for identity in row['FixedGoodsList'] or []}
        goods = [row for row in tables['shop_goods'] if row['Id'] in goods_ids]
        installed_path = ROOT / 'unity/Assets/Game/Resources/Commerce/nation-shops.json'
        installed = json.loads(installed_path.read_bytes())
        if installed['manifest'] != apk.version:
            raise ValueError('Verify the installed nation-shop ledger source before binding current stock')
        selected_goods = {row['Id']: row for row in goods}
        for row in installed['goods']:
            if row['id'] in selected_goods:
                current = selected_goods[row['id']]
                if (row['itemId'], row['inventory'], row['totalBuyLimit']) != (current['ItemId'], current['Inventory'], current['TotalBuyCountLimit']):
                    raise ValueError('The installed nation-shop ledger goods identity differs from the current source')
        inputs[installed_path.relative_to(ROOT).as_posix()] = sha(installed_path.read_bytes())
        assigned = {}
        for shop in shops:
            for good in shop['FixedGoodsList'] or []:
                if good in assigned and assigned[good] != shop['Id']:
                    raise ValueError('The saved nation-shop goods key requires a shop-specific ledger binding')
                assigned[good] = shop['Id']
        merchant_maps = {source['MapClassId'] for row in rows for source in row['Sources'] if 'MapClassId' in source}
        map_sources = dict(Manifest=apk.version, Maps=[row for row in task['worldMaps'] if row['ClassId'] in merchant_maps],
            MapOrders=[dict(ClassId=row['ClassId'], Order=row['Order']) for row in task['worldMaps']],
            Regions=[row for row in task['worldRegions'] if row['ClassId'] in merchant_maps],
            VerifiedItemIds=[], Locations=[], Rewards=[], Items=[], Packages=[])
        data = dict(Manifest=apk.version, Items=rows, Texts=texts, Regions=[], MerchantMapSources=map_sources,
            MerchantLevels=[dict(Id=row['Id'], Level=row['Level'], ShopId=row['ShopId']) for row in levels],
            MerchantShops=[dict(Id=row['Id'], FixedGoodsList=row['FixedGoodsList']) for row in shops],
            MerchantGoods=[{key: row[key] for key in ('Id', 'ItemId', 'Inventory', 'TotalBuyCountLimit')} for row in goods],
            NationShopItemSourceMaxShowCount=tables['game_settings']['NationShopItemSourceMaxShowCount'])
        if reference_work is not None:
            work = reference_work.resolve()
            if work.parent != ROOT / 'output/validation' or not (work / '.zjcs-validation.json').is_file():
                raise ValueError('Use an owned cooking source reference workspace')
            tag_row, = [row for row in manifest if row['path'].casefold().endswith('/world_stage_tag_map_info.g.bytes')]
            tag_obj = dict(apk.container(tag_row['bundle']))[tag_row['path']].deref()
            tags = unpack(tag_obj.read().m_Script.encode('utf8', 'surrogateescape'))[0]['国度商人']
            (work / 'cooking-source-reference.json').write_text(json.dumps(dict(
                Tables=tables, Items=rows, Nation=nation, Membership=membership, WorldMaps=task['worldMaps'], TagEntities=tags), ensure_ascii=False), 'utf8')
        raw = (json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
        meta = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:cooking-item-sources-current').hex + '\n').encode()
        generated = {DEST: raw, Path(str(DEST) + '.meta'): meta}
        record = dict(manifest=apk.version, inputs=inputs, tables=proofs,
            agent_coverage={name: len(values) for name, values in agents.items()},
            outputs={path.relative_to(ROOT).as_posix(): sha(value) for path, value in generated.items()},
            scope='Complete original cooking/formula/material source rows in registration order, including merchant map/region/entity/group identities. Actual source eligibility, merchant visibility/stock, navigation and confirmed offline exclusions remain with the runtime scene owner.')
        generated[RECEIPT] = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
        return generated


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--reference-work', type=Path)
    args = parser.parse_args()
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.is_file() else {}
    for path, raw in build(args.reference_work).items():
        if args.check:
            if not path.is_file() or path.read_bytes() != raw:
                raise ValueError('Original cooking item sources differ: ' + str(path))
        else:
            if path != RECEIPT and path.is_file() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another cooking source change: ' + str(path))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    print('Verified complete original cooking item source rows', flush=True)
