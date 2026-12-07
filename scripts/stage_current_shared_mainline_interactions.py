"""Stage the existing shared mainline interactions from the selected current source."""
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
from prepare_mainline_interactions import load_current_interaction_inputs
from prepare_unity_character_catalog import decode_level_props
from prepare_unity_map14_interactions import interaction_payload
from refresh_current_home_tip_source_objects import encode, sha

TARGET = 'unity/Assets/Game/Resources/World/Mainline/interactions.json'
HISTORY = 'assets/reference/official-map/mainline-interactions-source-manifest.json'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'shared-mainline-interactions-current-stage'
    assert not folder.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    raw, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(raw.replace(b'\r\n', b'\n')) == history['output']['sha256']
    old = json.loads(raw)
    assert old['manifest'] == history['manifest']
    source = OfficialSource()
    assert source.version == '911_156995'
    version, templates, tables, fast, template_evidence, table_evidence = load_current_interaction_inputs()
    assert version == source.version
    selected = dict(tables)
    parameter_ids = {row['EntityClassId'] for row in old['parameters']}
    selected['Map/entity_extend_parameter'] = [row for row in tables['Map/entity_extend_parameter']
                                               if row['EntityClassId'] in parameter_ids]
    fast_ids = {(row['EntityClassId'], row['Component']) for row in old['stageFastTemplates']}
    selected_fast = [row for row in fast if (row['EntityClassId'], row['Component']) in fast_ids]
    regions, areas = [], []
    for map_id in range(10, 17):
        count = sum(row['ClassId'] == map_id for row in tables['Map/map_region'])
        value = interaction_payload(templates, selected, map_id, count, version, fast_stage_templates=selected_fast)
        regions.extend(value['regions'])
        if map_id in (10, 11):
            areas.extend(value['areas'])
        if map_id == 10:
            heroes, parameters, stage_fast = value['heroes'], value['parameters'], value['stageFastTemplates']
    normalize = lambda value: json.loads(json.dumps(value, ensure_ascii=False))
    for name, value in (('heroes', heroes), ('parameters', parameters), ('stageFastTemplates', stage_fast),
                        ('regions', regions)):
        assert normalize(value) == old[name], name
    areas = normalize(areas)
    assert len(areas) == len(old['areas'])
    changes = []
    for previous, updated in zip(old['areas'], areas):
        assert previous.keys() == updated.keys()
        assert (previous['ClassId'], previous['Area']) == (updated['ClassId'], updated['Area'])
        fields = [key for key in previous if previous[key] != updated[key]]
        assert not fields or (fields == ['AreaTag'] and previous['AreaTag'] == '' and updated['AreaTag'] is None)
        if fields:
            changes.append(dict(mapClassId=previous['ClassId'], area=previous['Area'], field='AreaTag'))
    assert changes
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    native = {}
    with Apk() as apk:
        def table(name, kind):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            native[name] = dict(source=apk.provenance(obj), sha256=sha(data), constructor=kind)
            return constructors.table(data, kind)
        stages = table('stage', 'TbStageInfo')
        stage, = [row for row in stages if row['Id'] == 5004]
        assert stage['AwardUsePlayerLevelAndSubRank'] and stage['Awards'] == [82, 6]
        stamina = []
        for entity in old['staminaEntities']:
            entity_id = entity['EntityClassId']
            if entity_id == 5011:
                rules, addition = stage['Awards'], 29
            else:
                award = templates[str(entity_id)]['StageResultAwardComponent']['AwardInfos'][0]
                rules, addition = award['RuleIds'], award['AdditionPropType']
            stamina.append(dict(EntityClassId=entity_id, RewardRuleIds=rules, AdditionPropType=addition))
        assert stamina == old['staminaEntities']
        identities = {(row['Id'], row['Order']) for row in old['rewards']}
        assert len(identities) == len(old['rewards'])
        all_rules = table('reward_rule', 'TbRewardRuleInfo')
        rewards = [row for row in all_rules if (row['Id'], row['Order']) in identities]
        for row in rewards:
            condition = row.pop('Condition')
            assert not condition or condition['_type'] == 'MapGroupLocationCondition'
            row['MapGroupId'] = condition['MapGroupId'] if condition else 0
        assert normalize(rewards) == old['rewards']
        unused = [dict(Id=row['Id'], Order=row['Order']) for row in all_rules
                  if row['Id'] in {entry['Id'] for entry in old['rewards']}
                  and (row['Id'], row['Order']) not in identities]
        random_ids = {row['Id'] for row in old['randomRewards']}
        random = [row for row in table('random_reward', 'TbRandomRewardInfo') if row['Id'] in random_ids]
        assert normalize(random) == old['randomRewards']
        number_ids = {row['Id'] for row in old['levelNumbers']}
        numbers = normalize([row for row in table('level_number', 'TbLevelNumber') if row['Id'] in number_ids])
        assert len(numbers) == len(old['levelNumbers'])
        for previous, current in zip(old['levelNumbers'], numbers):
            assert previous['Id'] == current['Id'] and current['Nums'][:len(previous['Nums'])] == previous['Nums']
        bundle = apk.reader.read('WwiseBnk', 'wwisebnk_assets_config_binary_level_prop_g_bytes.rawfile')
        native['heroLevelProps'] = dict(source=dict(bundle.provenance), sha256=sha(bundle.data), bytes=len(bundle.data))
        props = decode_level_props(bundle.data, {410})['410']
        levels = [dict(Id=410, Level=int(level), Types=[int(key) for key in values], Values=list(values.values()))
                  for level, values in props['rows'].items()]
        assert normalize(levels) == old['heroLevelProps']
    paths = [code / folder / (name + '.cs') for name, content in constructors.sources.items() if content
             for folder in ('common-source/Common', 'common-source/Common.LubanGen')
             if (code / folder / (name + '.cs')).is_file()]
    for path, digest in source.verify_code_files(sorted(set(paths))).items():
        assert sha(read(path)) == digest
    updated = dict(old, manifest=version, areas=areas, levelNumbers=numbers)
    payload = (json.dumps(updated, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf8')
    for path in ('official-source.json', 'scripts/prepare_mainline_interactions.py',
                 'scripts/prepare_unity_map14_interactions.py', 'scripts/prepare_unity_character_catalog.py',
                 'scripts/official_apk.py', 'scripts/official_tables.py', 'scripts/official_source.py',
                 Path(__file__).relative_to(ROOT)):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'interactions.json').write_bytes(payload)
    plan = dict(format=1, manifest=version, apk_sha256=source.apk_sha256, inputs=inputs,
                templates=template_evidence, tables=table_evidence, native_inputs=native,
                ignored_new_reward_rows=unused, changed_areas=changes,
                output=dict(path=TARGET, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta)),
                validation_required=True, installed=False,
                operation='Stage only existing interaction and reward identities; retain new level-number entries on the existing row. Validate the changed area encoding, map interactions, stamina rewards and save recovery before installation.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged shared mainline interactions:', len(changes), 'area encoding changes;', len(unused), 'new reward identities excluded')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
