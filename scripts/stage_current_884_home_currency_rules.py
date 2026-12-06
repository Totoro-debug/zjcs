"""Stage current values for the existing 884 home currency-window selection."""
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

HISTORY = 'assets/reference/home-currency-windows-native-source-manifest.json'
TARGET = 'unity/Assets/Official/Home/UI/CurrencyWindows/home-currency-windows-rules.json'
HOME_RULES = 'unity/Assets/StreamingAssets/Home/rules.json'
CURRENT_HOME_RULES = 'unity/Assets/Official/Home/home-rules-current.json'
TABLE_KEYS = {'quick_buy': 'ItemId', 'item_count_limit': 'ClassId', 'level_number': 'Id', 'item': 'ClassId'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def matches(raw, expected):
    return expected in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))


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

    history = json.loads(read(HISTORY))
    previous, meta = read(TARGET), read(TARGET + '.meta')
    assert history['manifest'] == '884_156692'
    assert matches(previous, history['installed_output_sha256'][TARGET])
    assert matches(meta, history['installed_output_sha256'][TARGET + '.meta'])
    old = json.loads(previous)
    assert old['manifest'] == history['manifest'] and set(old) == {'manifest', 'tables', 'globalColors'}
    assert set(old['tables']) == set(TABLE_KEYS) | {'game_settings'}
    home = json.loads(read(HOME_RULES))
    current_home = json.loads(read(CURRENT_HOME_RULES))
    assert current_home['manifest'] == '911_156995'
    source = OfficialSource()
    decoder = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', decoder.source('Tables'))}
    wanted = set(TABLE_KEYS) | {'game_settings', 'conditions'}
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
            # JSON serializes dictionary keys to strings; normalize before
            # comparing the current native projection with installed JSON.
            tables[name] = json.loads(json.dumps(decoder.table(raw, mapping[name]), ensure_ascii=False, allow_nan=False))
            origins[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                payload_sha256=sha(raw), constructor=mapping[name])
        assert set(tables) == wanted
        colors, = [o for o in apk.objects('defaultpackage_assets_scriptableconfig_modules_systemsetting.bundle')
            if o.type.name == 'MonoBehaviour' and o.read(check_read=False).m_Name == 'GlobalColors']
        color_fields = schemas.read(colors)
        color_source = dict(source=apk.provenance(colors), object_sha256=sha(colors.get_raw_data()))
    selected, changes = {}, {}
    for name, key in TABLE_KEYS.items():
        prior = old['tables'][name]
        old_ids = [r[key] for r in prior]
        assert len(set(old_ids)) == len(old_ids)
        current = {r[key]: r for r in tables[name]}
        assert len(current) == len(tables[name]) and set(old_ids) <= set(current)
        selected[name] = [current[identity] for identity in old_ids]
        changes[name] = [identity for identity, a, b in zip(old_ids, prior, selected[name]) if a != b]
    selected['game_settings'] = tables['game_settings']
    quick = selected['quick_buy']
    required_items = {r['ItemId'] for r in quick} | {r['CurrencyId'] for r in quick}
    required_items.update(selected['game_settings'][name] for name in ('MoneyId', 'DiamonId', 'FlareStarId'))
    assert required_items == {r['ClassId'] for r in selected['item']}
    required_scales = {v for r in quick for v in (r['SubRankScaleId'], r['LevelScaleId']) if v}
    assert required_scales <= {r['Id'] for r in selected['level_number']}
    conditions = {r['ClassId']: r['Condition'] for r in tables['conditions']}
    local_conditions = {r['classId']: r['node'] for r in home['conditions']}
    runtime_conditions = {r['ClassId']: r['Condition'] for r in current_home['tables']['conditions']}
    required_conditions = set()

    def walk(node):
        if isinstance(node, dict):
            if node.get('_type') in ('CompositeAndCondition', 'CompositeOrCondition'):
                for identity in node['Ids']:
                    if identity not in required_conditions:
                        required_conditions.add(identity)
                        assert identity in conditions and local_conditions.get(identity) == conditions[identity] == runtime_conditions.get(identity), identity
                        walk(conditions[identity])
            elif node.get('_type') == 'LogicalNotCondition':
                identity = node['Id']
                if identity not in required_conditions:
                    required_conditions.add(identity)
                    assert identity in conditions and local_conditions.get(identity) == conditions[identity] == runtime_conditions.get(identity), identity
                    walk(conditions[identity])
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    walk([r['Condition'] for r in quick])
    current = dict(manifest=source.version, tables=selected, globalColors=color_fields)
    # Layout differences are recorded for the subsequent runtime validation.
    payload = (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode('utf8')
    if b'\r\n' in previous:
        payload = payload.replace(b'\n', b'\r\n')
    target = work / 'home-currency-windows-rules.json'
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
    for name, entry in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == entry['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    for path in ('scripts/stage_current_884_home_currency_rules.py', 'scripts/official_tables.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    for path, digest in {**inputs, **code_inputs}.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    plan = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        code_inputs=code_inputs, native_tables=origins, native_colors=color_source, schemas=schemas.records,
        selection={k: [r[v] for r in old['tables'][k]] for k, v in TABLE_KEYS.items()},
        required_conditions=sorted(required_conditions), changed_records=changes,
        format_changed=layout(old) != layout(current), validation_required=layout(old) != layout(current),
        staged=dict(path=target.relative_to(ROOT).as_posix(), sha256=sha(payload)),
        output=dict(path=TARGET, previous_sha256=sha(previous), sha256=sha(payload), meta_sha256=sha(meta)), installed=False,
        operation='Stage the current settings, color fields and already installed quick-buy, item, limit and scale selection. No new quick-buy items or unrelated scale records are converted. Match nested condition IDs against current official conditions and the existing home condition catalog; validate changed layouts and affected purchase flows before installation.')
    (work / 'home-currency-plan.json').write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Staged existing 884 currency rules; changed records:', {k: len(v) for k, v in changes.items()},
          'format change:', plan['format_changed'], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work)
