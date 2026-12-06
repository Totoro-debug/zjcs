"""Stage current values for the existing 884 fast-hang-up selection only."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from finalize_current_grid_entity_assets import layout
from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors

HISTORY = 'assets/reference/home-fast-hangup-native-source-manifest.json'
CURRENCY = 'assets/reference/home-currency-current-rules-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/UI/FastHangUp/home-fast-hangup-rules.json'
TEXTS = 'unity/Assets/Official/Home/UI/FastHangUp/home-fast-hangup-texts.json'
TEXT_RECEIPT = 'assets/reference/current-home-text-catalogs-source-manifest.json'
TABLE_KEYS = {'fast_hang_up': 'FastHangUpId', 'hang_up': 'Id', 'hang_up_reward': 'Id', 'item': 'ClassId'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def matches(raw, expected):
    return expected in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))


def condition_key(row):
    return (row['Id'], json.dumps(row['Condition'], ensure_ascii=False, sort_keys=True, separators=(',', ':')))


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history, currency_receipt, text_receipt = (json.loads(read(p)) for p in (HISTORY, CURRENCY, TEXT_RECEIPT))
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert history['manifest'] == '884_156692' and matches(before, history['installed_output_sha256'][TARGET])
    assert matches(meta, history['installed_output_sha256'][TARGET + '.meta'])
    old = json.loads(before)
    assert old['manifest'] == '884_156692'
    source = OfficialSource()
    assert currency_receipt['manifest'] == text_receipt['manifest'] == source.version
    currency_path = currency_receipt['output']['path']
    currency = json.loads(read(currency_path))
    assert inputs[currency_path] == currency_receipt['output']['sha256']
    assert currency['manifest'] == source.version
    text = read(TEXTS)
    text_record, = [row for row in text_receipt['outputs'] if row['path'] == TEXTS]
    assert matches(text, text_record['sha256']) and json.loads(text)['manifest'] == source.version
    decoder = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', decoder.source('Tables'))}
    wanted = set(TABLE_KEYS) | {'reward_rule'}
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    tables, origins = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
            if name not in wanted:
                continue
            assert name not in tables and name in mapping
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            cache = (source.prepared_path / 'official-data' / (name + '.g.bytes')).relative_to(ROOT).as_posix()
            assert read(cache) == raw
            tables[name] = json.loads(json.dumps(decoder.table(raw, mapping[name]), ensure_ascii=False, allow_nan=False))
            origins[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                payload_sha256=sha(raw), constructor=mapping[name])
        assert set(tables) == wanted
        settings, = [obj for obj in apk.objects('defaultpackage_assets_scriptableconfig_modules_home.bundle')
            if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Name == 'HomeSettings']
        home_settings = schemas.read(settings)
        settings_source = dict(source=apk.provenance(settings), object_sha256=sha(settings.get_raw_data()))
    selected, changes = {}, {}
    for name, field in TABLE_KEYS.items():
        prior = old['tables'][name]
        ids = [row[field] for row in prior]
        current = {row[field]: row for row in tables[name]}
        assert len(ids) == len(set(ids)) and len(current) == len(tables[name]) and set(ids) <= set(current)
        selected[name] = [current[key] for key in ids]
        changes[name] = [key for key, a, b in zip(ids, prior, selected[name]) if a != b]
    for name, field in (('quick_buy', 'ItemId'), ('item_count_limit', 'ClassId'), ('level_number', 'Id')):
        assert [r[field] for r in old['tables'][name]] == [r[field] for r in currency['tables'][name]]
        selected[name] = currency['tables'][name]
    selected['game_settings'] = currency['tables']['game_settings']
    previous = old['tables']['reward_rule']
    previous_keys = [condition_key(row) for row in previous]
    assert len(previous_keys) == len(set(previous_keys))
    group_ids = {row['RewardRuleId'] for row in selected['hang_up_reward']}
    current_rows = [row for row in tables['reward_rule'] if row['Id'] in group_ids]
    current_by_key = {condition_key(row): row for row in current_rows}
    assert len(current_by_key) == len(current_rows) and set(previous_keys) <= current_by_key.keys()
    selected['reward_rule'] = [current_by_key[key] for key in previous_keys]
    assert [condition_key(row) for row in current_rows if condition_key(row) in set(previous_keys)] == previous_keys
    changes['reward_rule'] = [dict(id=before_row['Id'], condition=before_row['Condition'])
        for before_row, after_row in zip(previous, selected['reward_rule']) if before_row != after_row]
    # New official rows are not included. Every retained row must still resolve
    # solely to the item IDs already installed in this resource.
    item_ids = {row['ClassId'] for row in selected['item']}
    assert {item for row in selected['reward_rule'] for item in row['IdList']} <= item_ids
    assert {int(key) for row in selected['fast_hang_up'] for key in row['FastHangUpItemDic']} <= item_ids
    assert {selected['game_settings'][key] for key in ('MoneyId', 'PlayerExpItemId')} <= item_ids
    old_texts = {row['key']: row['text'] for row in json.loads(text)['texts']}
    assert {'item_' + str(key) + '_name' for key in item_ids} <= old_texts.keys()
    current = dict(manifest=source.version, tables={key: selected[key] for key in old['tables']},
        homeSettings=home_settings, globalColors=currency['globalColors'])
    payload = (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode('utf8')
    if b'\r\n' in before:
        payload = payload.replace(b'\n', b'\r\n')
    target = work / 'home-fast-hangup-rules.json'
    assert not target.exists()
    target.write_bytes(payload)
    code_files = []
    for name, body in decoder.sources.items():
        if not body:
            continue
        path = decoder.source_root / (name + '.cs')
        if not path.exists() or name in ('Pos2d', 'Vector2', 'Vector3'):
            path = decoder.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        code_files.append(path)
    code_inputs = source.verify_code_files(code_files)
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    for path in ('scripts/stage_current_884_home_fast_hangup_rules.py', 'scripts/official_tables.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    for path, digest in {**inputs, **code_inputs}.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    record = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        code_inputs=code_inputs, native_tables=origins, native_home_settings=settings_source, schemas=schemas.records,
        current_currency_receipt=CURRENCY, current_text_receipt=TEXT_RECEIPT,
        selection={name: [row[field] for row in old['tables'][name]] for name, field in TABLE_KEYS.items()},
        selected_reward_rows=len(previous_keys), omitted_new_reward_rows=len(current_rows)-len(previous_keys),
        changed_records=changes, format_changed=layout(old) != layout(current),
        validation_required=layout(old) != layout(current),
        staged=dict(path=target.relative_to(ROOT).as_posix(), sha256=sha(payload)),
        output=dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta)), installed=False,
        operation='Stage only the already installed quick-buy, income, item and reward-rule identities. Match each reward row by its unchanged group and condition, use current official order and fields, and exclude newly added reward rows and items. Keep current separately migrated text and image bindings. Validate changed layouts and native fast-hang-up flow before installation.')
    (work / 'home-fast-hangup-plan.json').write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', encoding='utf8', newline='\n')
    print('Staged existing fast-hang-up selection:', len(previous_keys), 'reward rows;',
          record['omitted_new_reward_rows'], 'new rows excluded; format change:', record['format_changed'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
