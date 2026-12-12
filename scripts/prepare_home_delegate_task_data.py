"""Decode official delegate definitions, referenced conditions and world eligibility.

This prepares inputs for the native task owner; it never creates task instances,
refreshes a save, or substitutes unsupported acquisition conditions.
"""
from official_source import current_version
import argparse
import hashlib
import json
import msgpack
from pathlib import Path
import re

from official_apk import Apk, ROOT
from official_tables import Constructors
from official_manifest import read_asset_manifest
from prepare_home_income_item_details import encode, write_generated
from prepare_home_mainline_task_data import read_texts

OUTPUT = ROOT / 'unity/Assets/Game/Resources/Home/home-delegate-task-data.json'
RECEIPT = ROOT / 'assets/reference/home-delegate-task-data-source-manifest.json'
TABLES = {'task', 'game_settings', 'conditions', 'reward_rule', 'level_number', 'rule_tip', 'map_world', 'map_region'}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(rows, key):
    result = {}
    for row in rows:
        identity = row[key]
        if identity in result:
            raise ValueError('Duplicate original identity: ' + str(identity))
        result[identity] = row
    return result


def dependencies(tasks, conditions, reward_rules, level_numbers):
    """Resolve every branch, independent of the current player's visibility."""
    condition_rows = unique(conditions, 'ClassId')
    rule_rows, rule_keys = {}, set()
    for row in reward_rules:
        key = (row['Id'], row['Order'])
        if key in rule_keys:
            raise ValueError('Duplicate original reward identity: ' + str(key))
        rule_keys.add(key)
        rule_rows.setdefault(row['Id'], []).append(row)
    number_rows = unique(level_numbers, 'Id')
    selected, visiting = set(), set()

    def visit(value):
        if value is None:
            return
        if value['_type'] not in ('CompositeAndCondition', 'CompositeOrCondition'):
            return
        for identity in value['Ids']:
            if identity in visiting:
                raise ValueError('Cyclic original condition: ' + str(identity))
            if identity in selected:
                continue
            if identity not in condition_rows:
                raise ValueError('Missing original condition: ' + str(identity))
            visiting.add(identity)
            visit(condition_rows[identity]['Condition'])
            visiting.remove(identity)
            selected.add(identity)

    task_rows = unique(tasks, 'ClassId')
    rule_ids = set()
    for row in task_rows.values():
        for name in ('AcquestCondition', 'DisplayCondition', 'FinishCondition'):
            visit(row[name])
        for name in ('RewardRuleId', 'RewardRuleIdWithProbability'):
            rule_ids.update(row[name] or [])
    rules = []
    number_ids = set()
    for identity in sorted(rule_ids):
        if identity not in rule_rows:
            raise ValueError('Missing original reward rule: ' + str(identity))
        for row in sorted(rule_rows[identity], key=lambda value: (value['Order'] == -1, value['Order'])):
            visit(row['Condition'])
            for name in ('LevelCountId', 'SubRankCountId'):
                number_ids.update(row[name] or [])
            rules.append(row)
    numbers = []
    for identity in sorted(number_ids):
        if identity not in number_rows:
            raise ValueError('Missing original reward scaling: ' + str(identity))
        numbers.append(number_rows[identity])
    # Preserve original table order: runtime group order is not numeric ID order.
    return dict(tasks=tasks,
                conditions=[row for row in conditions if row['ClassId'] in selected],
                rewardRules=rules, levelNumbers=numbers)


def monster_locations(raw):
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise ValueError('Duplicate original monster map key: ' + str(key))
            result[key] = value
        return result
    original = msgpack.unpackb(raw, raw=False, strict_map_key=False, object_pairs_hook=pairs)
    if not isinstance(original, list) or len(original) != 1 or not isinstance(original[0], dict):
        raise ValueError('Review the original MonsterMapInfo formatter')
    result = []
    for monster, maps in original[0].items():
        if type(monster) is not int or monster <= 0 or not isinstance(maps, dict):
            raise ValueError('Invalid original monster identity or public-map dictionary')
        locations = []
        for identity, areas in maps.items():
            if type(identity) is not int or identity <= 0 or not isinstance(areas, list) or any(type(area) is not int or area < 0 for area in areas):
                raise ValueError('Invalid original monster map or area set')
            if len(areas) != len(set(areas)):
                raise ValueError('Duplicate original monster area')
            locations.append(dict(MapClassId=identity, Areas=areas))
        result.append(dict(MonsterId=monster, Maps=locations))
    return result


