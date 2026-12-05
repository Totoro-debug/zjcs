"""Bind the existing deterministic demon challenge reward to current official fields."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors


TARGET = 'unity/Assets/Game/Resources/WeeklyChallenges/demon-challenge-award.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfflineWeeklyChallengeSession.cs'
RECEIPT = 'assets/reference/battle-rules/current-demon-challenge-award-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert all(name not in dirty for name in (TARGET, TARGET + '.meta', LOADER, LOADER + '.meta'))
    before, loader_before = (ROOT / TARGET).read_bytes(), (ROOT / LOADER).read_bytes()
    old = json.loads(before)
    source = OfficialSource()
    assert old['manifest'] != source.version
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, native, inputs = {}, {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
            if name not in ('game_settings', 'reward_rule'):
                continue
            assert name not in tables
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            native[name] = dict(source=apk.provenance(obj), payload_sha256=sha(raw), constructor=mapping[name])
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    assert set(tables) == {'game_settings', 'reward_rule'}
    settings = tables['game_settings']['DemonInvade']
    rule_id = settings['ChallengeAwardRuleId']
    rule, = [row for row in tables['reward_rule'] if row['Id'] == rule_id]
    assert rule_id == old['awardRuleId'] and settings['ChallengeVaildCount'] == old['challengeValidCount'] == 1
    assert rule['Order'] == -1 and rule['Percent'] == 1
    assert rule['Condition'] is None and rule['LevelCountId'] is None and rule['SubRankCountId'] is None
    assert not rule['IndexMininum'] and rule['RecordSharedId'] is None and rule['WeightList'] == [100]
    assert len(rule['IdList']) == len(rule['CountList']) == len(old['items']) == 1
    count = rule['CountList'][0]
    assert count > 0 and int(count) == count
    current = dict(schema=old['schema'], manifest=source.version, challengeValidCount=settings['ChallengeVaildCount'],
        awardRuleId=rule_id, items=[dict(itemId=rule['IdList'][0], count=int(count))])
    assert current == dict(old, manifest=source.version), 'Existing deterministic award values changed'
    source_files = []
    for name in constructors.sources:
        path = source.prepared_path / 'official-code/common-source/Common' / (name + '.cs')
        if not path.is_file():
            path = source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')
        source_files.append(path)
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    source.verify_code_files(source_files)
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_tables.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    assert before.count(old['manifest'].encode()) == 1
    payload = before.replace(old['manifest'].encode(), source.version.encode())
    token = ('configuration.manifest != "' + old['manifest'] + '"').encode()
    assert loader_before.count(token) == 1
    loader_payload = loader_before.replace(token, ('configuration.manifest != "' + source.version + '"').encode())
    meta = (ROOT / (TARGET + '.meta')).read_bytes()
    loader_meta = (ROOT / (LOADER + '.meta')).read_bytes()
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert (ROOT / TARGET).read_bytes() == before and (ROOT / LOADER).read_bytes() == loader_before
    (work / 'award-preimage.json').write_bytes(before)
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / LOADER).write_bytes(loader_payload)
    (ROOT / RECEIPT).write_text(json.dumps(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, native_tables=native, selected_settings=dict(ChallengeVaildCount=settings['ChallengeVaildCount'],
            ChallengeAwardRuleId=rule_id), selected_reward_rule=rule,
        outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta))],
        loader_binding=dict(path=LOADER, previous_sha256=sha(loader_before), sha256=sha(loader_payload),
            meta_sha256=sha(loader_meta), scope='Only the accepted award configuration version marker'),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Read current native challenge settings and the one installed deterministic reward rule with authenticated official constructors. Verify unchanged count, rule identity, fixed selection semantics and exact item/count projection. Update only existing resource and matching loader source markers. Preserve schema, metadata and settlement/save logic. No unused conversion or same-format runtime validation.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound existing demon challenge award to current native settings and reward rule', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
