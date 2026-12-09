"""Project every original formula source after excluding other source agents."""
import hashlib
import json
from pathlib import Path
import re
import uuid

from official_apk import Apk, ROOT
from official_tables import Constructors
from prepare_home_income_item_details import TABLES, source_free_items
from prepare_pet_item_detail_native import enum_names
from item_source_projection import verified_source_rows

DEST = ROOT / 'unity/Assets/Game/Resources/Cooking/cooking-formula-sources-current.json'
RECEIPT = ROOT / 'assets/reference/cooking-formula-sources-source-manifest.json'


def build():
    with Apk.current() as apk:
        code = apk.source.prepared_path / 'official-code'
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
                    raise ValueError('Ambiguous original source table: ' + name)
                raw = value.m_Script.encode('utf8', 'surrogateescape')
                tables[name] = constructors.table(raw, mapping[name])
                proofs[name] = dict(source=apk.provenance(obj), payload_sha256=hashlib.sha256(raw).hexdigest(), constructor=mapping[name])
        if set(tables) != set(TABLES):
            raise ValueError('Restore complete source-agent inputs')
        common = code / 'common-source/Common'
        types = enum_names(common / 'ItemType.cs')
        source_types = enum_names(common / 'ItemSourceType.cs')
        achievements = enum_names(common / 'AchievementType.cs')
        formula_type = next(number for number, name in types.items() if name == 'CookingFormula')
        cooking_path = ROOT / 'unity/Assets/StreamingAssets/Cooking/cooking.json'
        cooking = json.loads(cooking_path.read_bytes())
        if cooking['manifest'] != apk.version:
            raise ValueError('Use the selected original cooking input')
        ids = {row['id'] for row in cooking['items'] if row['itemType'] == formula_type}
        settings = tables['game_settings']
        free = source_free_items(tables, ids, settings, types)
        records = verified_source_rows(tables, ids - set(free), settings, types, source_types, achievements)
        records.extend(dict(ItemId=item, Rows=[]) for item in free)
        for row in records:
            if any(source_types[source['Type']] != 'DelegateTask' for source in row['Rows']):
                raise ValueError('Bind additional original formula source handlers: ' + str(row))
        payload = dict(Manifest=apk.version, Sources=sorted(records, key=lambda row: row['ItemId']))
        consumed = [Path(__file__), ROOT / 'scripts/item_source_projection.py', ROOT / 'scripts/item_source_analysis.py',
            ROOT / 'scripts/prepare_home_income_item_details.py', cooking_path,
            ROOT / 'assets/reference/current-cooking-data-source-manifest.json']
        consumed += [common / name for name in ('ItemType.cs', 'ItemSourceType.cs', 'AchievementType.cs', 'ItemSourceDataManager.cs',
            'ItemSourceConfigAgent.cs', 'ItemSourceCookingAgent.cs', 'ItemSourceItemMergeAgent.cs', 'ItemSourceNationShopAgent.cs')]
        consumed += [code / 'client-source' / name for name in ('ClientItemSourceDelegateTaskHandler.cs', 'TaskPanelNavigateHandler.cs')]
        consumed += [code / 'common-source/ItemSourceTradingPostAgent.cs']
        # The shared exclusion checks rely on each agent's actual generation
        # branches and registration order, including the late agents after ignore.
        consumed += [code / 'common-source' / name for name in (
            'ItemSourceQuickBuyAgent.cs', 'Common/ItemSourceGachaAgent.cs', 'Common/ItemSourceChestGachaAgent.cs',
            'Common/ItemSourceStageAgent.cs', 'Common/ItemSourceMapResourceAgent.cs', 'Common/ItemSourceWorldExploreTreasureAgent.cs',
            'Common/ItemSourcePetGachaAgent.cs', 'Common/ItemSourceLegionAgent.cs', 'ItemSourceArenaSeasonLimitedTreasureAgent.cs',
            'Common/TreasureInfoParser.cs', 'Common/RandomRewardInfoParser.cs', 'Common/RewardRuleInfoParser.cs',
            'Common/RandomItemRangeTreasureGachaSelector.cs', 'Common/RandomItemRangeProfessionSkillSelector.cs',
            'Common/StageInfoParser.cs', 'Common/ItemMapLocationInfoParser.cs')]
        for name in constructors.sources:
            path = constructors.source_root / (name + '.cs')
            consumed.append(path if path.is_file() else constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs'))
        inputs = apk.source.verify_code_files([path for path in consumed if path.is_relative_to(code)])
        inputs.update({path.relative_to(ROOT).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in consumed if not path.is_relative_to(code)})
        raw = (json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
        meta = ('fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:cooking-formula-sources-current').hex + '\n').encode()
        outputs = {DEST: raw, Path(str(DEST) + '.meta'): meta}
        record = dict(manifest=apk.version, inputs=inputs, tables=proofs,
            outputs={path.relative_to(ROOT).as_posix(): hashlib.sha256(value).hexdigest() for path, value in outputs.items()},
            scope='Complete current cooking-formula source rows; actual delegate-task eligibility and navigation remain with the shared scene owner.')
        outputs[RECEIPT] = (json.dumps(record, ensure_ascii=False, indent=2) + '\n').encode()
        return outputs


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    previous = json.loads(RECEIPT.read_bytes()).get('outputs', {}) if RECEIPT.is_file() else {}
    for path, raw in build().items():
        if args.check:
            if not path.is_file() or path.read_bytes() != raw:
                raise ValueError('Original formula sources differ: ' + str(path))
        else:
            if path != RECEIPT and path.is_file() and path.read_bytes() != raw \
                    and hashlib.sha256(path.read_bytes()).hexdigest() != previous.get(path.relative_to(ROOT).as_posix()):
                raise ValueError('Preserve another formula source edit: ' + str(path))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    print('Verified complete original cooking-formula sources', flush=True)
