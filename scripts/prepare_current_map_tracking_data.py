"""Extract current native tables consumed by shared tracking services."""
from official_source import current_version
import json
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors
from current_native_apk import CurrentNativeApk
from native_spine_assets import sha
from prepare_current_map_root_views import meta

DEST = ROOT / 'unity/Assets/Official/World/Shared/MapTrackingDataCurrent/Resources/MapTracking/data.json'
RECEIPT = ROOT / 'assets/reference/official-map/current-map-tracking-data-source-manifest.json'


def prepare():
    source = OfficialSource()
    if source.version != current_version(): raise ValueError('Pinned current source required')
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    inputs, tables, binary = {}, [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def table(bundle, name, kind, decode=True):
            obj = apk.asset(bundle, '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables.append(dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=kind))
            if name != 'item' and name != 'entity_extend_parameter':
                target = DEST.parent / 'Configuration' / (name + '.g.bytes')
                target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(raw); meta(target)
                binary.append(dict(Config=kind.removeprefix('Tb'), OriginalPath='Config/Luban/' + ('Map/' if bundle.endswith('_map') else '') + name + '.g.bytes', Resource='MapTracking/Configuration/' + name + '.g', Sha256=sha(raw)))
            return constructors.table(raw, kind) if decode else None
        items = table('config_luban', 'item', 'TbItemInfo')
        monsters = table('config_luban', 'monster', 'TbMonsterInfo')
        table('config_luban', 'stage_monster', 'TbStageMonsters', False)
        locations = table('config_luban_map', 'item_entity_location', 'TbItemEntityLocationInfo')
        item_map = table('config_luban_map', 'item_map_location', 'TbItemMapLocationInfo')
        table('config_luban_map','map_entity_function_disable','TbMapEntityFunctionDisableInfo')
        table('config_luban_map','map_area','TbMapAreaInfo')
        table('config_luban_map','map_logic_entity_tag','TbMapLogicEntityTagInfo')
        table('config_luban_map','world_stage_type_forest','TbWorldStageTypeForestInfo')
        table('config_luban_map','entity_map_display_action','TbEntityMapDisplayActionInfo',False)
        table('config_luban_map','map_periodicity_interaction','TbMapPeriodicityInteractionInfo',False)
        table('config_luban','reward_rule','TbRewardRuleInfo',False)
        table('config_luban','monster_reward','TbMonsterRewardInfo',False)
        table('config_luban','random_reward','TbRandomRewardInfo',False)
        monster_map = apk.asset('config_mapinfowrap', '/monster_mapInfo.g.bytes')
        monster_map_raw = monster_map.read().m_Script.encode('utf8', 'surrogateescape')
        monster_map_target = DEST.parent / 'Configuration/monster_mapInfo.g.bytes'
        monster_map_target.write_bytes(monster_map_raw); meta(monster_map_target)
        tables.append(dict(source=apk.provenance(monster_map), payload_sha256=sha(monster_map_raw),
                           constructor='MonsterMapInfo'))
        binary.append(dict(Config='MonsterMapInfo', OriginalPath='Config/MapInfoWrap/monster_mapInfo.g.bytes',
                           Resource='MapTracking/Configuration/monster_mapInfo.g', Sha256=sha(monster_map_raw), ParsePhase=4))
        extensions = table('config_luban_map', 'entity_extend_parameter', 'TbEntityExtendParameterInfo')
        tasks = table('config_luban_map', 'map_region_task', 'TbMapRegionTaskInfo')
        wanted = {row['ItemId'] for row in locations + item_map}
        selected = [{key: row[key] for key in ('ClassId', 'RawIcon', 'ItemType', 'AgioItemId', 'Quality', 'IconEffect', 'CanOverlap')} for row in items if row['ClassId'] in wanted]
        # ItemInfo.GetIconPath uses PartInfo only for appearance part items. Such
        # items need that existing appearance service, never a raw-icon shortcut.
        payload = dict(Manifest=source.version, Items=selected,
            Monsters=[{key: row[key] for key in ('Id','IconId','MonsterType','TempEntityId','MonsterArrayType')} for row in monsters],
            ItemLocations=locations, ItemMapLocations=item_map,
            Extensions=[{key: row[key] for key in ('EntityClassId','Icon','CompleteState')} for row in extensions],
            RegionTasks=tasks, Configuration=binary)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    sources = [code / folder / (name + '.cs') for name in constructors.sources
        for folder in ('common-source/Common','common-source/Common.LubanGen') if (code / folder / (name + '.cs')).is_file()]
    sources += [code / 'common-source/Common' / (name + '.cs') for name in ('ItemInfoParser','ItemInfo','MapRegionInfoParser','EnumExt','LanguageUtils','FormulaHandler',
        'StageMonsters','StageMonstersParser','TbStageMonsters','MonsterMapInfo','MonsterMapInfoParser')]
    inputs.update(source.verify_code_files(list(dict.fromkeys(sources))))
    inputs['scripts/prepare_current_map_tracking_data.py'] = sha((ROOT / 'scripts/prepare_current_map_tracking_data.py').read_bytes())
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_text(json.dumps(payload, ensure_ascii=False, indent=2)+'\n','utf8',newline='\n')
    for path in (DEST.parent.parent.parent, DEST.parent.parent, DEST.parent, DEST): meta(path)
    outputs = [DEST, Path(str(DEST) + '.meta')]
    outputs.extend(p for p in (DEST.parent / 'Configuration').rglob('*') if p.is_file())
    outputs.extend(Path(str(p) + '.meta') for p in (DEST.parent.parent.parent, DEST.parent.parent, DEST.parent, DEST.parent / 'Configuration')
        if Path(str(p) + '.meta').is_file())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version, inputs=inputs,tables=tables,
        outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in outputs}),ensure_ascii=False,indent=2)+'\n','utf8')
    print('Extracted original tracking rows:', len(selected), 'items,', len(monsters), 'monsters,', len(tasks), 'region tasks', flush=True)


if __name__ == '__main__': prepare()
