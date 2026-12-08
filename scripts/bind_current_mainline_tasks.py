"""Bind the existing mainline-task projection to identical current official rows."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
from prepare_unity_mainline_tasks import condition

CATALOG = 'unity/Assets/Game/Resources/Official/Progression/mainline-tasks.json'
MANIFEST = 'unity/Assets/Game/Resources/Official/Progression/mainline-tasks-source-manifest.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialMainlineTaskCatalog.cs'
RECEIPT = 'assets/reference/current-mainline-task-data-source-manifest.json'
DATA = '.tools/source-packages/current/official-data/tables.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'current-mainline-task-data-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw
    raw, manifest_raw, loader = read(CATALOG), read(MANIFEST), read(LOADER)
    for path in (CATALOG, MANIFEST, LOADER):
        read(path + '.meta')
    old, manifest = json.loads(raw), json.loads(manifest_raw)
    assert old['manifest'] == manifest['manifest'] == '854_156383'
    assert manifest['output_sha256'] == sha(raw.replace(b'\r\n', b'\n'))
    source = OfficialSource()
    assert source.version == '911_156995'
    cached = json.loads(read(DATA))
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)', constructors.source('Tables'))}
    table_sources, tables = {}, {}
    with Apk.current() as apk:
        for name in ('task', 'npc_friendship_level', 'npc', 'item', 'game_settings'):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            path = '.tools/source-packages/current/official-data/' + name + '.g.bytes'
            assert read(path) == data
            decoded = json.loads(json.dumps(constructors.table(data, mapping[name]), ensure_ascii=False))
            assert decoded == cached[name], ('Current cached table differs from native decoding', name)
            tables[name] = decoded
            table_sources[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                                       payload_sha256=sha(data), bytes=len(data), constructor=mapping[name])
    for name, value in constructors.sources.items():
        if not value:
            continue
        paths = [(source.prepared_path / 'official-code' / directory / (name + '.cs')).relative_to(ROOT).as_posix()
                 for directory in ('common-source/Common', 'common-source/Common.LubanGen')]
        found = [path for path in paths if (ROOT / path).is_file()]
        assert found
        for path in found:
            read(path)
    code_manifest = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    for path in ('official-source.json', code_manifest, 'scripts/bind_current_mainline_tasks.py',
                 'scripts/prepare_unity_mainline_tasks.py', 'scripts/official_apk.py', 'scripts/official_tables.py'):
        read(path)
    tasks = {row['ClassId']: row for row in tables['task']}
    npc_ids = {row['Id'] for row in tables['npc']}
    for row in old['tasks']:
        current = tasks[row['classId']]
        assert current['TaskType'] == 10 and current['TriggerType'] == 1
        for field in ('AcquestCondition', 'DisplayCondition', 'FinishCondition'):
            value = current.get(field)
            if value and value['_type'] == 'MaxProfessionRankCondition':
                assert value['Op'] == '>='
        projected = dict(classId=current['ClassId'], order=current['Order'], triggerType=current['TriggerType'],
            acquestCondition=condition(current.get('AcquestCondition')), displayCondition=condition(current.get('DisplayCondition')),
            finishCondition=condition(current.get('FinishCondition')),
            rewards=[dict(itemId=int(key), count=value) for key, value in (current.get('Reward') or {}).items()],
            rewardRuleIds=current.get('RewardRuleId') or [], rewardRuleIdsWithProbability=current.get('RewardRuleIdWithProbability') or [])
        friendship = [dict(npcClassId=int(key), amount=value) for key, value in
                      sorted((current.get('NpcFriendshipReward') or {}).items(), key=lambda item: int(item[0]))]
        assert all(item['npcClassId'] in npc_ids for item in friendship)
        if friendship:
            projected['npcFriendshipRewards'] = friendship
        assert projected == row, ('Current task projection differs', row['classId'])
    levels = {(row['Id'], row['Level']): row for row in tables['npc_friendship_level']}
    for row in old['npcFriendshipLevels']:
        current = levels[(row['npcClassId'], row['level'])]
        assert (row['friendshipExp'], row['subRankLimit']) == (current['FriendshipExp'], current['SubRankLimit'])
    items = {row['ClassId']: row for row in tables['item']}
    assert old['playerExpItemId'] == tables['game_settings']['PlayerExpItemId']
    assert {row['classId'] for row in old['rewardItems']} == set(old['rewardItemIds'])
    assert all(row['itemType'] == items[row['classId']]['ItemType'] for row in old['rewardItems'])
    assert {reward['itemId'] for row in old['tasks'] for reward in row['rewards']} == set(old['rewardItemIds'])
    assert raw.count(b'854_156383') == loader.count(b'854_156383') == 1
    payload, new_loader = raw.replace(b'854_156383', b'911_156995'), loader.replace(b'854_156383', b'911_156995')
    # Unity's TextAsset normalizes CRLF text before the runtime hash check.
    manifest['manifest'] = source.version
    manifest['output_sha256'] = sha(payload.replace(b'\r\n', b'\n'))
    manifest['source_rules_sha256'] = inputs[DATA]
    manifest['source_rules_manifest_sha256'] = inputs['official-source.json']
    for field, name in (('task_table', 'task'), ('npc_friendship_level_table', 'npc_friendship_level')):
        record = table_sources[name]
        constructor_path = (source.prepared_path / 'official-code/common-source/Common' / (record['constructor'] + '.cs')).relative_to(ROOT).as_posix()
        manifest[field].update(bytes=record['bytes'], consumed_bytes=record['bytes'], sha256=record['payload_sha256'],
            constructor=constructor_path, constructor_sha256=inputs[constructor_path], text_asset=name + '.g')
    manifest['scope'] = 'Current official inputs for the existing mainline projection; the mountain source entry retains its historical verification.'
    manifest_payload = (json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    outputs = []
    for path, before, after in ((CATALOG, raw, payload), (MANIFEST, manifest_raw, manifest_payload), (LOADER, loader, new_loader)):
        target = folder / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(after)
        outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(after), meta_sha256=inputs[path + '.meta']))
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in inputs.items())
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        tables=table_sources, outputs=outputs, format_changed=False,
        operation='Bind only existing task, reward item and NPC friendship projections to identical current table values. Preserve the catalog format and identity; synchronize its source version, loader gate and output hash.')
    (folder / 'plan.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Staged current existing mainline task projections:', len(old['tasks']), len(old['npcFriendshipLevels']))


def install(work):
    folder = work.resolve() / 'current-mainline-task-data-stage'
    proof = json.loads((folder / 'plan.json').read_bytes())
    assert proof['manifest'] == '911_156995' and not proof['format_changed'] and not (ROOT / RECEIPT).exists()
    for path, digest in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    for row in proof['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((folder / 'staged' / row['path']).read_bytes()) == row['sha256']
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((folder / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((folder / 'plan.json').read_bytes())
    print('Installed current existing mainline task projections')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work)
