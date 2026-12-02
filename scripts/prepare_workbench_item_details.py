"""Read current definitions and complete source rows for workbench materials and gift rewards."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from official_tables import Constructors
from prepare_treasure_item_sources import TABLES, enum_names, write_output
from prepare_pet_score_chest_preview import original_method
from item_source_projection import verified_source_rows
from npc_travel_language import language

DATA = ROOT / 'unity/Assets/Game/Resources/Treasure/workbench-item-details.json'
RECEIPT = ROOT / 'assets/reference/workbench-item-details-source-manifest.json'
AGENTS = ('ItemSourceQuickBuyAgent', 'ItemSourceConfigAgent', 'ItemSourceItemMergeAgent',
          'ItemSourceCookingAgent', 'ItemSourceGachaAgent', 'ItemSourceChestGachaAgent',
          'ItemSourceStageAgent', 'ItemSourceNationShopAgent', 'ItemSourceMapResourceAgent',
          'ItemSourceWorldExploreTreasureAgent', 'ItemSourcePetGachaAgent', 'ItemSourceLegionAgent',
          'ItemSourceTradingPostAgent', 'ItemSourceArenaSeasonLimitedTreasureAgent')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def consumer_items(inputs):
    # Existing consumers keep their documented historical rule inputs. New item
    # definitions and source records always come from the selected current source.
    paths = ('unity/Assets/Game/Resources/Treasure/treasure-rules.json',
             'unity/Assets/Game/Resources/Treasure/treasure-gifts.json')
    receipts = ('treasure-rules', 'achievement-segments')
    data = []
    for relative, name in zip(paths, receipts):
        raw = (ROOT / relative).read_bytes()
        receipt_path = ROOT / ('assets/reference/' + name + '-source-manifest.json')
        receipt = json.loads(receipt_path.read_bytes())
        if receipt['outputs'].get(relative) != sha(raw):
            raise ValueError('Verify the existing consumer configuration: ' + relative)
        inputs[relative] = sha(raw)
        inputs[receipt_path.relative_to(ROOT).as_posix()] = sha(receipt_path.read_bytes())
        data.append(json.loads(raw))
    wanted = set()

    def visit(value):
        if isinstance(value, list):
            for row in value:
                visit(row)
        elif isinstance(value, dict):
            for key in ('ItemId', 'ItemClassId'):
                if isinstance(value.get(key), int):
                    wanted.add(value[key])
            for key, row in value.items():
                if key == 'Reward' and isinstance(row, dict):
                    wanted.update(map(int, row))
                else:
                    visit(row)
    for key in ('Settings', 'LevelUpMaterials', 'UpgradeMaterials', 'BlessInfos'):
        visit(data[0][key])
    visit(data[1])
    return wanted


def build(reference_work=None):
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    inputs = {}
    wanted = consumer_items(inputs)
    constructors = Constructors(code)
    parsers = {name.rsplit('/', 1)[-1]: kind for kind, name in
               re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, proofs = {}, {}
    with Apk.current() as apk:
        assets = read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))
        for name in (*TABLES, 'item_count_limit'):
            entry, = [row for row in assets if row['path'].casefold().endswith('/' + name + '.g.bytes')]
            obj = apk.asset(entry['bundle'], '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, parsers[name])
            proofs[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=parsers[name])
    common = code / 'common-source/Common'
    types = enum_names(common / 'ItemType.cs')
    qualities = enum_names(common / 'Quality.cs')
    source_types = enum_names(common / 'ItemSourceType.cs')
    material_types = enum_names(common / 'MaterialDungeonType.cs')
    stage_types = enum_names(common / 'MapEntityWorldStageType.cs')
    if enum_names(common / 'StageResetType.cs').get(0) != 'None':
        raise ValueError('Review the original repeatable stage source boundary')
    settings = tables['game_settings']
    special = set(settings['EquipTypes']) | set(settings['MonsterSkillTypes']) | set(settings['SkillPieceTypes'])
    special |= set(settings['HomeDecorationTypes']) | set(settings['AppearanceTypes']) | set(settings['SkillTypes'])
    branches = {'Gem', 'CommonItemPiece', 'CommonEquipPiece', 'RandomTreasurePiece', 'Treasure', 'TreasurePiece',
                'Cooking', 'EntitySkill', 'Pet', 'LegionHangUpMaterial', 'SkillSkin', 'WrapItem', 'EquipAttributeReplaceItem'}
    special |= {number for number, name in types.items() if name in branches}
    items = [row for row in tables['item'] if row['ClassId'] in wanted]
    if {row['ClassId'] for row in items} != wanted or any(row['CanUse'] or row['ItemType'] in special for row in items):
        raise ValueError('Bind the original specialized workbench item-detail factory branch')
    manager = (common / 'ItemSourceDataManager.cs').read_text('utf-8-sig')
    register = original_method(manager, 'private void Register(')
    actual = [kind or 'ItemSourceConfigAgent' for kind, _ in
              re.findall(r'BindAgent\(new (\w+)\(\)\)|BindAgent\((mDefaultAgent)\)', register)]
    if actual != list(AGENTS) or register.index('foreach (int ignoreItemId in IgnoreItemIds)') < register.index('BindAgent(new ItemSourceNationShopAgent())'):
        raise ValueError('Review the original source registration and ignore-removal sequence')
    records = verified_source_rows(tables, wanted, settings, types, source_types,
                                   enum_names(common / 'AchievementType.cs'))
    keys, definitions = {'{0}'}, []
    output_groups = settings['OutputAdditionSetting']['ItemOutputGroupTypeDict'] or {}
    for row in items:
        item = row['ClassId']
        group = output_groups.get(item, output_groups.get(str(item)))
        definition = dict(ClassId=item, RawIcon=row['RawIcon'], IconEffect=row['IconEffect'], Quality=row['Quality'],
            ItemType=row['ItemType'], CanOverlap=row['CanOverlap'], ShowPlayerItemCount=row['ShowPlayerItemCount'],
            ShowUseDetail=row['ShowUseDetail'], NameKey=f'item_{item}_name', DescriptionKey=f'item_{item}_desc',
            FunctionDescriptionKey=f'item_{item}_func_desc', TypeKey='ItemType.' + types[row['ItemType']],
            HasOutputAdditionGroup=group is not None, OutputGroup=group)
        definitions.append(definition)
        keys.update(definition[key] for key in ('NameKey', 'DescriptionKey', 'FunctionDescriptionKey', 'TypeKey'))
        keys.add('Quality.' + qualities[row['Quality']])
    for record in records:
        for row in record['Rows']:
            kind = source_types[row['Type']]
            keys.add('ItemSourceType.' + kind)
            if kind == 'FurnitureHangUp':
                keys.add('FurnitureSourceTitle_' + row['Parameter'])
            elif kind == 'NormalMaterial':
                keys.add('ItemSourceType.NormalMaterial_' + material_types[int(row['Parameter'])])
    keys.update('ItemInfoDialog.Limit.' + name for name in enum_names(common / 'ItemSourceLimitCode.cs').values())
    locations = [row for row in tables['item_map_location'] if row['ItemId'] in wanted]
    for row in locations:
        kind = stage_types[row['Data']['StageType']]
        keys.update(f'MapResource_{kind}_{area["MapClassId"]}' for area in row['Data']['AreaDatas'])
    texts, language_inputs = language(keys, source)
    if any(row['NameKey'] not in texts for row in definitions):
        raise ValueError('Current original workbench item names are missing')
    inputs.update(language_inputs)
    block_ids = {row['BlockCondition'] for record in records for row in record['Rows'] if row['BlockCondition'] > 0}
    conditions = {row['ClassId']: row for row in tables['conditions']}
    pending = list(block_ids)
    for row in tables['quick_buy']:
        if row['ItemId'] in wanted and row['Condition']:
            pending.extend(row['Condition'].get('Ids') or [])
    included = set()
    while pending:
        key = pending.pop()
        if key in included:
            continue
        included.add(key)
        pending.extend(conditions[key]['Condition'].get('Ids') or [])
    payload = dict(manifest=source.version, Items=definitions, VerifiedSources=records,
        VerifiedSourceFreeItems=[row['ItemId'] for row in records if not row['Rows']],
        MapLocations=locations, CountLimits=[row for row in tables['item_count_limit'] if row['ClassId'] in wanted],
        MergeRules=[row for row in tables['item_merge'] if row['ProductId'] in wanted],
        QuickBuys=[row for row in tables['quick_buy'] if row['ItemId'] in wanted],
        Conditions=[row for row in tables['conditions'] if row['ClassId'] in included],
        SourceSettings=dict(BagualuItemId=settings['BagualuItemId']),
        Texts=[dict(Key=key, Value=texts[key]) for key in sorted(texts)])
    consumed = [common / (name + '.cs') for name in ('ItemSourceDataManager', 'IItemSourceAgent', 'ItemSourceData', 'ItemSourceBlockData',
        'ItemMapLocationInfoParser', 'ItemType', 'ItemSourceType', 'ItemSourceLimitCode', 'MaterialDungeonType',
        'MapEntityWorldStageType', 'StageResetType', 'RewardRuleInfoParser', 'RandomRewardInfoParser',
        'RandomItemRangeTreasureGachaSelector', 'RandomItemRangeProfessionSkillSelector', 'LanguageUtils')]
    for name in AGENTS:
        path = common / (name + '.cs')
        consumed.append(path if path.is_file() else code / 'common-source' / (name + '.cs'))
    consumed.append(code / 'client-source/ItemDetailDialogFactory.cs')
    consumed.extend(code / 'client-source' / ('ClientItemSource' + name + 'Handler.cs') for name in
        ('QuickBuy', 'ItemMerge', 'NormalMaterial', 'FurnitureHangUp', 'DelegateTask', 'MapResource', 'FantasyLadder'))
    for name, text in constructors.sources.items():
        if not text:
            continue
        path = constructors.source_root / (name + '.cs')
        consumed.append(path if path.is_file() else constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs'))
    inputs.update(source.verify_code_files(consumed))
    for path in (Path(__file__), ROOT / 'scripts/item_source_projection.py', ROOT / 'scripts/item_source_analysis.py',
                 ROOT / 'scripts/official_tables.py', ROOT / 'scripts/prepare_treasure_item_sources.py',
                 ROOT / 'scripts/prepare_workbench_item_source_reference.py', ROOT / 'scripts/test_workbench_item_details.ps1',
                 ROOT / 'scripts/fixtures/workbench_item_details_validation.cs',
                 ROOT / 'scripts/fixtures/workbench_item_source_reference_ports.cs'):
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    raw = (json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    meta = ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:workbench-item-details').hexdigest()
            + '\nTextScriptImporter:\n  externalObjects: {}\n').encode()
    outputs = {DATA: raw, Path(str(DATA) + '.meta'): meta}
    proof = dict(manifest=source.version, inputs=inputs, tables=proofs,
        outputs={path.relative_to(ROOT).as_posix(): sha(data) for path, data in outputs.items()},
        absent_text_keys=sorted(keys - texts.keys()),
        scope='Complete current item definitions and original source order for all workbench material and gift reward IDs consumed by the existing rule owners. Source limits, output additions, native dialogs and destination gameplay are separate runtime integration requirements.')
    outputs[RECEIPT] = (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode()
    if reference_work:
        work = reference_work.resolve()
        if not work.is_relative_to(ROOT / 'output/validation') or not (work / '.zjcs-validation.json').is_file():
            raise ValueError('Use an owned reference directory')
        (work / 'workbench-source-reference-tables.json').write_text(json.dumps(dict(tables=tables, proofs=proofs), ensure_ascii=False), 'utf8')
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
                raise ValueError('Original workbench item details differ: ' + str(path))
        else:
            if path != RECEIPT and path.is_file() and path.read_bytes() != raw and sha(path.read_bytes()) != previous.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another workbench item-data edit: ' + str(path))
            write_output(path, raw)
    print('WORKBENCH_ITEM_DETAILS_VERIFIED')
