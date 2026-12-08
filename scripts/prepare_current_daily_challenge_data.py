"""Stage the existing daily challenge tables from the pinned current source."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
from prepare_unity_daily_challenges import TABLE_NAMES, bundle_name

CONFIG = 'unity/Assets/Game/Resources/DailyChallenges/daily-challenges.json'
CATALOG = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialDailyChallengeCatalog.cs'
HISTORY = 'assets/reference/daily-challenges/activity-page-data-source-manifest.json'
KEYS = {
    'activity_domain_boss': ('ActivityId',),
    'activity_domain_boss_difficulty': ('ActivityId', 'Difficulty'),
    'activity_domain_boss_prop_correction': ('Rank', 'Level'),
    'activity_domain_funny_boss': ('ActivityId',),
    'activity': ('ActivityType', 'Id'), 'chest': ('ClassId',),
    'step_award': ('Index', 'Score'), 'reward_rule': ('Id',),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    stage = work / 'daily-challenge-data-stage'
    assert not stage.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    old_raw, old_meta = read(CONFIG), read(CONFIG + '.meta')
    code_raw, code_meta = read(CATALOG), read(CATALOG + '.meta')
    assert history['rule_manifest'] == '871_156598' and history['sources'][CONFIG] == sha(old_raw)
    assert history['outputs'][CATALOG] in (sha(code_raw), sha(code_raw.replace(b'\r\n', b'\n')))
    old = json.loads(old_raw)
    assert old['manifest'] == '871_156598' and set(KEYS).issubset(old)
    source = OfficialSource()
    assert source.version == '911_156995'
    code_root = source.prepared_path / 'official-code'
    enum_path = (code_root / 'common-source/Common/ActivityType.cs').relative_to(ROOT).as_posix()
    enum_text = read(enum_path).decode('utf-8-sig')
    for key, name in (('domainBoss', 'ActivityDomainBoss'), ('domainFunnyBoss', 'ActivityDomainFunnyBoss')):
        match = re.search(r'\b' + name + r'\s*=\s*(\d+)', enum_text)
        assert match and int(match.group(1)) == old['activityTypes'][key], name
    code_manifest_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code_manifest = json.loads(read(code_manifest_path))
    assert code_manifest['manifest'] == source.version and code_manifest['apk_sha256'] == source.apk_sha256
    metadata = (code_root / 'global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code_manifest['metadata_sha256']
    constructors = Constructors(code_root)
    mapping = {match[2]: match[1] for match in
               re.finditer(r'new (Tb\w+)\(loader\("([^"]+)"\)', constructors.source('Tables'))}
    tables, sources = {}, {}
    with Apk.current() as apk:
        assert apk.version == source.version
        for source_name, output_name in TABLE_NAMES.items():
            assert output_name in KEYS and source_name in mapping
            obj = apk.asset(bundle_name(source_name), '/' + source_name.rsplit('/', 1)[-1] + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            rows = constructors.table(raw, mapping[source_name])
            fields = KEYS[output_name]
            previous = [tuple(row[field] for field in fields) for row in old[output_name]]
            assert len(previous) == len(set(previous))
            wanted = set(previous)
            selected = []
            for original in rows:
                identity = tuple(original[field] for field in fields)
                if identity not in wanted:
                    continue
                row = dict(original)
                if output_name == 'activity_domain_boss':
                    row['DailyChallengeAwards'] = [{'Id': int(key), 'Value': value}
                                                   for key, value in (row.get('DailyChallengeAwardDict') or {}).items()]
                elif output_name == 'activity_domain_boss_difficulty':
                    row['DifficultyPropEntries'] = [{'Id': int(key), 'Value': value}
                                                    for key, value in (row.get('DifficultyProps') or {}).items()]
                elif output_name == 'activity_domain_boss_prop_correction':
                    row['CorrectionPropEntries'] = [{'Id': int(key), 'Value': value}
                                                    for key, value in (row.get('CorrectionProps') or {}).items()]
                elif output_name == 'reward_rule':
                    assert not any(row.get(key) for key in ('Condition', 'LevelCountId', 'SubRankCountId'))
                selected.append(row)
            assert [tuple(row[field] for field in fields) for row in selected] == previous, output_name
            tables[output_name] = selected
            sources[output_name] = dict(**apk.provenance(obj), constructor=mapping[source_name],
                                        source_bytes=len(raw), source_sha256=sha(raw),
                                        source_rows=len(rows), selected_rows=len(selected))
            print(output_name, 'selected', len(selected), 'of', len(rows), flush=True)
    assert {rule for row in tables['activity_domain_boss_difficulty'] for rule in row['AwardRuleIds']} \
        | {rule for row in tables['chest'] for rule in row['RewardRules']} \
        | {row['RewardId'] for row in tables['step_award']} <= {row['Id'] for row in tables['reward_rule']}
    for name in constructors.sources:
        candidates = [code_root / 'common-source/Common' / (name + '.cs'),
                      code_root / 'common-source/Common.LubanGen' / (name + '.cs')]
        paths = [path for path in candidates if path.is_file()]
        if name in ('Pos2d', 'Vector2', 'Vector3'):
            paths = [path for path in paths if path.parent.name == 'Common.LubanGen']
        if paths:
            read(paths[0].relative_to(ROOT).as_posix())
    for path in ('scripts/prepare_current_daily_challenge_data.py', 'scripts/official_tables.py',
                 'scripts/prepare_unity_daily_challenges.py', 'scripts/official_apk.py'):
        read(path)
    marker_old = b'public const string ExpectedManifest = "871_156598";'
    marker_new = b'public const string ExpectedManifest = "911_156995";'
    assert code_raw.count(marker_old) == 1
    new_code = code_raw.replace(marker_old, marker_new)
    payload = {'manifest': source.version, 'activityTypes': old['activityTypes'], **tables}
    encoded = (json.dumps(payload, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf8')
    stage.mkdir()
    (stage / 'daily-challenges.json').write_bytes(encoded)
    (stage / 'OfficialDailyChallengeCatalog.cs').write_bytes(new_code)
    plan = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, tables=sources,
                format_changed=True, installed=False,
                outputs=[dict(path=CONFIG, previous_sha256=sha(old_raw), sha256=sha(encoded),
                              meta_sha256=sha(old_meta)),
                         dict(path=CATALOG, previous_sha256=sha(code_raw), sha256=sha(new_code),
                              meta_sha256=sha(code_meta))])
    (stage / 'plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n',
                                     encoding='utf8', newline='\n')
    print('Staged current daily challenge data and catalog version; no project files installed.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    prepare(parser.parse_args().work)
