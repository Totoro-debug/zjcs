"""Replace only existing mainline task UI data from complete current native rows."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from npc_travel_language import language
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_home_mainline_task_data import projection
from refresh_current_existing_home_tables import project

TARGET = 'unity/Assets/Game/Resources/Home/home-mainline-task-data.json'
HASH = 'unity/Assets/Game/Resources/Home/home-mainline-task-data-hash.json'
TRANSACTIONS = 'unity/Assets/Game/Resources/Official/Progression/mainline-tasks.json'
HISTORY = 'assets/reference/home-mainline-task-data-source-manifest.json'
RECEIPT = 'assets/reference/current-home-mainline-task-ui-configuration-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent mainline task configuration edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    before, old_hash = read(TARGET), read(HASH)
    for path in (TARGET, HASH): read(path + '.meta')
    old = json.loads(before)
    history = json.loads(read(HISTORY))
    assert history['outputs'][TARGET] == sha(before)
    assert json.loads(old_hash)['output_sha256'] == sha(before)
    transactions = read(TRANSACTIONS)
    assert sha(transactions) == old['transactionCatalogSha256']
    transaction_rows = {r['classId']: r for r in json.loads(transactions)['tasks']}
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, originals = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for name in ('task', 'item', 'game_settings'):
            obj = apk.asset('defaultpackage_assets_config_luban.bundle', '/' + name + '.g.bytes')
            assert obj.type.name == 'TextAsset'
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            originals[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    code_paths = []
    for name in constructors.sources:
        path = constructors.source_root / (name + '.cs')
        if not path.exists(): path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        assert path.is_file(), name
        code_paths.append(path)
    inputs.update(source.verify_code_files(code_paths))
    task_index = {r['ClassId']: r for r in tables['task']}
    item_index = {r['ClassId']: r for r in tables['item']}
    assert len(task_index) == len(tables['task']) and len(item_index) == len(tables['item'])
    tasks = [project(row, task_index[row['ClassId']]) for row in old['tasks']]
    items = [project(row, item_index[row['ClassId']]) for row in old['items']]
    assert {r['ClassId'] for r in tasks} == set(transaction_rows)
    for row in tasks:
        expected = dict(transaction_rows[row['ClassId']])
        expected.setdefault('npcFriendshipRewards', [])
        assert projection(row) == expected, ('Current task transaction needs separate migration', row['ClassId'])
    reward_ids = {int(key) for row in tasks for key in (row['Reward'] or {})}
    assert reward_ids <= {row['ClassId'] for row in items}
    keys = {row['key'] for row in old['texts']}
    assert len(keys) == len(old['texts'])
    texts, text_sources = language(keys, source)
    assert set(texts) == keys, ('Recover current task texts', keys - set(texts))
    native_settings = tables['game_settings']['TaskSettings']
    assert set(native_settings) == set(old['taskSettings'])
    # Native dictionary entries are data, not serialized member names. Preserve
    # its complete current entries while keeping the declared integer key/value
    # types; other nested objects still require the exact existing field set.
    declaration = constructors.source('TaskSettings')
    assert 'public readonly Dictionary<int, int> DelegateTaskRefreshWeights;' in declaration
    settings = {}
    for field, value in old['taskSettings'].items():
        if field == 'DelegateTaskRefreshWeights':
            current = native_settings[field]
            assert isinstance(value, dict) and isinstance(current, dict)
            assert all(str(int(key)) == str(key) and type(weight) is int for key, weight in current.items())
            assert all(str(int(key)) == str(key) and type(weight) is int for key, weight in value.items())
            settings[field] = {str(key): weight for key, weight in current.items()}
        else:
            settings[field] = project(value, native_settings[field])
    after = dict(old, manifest=source.version, tasks=tasks, items=items,
        taskSettings=settings,
        texts=[dict(key=row['key'], text=texts[row['key']]) for row in old['texts']])
    values_unchanged = after == dict(old, manifest=source.version)
    if values_unchanged:
        assert before.count(old['manifest'].encode()) == 1
        payload = before.replace(old['manifest'].encode(), source.version.encode())
    else:
        payload = (json.dumps(after, ensure_ascii=False, indent=2) + '\n').encode()
    assert json.loads(payload) == after
    checksum = (json.dumps(dict(manifest=source.version, output_sha256=sha(payload)), indent=2) + '\n').encode()
    for path in ('scripts/prepare_home_mainline_task_data.py', 'scripts/prepare_unity_mainline_tasks.py',
                 'scripts/refresh_current_existing_home_tables.py', 'scripts/official_tables.py',
                 'scripts/npc_travel_language.py', Path(__file__).relative_to(ROOT).as_posix()):
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items(): assert sha((ROOT / path).read_bytes()) == digest, path
    outputs = []
    for path, raw, previous in ((TARGET, payload, before), (HASH, checksum, old_hash)):
        backup = work / 'preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(previous)
        assert sha(backup.read_bytes()) == sha(previous)
        outputs.append(dict(path=path, previous_sha256=sha(previous), sha256=sha(raw),
            meta_sha256=inputs[path + '.meta'], format_change=False))
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        sources=originals, language_sources=text_sources, values_unchanged=values_unchanged, outputs=outputs,
        selection=dict(task_ids=[r['ClassId'] for r in old['tasks']], item_ids=[r['ClassId'] for r in old['items']],
            text_keys=[r['key'] for r in old['texts']]),
        transaction_fields=list(projection(tasks[0])),
        native_dictionary_fields={'TaskSettings.DelegateTaskRefreshWeights': 'Dictionary<int, int>'},
        operation='Replace only the installed mainline UI JSON and checksum. Recover complete current TaskInfo and reward item rows for existing identities, complete current TaskSettings and existing Chinese text keys. Require identical serialized field/type structure and exact compatibility with every consumed historical task transaction field before writing. Preserve existing record order, task scope, paths, metadata and separate transaction catalog provenance. No unused tasks or reward assets conversion. Same-format data requires no runtime validation.')
    assert sha((ROOT / TARGET).read_bytes()) == sha(before) and sha((ROOT / HASH).read_bytes()) == sha(old_hash)
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / HASH).write_bytes(checksum)
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced current mainline task UI configuration; values unchanged:', values_unchanged, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    refresh(parser.parse_args().work.resolve())
