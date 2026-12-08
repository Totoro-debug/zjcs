"""Bind unchanged existing world-exploration table projections to current inputs."""
import hashlib
import json
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_tables import Constructors

DATA = 'unity/Assets/Game/Resources/World/Mainline/exploration.json'
RECEIPT = 'assets/reference/official-map/current-world-exploration-table-projections-source-manifest.json'
TABLES = {
    'tokenGroups': ('explore_token_group', 'TbExploreTokenGroupInfo', False, None),
    'exploreGroups': ('explore_entity_group', 'TbExploreEntityGroupInfo', False, None),
    'entityGroups': ('map_entity_group', 'TbMapEntityGroupInfo', True, ('Id',)),
    'playerMapLevels': ('player_map_level', 'TbPlayerMapLevelInfo', True, ('SubRank', 'Level')),
    'limits': ('map_explore_limit', 'TbMapExploreLimitInfo', False, None),
    'professions': ('profession_base', 'TbProfessionBaseInfo', False, ('Profession',)),
    'functionLimits': ('function_limit', 'TbFunctionLimitInfo', False, ('Type', 'Key0', 'Key1')),
    'conditions': ('conditions', 'TbConditionInfo', False, ('ClassId',)),
    'randomRewards': ('random_reward', 'TbRandomRewardInfo', False, ('Id',)),
    'items': ('item', 'TbItemInfo', False, ('ClassId',)),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    assert DATA not in dirty and DATA + '.meta' not in dirty
    assert not (ROOT / RECEIPT).exists()
    old_raw = (ROOT / DATA).read_bytes()
    old = json.loads(old_raw)
    assert old['manifest'] == '854_156383'
    meta = sha((ROOT / (DATA + '.meta')).read_bytes())
    sources, selections = {}, {}
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        constructors = Constructors(apk.source.prepared_path / 'official-code')

        def table(name, constructor, map_table=False):
            obj = apk.asset('config_luban_map' if map_table else 'config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            rows = constructors.table(raw, constructor)
            sources[name] = {'constructor': constructor, 'source': apk.provenance(obj),
                             'payload_sha256': sha(raw)}
            return json.loads(json.dumps(rows, ensure_ascii=False))

        for output, (name, constructor, map_table, fields) in TABLES.items():
            rows = table(name, constructor, map_table)
            previous = old[output]
            if fields is None:
                selected = rows
            else:
                identities = {tuple(row[field] for field in fields) for row in previous}
                assert len(identities) == len(previous), output
                selected = [{key: row.get(key) for key in previous[0]}
                            for row in rows if tuple(row[field] for field in fields) in identities]
            assert selected == previous, output
            selections[output] = {'source_table': name, 'rows': len(selected),
                                  'source_rows': len(rows), 'identity_fields': fields or []}
        settings = table('game_settings', 'TbGameSettings')
        settings = settings[0] if isinstance(settings, list) else settings
        assert {key: settings[key] for key in old['settings']} == old['settings']
        assert settings['DailyGachaMaxCountDict']['3'] == old['dailyLimit']
        paths = []
        code = apk.source.prepared_path / 'official-code'
        for name, content in constructors.sources.items():
            if not content: continue
            candidates = (code / 'common-source/Common' / (name + '.cs'),
                          code / 'common-source/Common.LubanGen' / (name + '.cs'))
            if name in ('Pos2d', 'Vector2', 'Vector3'): candidates = candidates[1:]
            paths.append(next(path for path in candidates if path.is_file()))
        verified_code = apk.source.verify_code_files(sorted(set(paths)))
        apk_hash = apk.source.apk_sha256
    assert (ROOT / DATA).read_bytes() == old_raw and sha((ROOT / (DATA + '.meta')).read_bytes()) == meta
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash, 'sources': sources,
             'official_code': verified_code, 'selections': selections,
             'settings_fields': sorted(old['settings']), 'daily_limit_key': 3,
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Verify only the existing exploration table projections and settings against current sources; retain the mixed-source payload and its compatibility identity. Other tables are separately maintained.',
             'output': {'path': DATA, 'sha256': sha(old_raw), 'meta_sha256': meta}}
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound existing world-exploration table projections and settings to the current source.')


if __name__ == '__main__':
    bind()
