"""Bind unchanged existing monster reward projections to the current tables."""
import collections
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = 'unity/Assets/Game/Resources/World/Mainline/monster-reward-inputs.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialMainlineMonsterRewardCatalog.cs'
RECEIPT = 'assets/reference/official-map/current-monster-reward-projections-source-manifest.json'
STAGE_FIELDS = ('Id', 'MonsterAwardGroupId', 'Awards', 'AwardUsePlayerLevelAndSubRank')
TABLES = (('stage', 'TbStageInfo'), ('monster_reward', 'TbMonsterRewardInfo'),
          ('reward_rule', 'TbRewardRuleInfo'), ('level_number', 'TbLevelNumber'),
          ('conditions', 'TbConditionInfo'), ('random_reward', 'TbRandomRewardInfo'))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (DATA, DATA + '.meta', LOADER): assert path not in dirty, path
    assert not (ROOT / RECEIPT).exists()
    raw, loader = (ROOT / DATA).read_bytes(), (ROOT / LOADER).read_bytes()
    meta = sha((ROOT / (DATA + '.meta')).read_bytes())
    old = json.loads(raw)
    assert old['manifest'] == '884_156692'
    sources, tables = {}, {}
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        constructors = Constructors(apk.source.prepared_path / 'official-code')
        for name, constructor in TABLES:
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            payload = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            tables[name] = json.loads(json.dumps(constructors.table(payload, constructor), ensure_ascii=False))
            sources[name] = {'constructor': constructor, 'source': apk.provenance(obj),
                             'payload_sha256': sha(payload)}
        code = apk.source.prepared_path / 'official-code'
        paths = [code / 'common-source/Common/RewardRuleInfoParser.cs']
        for name, content in constructors.sources.items():
            if not content: continue
            candidates = (code / 'common-source/Common' / (name + '.cs'),
                          code / 'common-source/Common.LubanGen' / (name + '.cs'))
            if name in ('Pos2d', 'Vector2', 'Vector3'): candidates = candidates[1:]
            paths.append(next(path for path in candidates if path.is_file()))
        verified_code = apk.source.verify_code_files(sorted(set(paths)))
        apk_hash = apk.source.apk_sha256
    stages = {row['Id']: row for row in tables['stage']}
    assert len({row['Id'] for row in old['stages']}) == len(old['stages'])
    for row in old['stages']:
        assert {field: stages[row['Id']][field] for field in STAGE_FIELDS} == {field: row[field] for field in STAGE_FIELDS}
    for output, table, fields in (('monsterRewards', 'monster_reward', ('GroupId', 'MonsterId')),
                                   ('randomRewards', 'random_reward', ('Id',)),
                                   ('conditions', 'conditions', ('ClassId',))):
        current = {tuple(row[field] for field in fields): row for row in tables[table]}
        assert len(current) == len(tables[table])
        for row in old[output]:
            match = current[tuple(row[field] for field in fields)]
            assert {key: match.get(key) for key in row} == row, output
    current_levels = {row['Id']: row['Nums'] for row in tables['level_number']}
    prefixes = {}
    for row in old['levelNumbers']:
        current = current_levels[row['Id']]
        assert current[:len(row['Nums'])] == row['Nums']
        prefixes[str(row['Id'])] = {'selected_values': len(row['Nums']), 'source_values': len(current)}
    previous_rules, current_rules = collections.defaultdict(list), collections.defaultdict(list)
    for row in old['rewardRules']:
        assert row['HasCondition'] == (row['Condition'] is not None)
        previous_rules[row['Id']].append({k: v for k, v in row.items() if k != 'HasCondition'})
    for row in tables['reward_rule']:
        if row['Id'] in previous_rules: current_rules[row['Id']].append(row)
    unchanged = sorted(identity for identity, rows in previous_rules.items() if rows == current_rules[identity])
    changed = sorted(set(previous_rules) - set(unchanged))
    assert changed == [8, 16, 26, 35, 82, 725, 726, 738, 739, 748, 749, 1852, 1855]
    assert (ROOT / DATA).read_bytes() == raw and (ROOT / LOADER).read_bytes() == loader
    assert sha((ROOT / (DATA + '.meta')).read_bytes()) == meta
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash, 'sources': sources,
             'official_code': verified_code, 'stage_fields': list(STAGE_FIELDS),
             'unchanged_reward_rule_ids': unchanged, 'separately_maintained_reward_rule_ids': changed,
             'multiplier_prefixes': prefixes,
             'loader': {'path': LOADER, 'sha256': sha(loader)},
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Verify existing monster reward stage projections, bindings, packages, conditions, multiplier entries and unchanged complete rule groups. Changed rule groups remain separately maintained; retain the mixed-source payload and compatibility identity.',
             'output': {'path': DATA, 'sha256': sha(raw), 'meta_sha256': meta}}
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound unchanged existing monster reward projections to the current source.')


if __name__ == '__main__':
    bind()
