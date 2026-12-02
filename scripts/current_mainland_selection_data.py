"""Decode the exact mainland UI inputs from the fixed official source."""
import hashlib
import json
from pathlib import Path
import re

from official_manifest import read_asset_manifest
from official_tables import Constructors


def decode(apk):
    code = apk.source.prepared_path / 'official-code'
    constructors = Constructors(code)
    def parameter(value):
        # Newtonsoft accepts the official unquoted integer-member names.
        # Quote only those names, then require strict JSON and numeric fields.
        normalized = re.sub(r'([{,]\s*)([A-Za-z_]\w*)(\s*:)', r'\1"\2"\3', value)
        result = json.loads(normalized)
        if not isinstance(result, dict) or any(not isinstance(v, int) or isinstance(v, bool) for v in result.values()):
            raise ValueError('Review original mainland achievement parameter syntax')
        return result
    tables = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    manifest = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
    proofs = {}
    def load(name):
        row, = [row for row in manifest if row['path'].endswith('/' + name + '.g.bytes')]
        obj = apk.asset(row['bundle'], '/' + name + '.g.bytes')
        proofs[name] = dict(asset=row, source=apk.provenance(obj), raw_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
        return constructors.table(obj.read().m_Script.encode('utf8', 'surrogateescape'), tables[name])
    settings = load('game_settings')
    food, = [row for row in load('item') if row['ClassId'] == settings['FoodId']]
    food_asset, = [row for row in manifest if row['address'] == 'Assets/Image/' + food['RawIcon']]
    worlds = load('map_world')
    regions = load('map_region')
    alone = load('map_world_alone')
    map_infos = load('map')
    info_by_id = {row['ClassId']: row for row in map_infos}
    achievements = load('achievement')
    initial_regions = sorted(row['Region'] for row in regions if row['ClassId'] == settings['DefaultMapClassId'])
    if settings['DefaultMapClassId'] != 10 or initial_regions != [0, 1, 2, 3, 4]:
        raise ValueError('Review the confirmed initial-island bootstrap against changed original regions')
    # Keep condition objects, map type/order and default entry IDs directly;
    # accessibility cannot be inferred from an unlocked/visited-map shortcut.
    projected = [dict({name: row[name] for name in ('ClassId', 'AccessibleCondition', 'DefEntryId', 'Type', 'Order', 'GmOnly')},
        **{name: info_by_id[row['ClassId']][name] for name in ('ShowNewOnMapUI', 'MapGroupId', 'MapTagId', 'NextMapClassId')}) for row in worlds]
    required = {10, 11, 12, 13, 14}
    if not required.issubset({row['ClassId'] for row in projected}):
        raise ValueError('Resolve all original mainland first-world map definitions')
    sources = apk.source.verify_code_files([
        code / 'common-source/Common/Player.cs', code / 'common-source/Common/ItemInfo.cs', code / 'common-source/Common/MapWorldActivedCondition.cs',
        code / 'common-source/Common/Formula.cs', code / 'client-source/WorldMapPanel.cs',
        code / 'client-source/WorldMapBase.cs', code / 'client-source/HomeToMapNode.cs', code / 'common-source/MapUtils.cs',
        code / 'common-source/NewFunctionManager.cs', code / 'common-source/Common/MapInfo.cs',
        code / 'common-source/Common/MapWorldAloneInfo.cs', code / 'common-source/Common/FormulaHandler.cs',
        code / 'common-source/Common/AchievementDataKeyMapGalaxyLayer.cs'])
    data = dict(Manifest=apk.version, FoodId=settings['FoodId'], FoodIcon=food['RawIcon'], FoodAssetPath=food_asset['path'], FoodAssetGuid=food_asset['guid'], FoodHasAutoIncrease=any(row['_type'] == 'ItemEffectAutoIncrease' for row in (food['Effects'] or [])), DefaultMapClassId=settings['DefaultMapClassId'],
        DefaultMapOrder=settings['DefaultMapOrder'], InitialMapRegions=initial_regions,
        MapSelectUI=settings['MapSelectUI'], Worlds=projected,
        AloneWorlds=[{key: row[key] for key in ('AloneMapEntryId', 'FinishRewardConditionId')} for row in alone],
        MapInfos=[{key: row[key] for key in ('ClassId', 'MapGroupId', 'MapTagId', 'MapType')} for row in map_infos],
        GalaxyAchievementKeys=[dict(Group=row['Group'], **parameter(row['GroupParams'])) for row in achievements if row['AchievementType'] == 31],
        MapProgressAchievements=[dict(Id=row['Id'], Group=row['Group'], CycleCount=row['CycleCount'],
            CycleIncrementParams=row['CycleIncrementParams'], **parameter(row['CompleteParams']))
            for row in sorted(achievements, key=lambda value: value['Id']) if row['AchievementType'] == 53])
    return data, dict(tables=proofs, original_sources=sources)