def build():
    with Apk.current() as apk:
        if apk.version != current_version():
            raise ValueError('Review delegate definitions before changing the fixed source')
        code = apk.source.prepared_path / 'official-code'
        constructors = Constructors(code)
        mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
            r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
        tables, proofs = {}, {}
        manifest = read_asset_manifest(apk.source.manifest_bytes('DefaultPackage', apk.archive))
        selected = {}
        for name in TABLES:
            rows = [row for row in manifest if row['path'].casefold().endswith('/' + name + '.g.bytes')]
            if len(rows) != 1:
                raise ValueError('The original delegate table is absent or ambiguous: ' + name)
            selected[name] = rows[0]
        for bundle in sorted({row['bundle'] for row in selected.values()}):
            objects = {path.casefold(): obj for path, obj in apk.container(bundle)}
            for name, row in sorted(selected.items()):
                if row['bundle'] != bundle:
                    continue
                obj = objects[row['path'].casefold()].deref()
                raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
                tables[name] = constructors.table(raw, mapping[name])
                proofs[name] = dict(source=apk.provenance(obj), payload_sha256=digest(raw),
                                    constructor=mapping[name])
        if tables.keys() != TABLES:
            raise ValueError('Missing delegate tables: ' + repr(TABLES - tables.keys()))
        tasks = [row for row in tables['task'] if row['TaskType'] == 6]
        if not tasks:
            raise ValueError('The selected source has no delegate definitions')
        data = dependencies(tasks, tables['conditions'], tables['reward_rule'], tables['level_number'])
        data.update(manifest=apk.version, taskSettings=tables['game_settings']['TaskSettings'])
        monster = []
        for obj in apk.objects('defaultpackage_assets_config_mapinfowrap.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            value = obj.read()
            if value.m_Name not in ('monster_mapInfo.g', 'monster_mapInfo.g.bytes'):
                continue
            raw = value.m_Script.encode('utf8', 'surrogateescape')
            monster.append(monster_locations(raw))
            proofs['monster_map_info'] = dict(source=apk.provenance(obj), payload_sha256=digest(raw),
                                             formatter='MonsterMapInfoFormatter')
        if len(monster) != 1:
            raise ValueError('The original public monster map payload is absent or ambiguous')
        data.update(worldMaps=tables['map_world'], worldRegions=tables['map_region'], monsterAreas=monster[0])
        tips = sorted((row for row in tables['rule_tip'] if row['RuleKey'] == 'CommissionTaskRule'),
                      key=lambda row: row['Order'])
        if not tips or tips[0]['Order'] != 0 or len({row['Order'] for row in tips}) != len(tips):
            raise ValueError('Original commission rules have no unique title and body order')
        data['ruleTips'] = tips
        keys = {f'task_{row["ClassId"]}_{suffix}' for row in tasks for suffix in ('title', 'progress')}
        keys.update(f'rule_tip_{row["RuleKey"]}_{row["Order"]}' for row in tips)
        texts, language = {}, {}
        for name in ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
                     'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile'):
            verified = apk.reader.read('WwiseBnk', name)
            texts.update(read_texts(verified.data, keys))
            language[name] = dict(source=dict(verified.provenance), payload_sha256=digest(verified.data))
        if keys - texts.keys():
            raise ValueError('Original delegate text is absent: ' + repr(sorted(keys - texts.keys())[:12]))
        data['texts'] = [dict(key=key, text=value) for key, value in sorted(texts.items())]
        sources = []
        for name, text in constructors.sources.items():
            if not text:
                continue
            path = constructors.source_root / (name + '.cs')
            if not path.is_file():
                path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
            sources.append(path)
        sources.extend(code / 'common-source/Common' / name for name in (
            'TaskInfoParser.cs', 'TaskInfoUtils.cs', 'LanguageUtils.cs', 'RewardRuleInfoParser.cs', 'LevelNumberParser.cs',
            'PlayerTaskRecordData.cs', 'PlayerTaskRecordDataWrap.cs', 'RuleTipInfoParser.cs', 'TaskRefreshUtils.cs',
            'PlayerTaskData.cs', 'TaskState.cs', 'MonsterMapInfo.cs', 'MonsterMapInfoParser.cs',
            'MapRegionEntityInfoManager.cs', 'MapRegionInfoParser.cs', 'Player.cs',
            'PlayerTaskDataWrap.cs', 'PlayerTaskDataUtils.cs', 'PlayerTaskComparer.cs', 'JsonUtils.cs',
            'HandInItemCondition.cs', 'GameMonsterDestroyCondition.cs', 'MultiSubmitTaskParam.cs', 'RandomRewardTaskParam.cs', 'ItemDropInfo.cs', 'GameUtilsHandler.cs'))
        sources.append(code / 'common-source/MessagePack.Formatters.Common/MonsterMapInfoFormatter.cs')
        provenance = apk.source.verify_code_files(sources)
        metadata = code / 'global-metadata.dat'
        code_receipt = json.loads((apk.source.prepared_path / 'code-manifest.json').read_bytes())
        if digest(metadata.read_bytes()) != code_receipt['metadata_sha256']:
            raise ValueError('Original IL2CPP metadata differs from its extraction receipt')
        provenance[metadata.relative_to(ROOT).as_posix()] = digest(metadata.read_bytes())
        for path in (Path(__file__), ROOT / 'scripts/official_tables.py', ROOT / 'scripts/official_source.py', ROOT / 'scripts/official_manifest.py'):
            provenance[path.relative_to(ROOT).as_posix()] = digest(path.read_bytes())
        raw = encode(data)
        receipt = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                       tables=proofs, language=language, inputs=provenance,
                       runtime_bindings={name: digest((ROOT / name).read_bytes()) for name in (
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskData.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskDailyRecord.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskConditions.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskRefresh.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskSession.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskWorldData.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskStatus.cs',
                           'unity/Assets/Game/Runtime/Offline/Progression/OfflineTaskParameters.cs',
                           'unity/Assets/Game/Runtime/Offline/Progression/OfflineRewardDropPreview.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskRewardPreview.cs',
                           'unity/Assets/Game/Runtime/Offline/HomeHudUI/OfflineHomeDelegateTaskRewards.cs',
                           'unity/Assets/Game/Runtime/Offline/Progression/OfflineWorldRegionVisibility.cs',
                           'unity/Assets/Game/Runtime/Offline/Progression/OfflineTransactionRandom.cs')},
                       output=dict(path=OUTPUT.relative_to(ROOT).as_posix(), sha256=digest(raw)),
                       scope='Original delegate definitions, acquisition condition closure, reward scaling and public-monster/map-region inputs. '
                             'Native UI, instance transactions, refresh, progress and claiming remain separate runtime work.')
        return raw, encode(receipt)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    raw, receipt = build()
    if args.check:
        if OUTPUT.read_bytes() != raw or RECEIPT.read_bytes() != receipt:
            raise ValueError('Original delegate input proof differs')
    else:
        write_generated(OUTPUT, raw)
        write_generated(RECEIPT, receipt)
        write_generated(OUTPUT.with_name(OUTPUT.name + '.meta'),
                        ('fileFormatVersion: 2\nguid: ' + hashlib.md5(b'zjcs:home-delegate-task-data').hexdigest() + '\n').encode())
    print('HOME_DELEGATE_TASK_INPUTS_VERIFIED')
