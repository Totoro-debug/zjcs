"""Project current properties and skill bindings for the existing Map16 battle closure."""
import argparse
import json
import re
from pathlib import Path

from official_source import ROOT, OfficialSource
from current_native_apk import CurrentNativeApk
from official_tables import Constructors
from prepare_unity_character_catalog import decode_level_props
from prepare_unity_map10_battle_data import collect_monster_rosters, json_bytes
from prepare_unity_map16_battle_runtime import level_prop_payload
from prepare_unity_map16_battle_data import sha


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    official = OfficialSource()
    code = official.prepared_path / 'official-code'
    constructors = Constructors(code)
    folder = work / 'map16-battles-current'
    source_raw = (folder / 'map16-battles-source.json').read_bytes()
    source_plan = json.loads((folder / 'source-plan.json').read_bytes())
    assert sha(source_raw) == source_plan['output']['sha256']
    source = json.loads(source_raw)
    assert source['manifest'] == official.version
    stages, scenes = source['stages'], source['battleScenes']
    arrays = {int(key): value for key, value in source['monsterArrays'].items()}
    original_inputs = []
    with CurrentNativeApk(official.prepared_path / 'native-conversion', official.version) as apk:
        def table(name, kind):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            original_inputs.append(dict(apk.provenance(obj), asset=name + '.g.bytes', payload_sha256=sha(raw), object_sha256=sha(obj.get_raw_data())))
            return constructors.table(raw, kind)
        monsters = table('monster_group', 'TbMonsterGroupInfo')
        roles = table('role_prop_group', 'TbRolePropGroupInfo')
        skills = table('skill', 'TbSkillInfo')
        items = table('item', 'TbItemInfo')
        group_keys = {(int(monster), int(row['MonsterGroupNo'])) for row in stages
                      for wave in (row.get('WaveMonsterIds') or [])
                      for monster in (wave if isinstance(wave, list) else str(wave).split())}
        selected_monsters = [row for row in monsters if (int(row['MonsterId']), int(row['GroupNo'])) in group_keys]
        prop_ids = {int(row['PropCfg']['PropGroupId']) for row in selected_monsters}
        selected_roles = [row for row in roles if int(row['ID']) in prop_ids]
        assert {int(row['ID']) for row in selected_roles} == prop_ids
        levels = {int(row['LevelPropID']) for row in selected_roles}
        levels.update(int(row['ExtraLevelPropID']) for row in selected_roles if row.get('ExtraLevelPropID'))
        raw, origin = level_prop_payload(apk)
        # The shared historical reader verifies the bank against apk.source's
        # selected manifest, but labels its receipt with its old module constant.
        origin['manifest'] = official.version
        original_inputs.append(origin)
        props = decode_level_props(raw, levels)
    property_path = code / 'common-source/Common/PropType.cs'
    property_ids = {name: int(value) for name, value in re.findall(r'\b(\w+)\s*=\s*(\d+)', property_path.read_text(encoding='utf-8-sig'))}
    assert property_ids['MaxHp'] == 3 and property_ids['Attack'] == 1
    rosters = collect_monster_rosters(stages, arrays, scenes,
        dict(tables=dict(monster_group=selected_monsters, role_prop_group=selected_roles), props=props),
        dict(item=items), skills, {str(int(row['EcEntityId'])): row for row in skills if int(row.get('EcEntityId', 0)) > 0},
        property_ids, allow_unused_monster_ids=True)
    payload = dict(manifest=official.version, mapClassId=16, sourceSha256=sha(source_raw), stages=stages,
        monsterRosters=rosters, battleScenes=[dict(GameId=int(key), **value) for key, value in sorted(scenes.items(), key=lambda pair: int(pair[0]))],
        entityStageBindings=source['entityStageBindings'])
    target = ROOT / 'unity/Assets/Game/Resources/Map16/battle-runtime.json'
    previous = json.loads(target.read_bytes())
    assert {row['StageId'] for row in previous['monsterRosters']} == {row['StageId'] for row in rosters}
    code_paths = {property_path, code / 'common-source/Common/BattleFormulaHandler.cs', code / 'common-source/Common/RolePropGroupInfo.cs'}
    code_paths.update(next(path for path in (code / 'common-source' / directory / (name + '.cs')
        for directory in ('Common', 'Common.LubanGen')) if path.is_file()) for name in constructors.sources)
    original_code = official.verify_code_files(sorted(code_paths))
    inputs = {}
    for name in ('official-source.json', 'scripts/stage_current_map16_battle_runtime.py', 'scripts/prepare_unity_map16_battle_runtime.py',
                 'scripts/prepare_unity_map10_battle_data.py', 'scripts/prepare_unity_character_catalog.py', 'scripts/official_tables.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    content = json_bytes(payload)
    (folder / target.name).write_bytes(content)
    plan = dict(manifest=official.version, apk_sha256=official.apk_sha256, mapClassId=16, inputs=inputs,
        original_inputs=original_inputs, original_code=original_code, installed=False,
        source_plan_sha256=sha((folder / 'source-plan.json').read_bytes()),
        output=dict(path=target.relative_to(ROOT).as_posix(), previous_sha256=sha(target.read_bytes()), sha256=sha(content),
                    meta_sha256=sha(Path(str(target) + '.meta').read_bytes())),
        counts=dict(stages=len(stages), monsterRosters=len(rosters), scenes=len(scenes), monsterGroups=len(selected_monsters),
                    entityStageBindings=len(source['entityStageBindings']), rosterUnits=sum(len(wave['Units']) for roster in rosters for wave in roster['Waves'])))
    (folder / 'runtime-plan.json').write_bytes(json_bytes(plan))
    print('Staged current Map16 battle runtime:', plan['counts'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
