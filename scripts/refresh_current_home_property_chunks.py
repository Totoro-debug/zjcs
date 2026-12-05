"""Stage the current native inputs for existing no-blessing property chunks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_unity_character_catalog import decode_level_props
from refresh_current_existing_home_tables import project

TARGET = 'unity/Assets/Game/Resources/Home/no-bless-property-chunks.json'
HASH = 'unity/Assets/Game/Resources/Home/no-bless-property-chunks-hash.json'
RECEIPT = 'assets/reference/current-home-property-chunks-source-manifest.json'
KEYS = {
    'treasure': ('ClassId',), 'treasure_suit': ('ClassId',), 'pet': ('ClassId',),
    'pet_evolution': ('ClassId', 'EvolutionPhase'), 'pet_potential': ('Quality', 'Level'),
    'pet_ability_prop': ('ClassId', 'NodeId', 'NodeLevel'), 'pet_ability_prop_scale_factor': ('ClassId',),
    'item': ('ClassId',), 'player_subrank': ('SubRank',),
    'system_level_limit': ('SubRank', 'PlayerLevel', 'PlayerBlessLevel'),
    'level_number': ('Id',), 'skill_rank': ('Rank', 'Quality'),
    'treasure_task_effects': ('ClassId',),
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode()


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert Path(marker['repository']).resolve() == ROOT
    os.utime(work, None)
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent property chunk input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    before, checksum_before = read(TARGET), read(HASH)
    for path in (TARGET, HASH):
        read(path + '.meta')
    old = json.loads(before)
    assert json.loads(checksum_before)['sha256'] == sha(before)
    source = OfficialSource()
    assert old['manifest'] != source.version
    assert set(old['tables']) == set(KEYS) | {'game_settings'}
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, origins = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for name in old['tables']:
            if name == 'treasure_task_effects':
                continue
            obj = apk.asset('defaultpackage_assets_config_luban.bundle', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            origins[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                payload_sha256=sha(raw), constructor=mapping[name])
            print('Decoded current property table:', name, flush=True)
        verified = apk.reader.read('WwiseBnk', 'wwisebnk_assets_config_binary_level_prop_g_bytes.rawfile')
        properties = decode_level_props(verified.data, {int(key) for key in old['level_prop']})
        origins['level_prop'] = dict(source=dict(verified.provenance), payload_sha256=sha(verified.data))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    tables['treasure_task_effects'] = []
    for row in tables['treasure']:
        effect = row['RawEffect']
        row['EffectTypeName'] = 'Task' if effect and effect['_type'] == 'TreasureEffectTask' else 'None'
        if row['EffectTypeName'] == 'Task':
            tables['treasure_task_effects'].append(dict(ClassId=row['ClassId'], **effect))
    numeric_maps = {}
    for name in old['tables']:
        if name not in mapping:
            continue
        native_type = mapping[name].removeprefix('Tb')
        text = constructors.source(native_type)
        fields = {}
        for key_type, value_type, field in re.findall(
                r'public readonly (?:Dictionary|SortedDictionary)<([\w.]+), (int|long|double|float)> (\w+);', text):
            if key_type != 'int':
                enum_source = constructors.source(key_type.rsplit('.', 1)[-1])
                assert re.search(r'public enum ' + key_type.rsplit('.', 1)[-1] + r'\b', enum_source), key_type
            fields[field] = dict(key_type=key_type, value_type=value_type)
        if fields:
            numeric_maps[name] = dict(native_type=native_type, fields=fields)
    item_strings = re.findall(r'public readonly string (\w+);', constructors.source('ItemInfo'))
    assert item_strings
    paths = []
    for name in constructors.sources:
        path = constructors.source_root / (name + '.cs')
        if not path.exists():
            path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        paths.append(path)
    inputs.update(source.verify_code_files(paths))
    after = dict(old, manifest=source.version, tables={})
    selection = {}
    removed_settings = []
    for name, rows in old['tables'].items():
        if name == 'game_settings':
            removed_settings = sorted(set(rows) - set(tables[name]))
            after['tables'][name] = {key: tables[name][key] for key in rows if key in tables[name]}
            selection[name] = dict(fields=list(after['tables'][name]), removed_current_fields=removed_settings)
            continue
        keys = KEYS[name]
        index = {tuple(row[k] for k in keys): row for row in tables[name]}
        assert len(index) == len(tables[name]), ('Duplicate current row identity', name, keys)
        selected = []
        for row in rows:
            key = tuple(row[k] for k in keys)
            try:
                current_row = index[key]
                map_fields = numeric_maps.get(name, {}).get('fields', {})
                projection = project({k: v for k, v in row.items() if k not in map_fields},
                    {k: v for k, v in current_row.items() if k not in map_fields}, selected_fields=True,
                    nullable_string_fields=item_strings if name == 'item' else ())
                for field, declaration in map_fields.items():
                    if field not in row:
                        continue
                    previous_map, current_map = row[field], current_row[field]
                    for values in (previous_map, current_map):
                        assert values is None or isinstance(values, dict), field
                        for k, v in (values or {}).items():
                            assert str(int(k)) == str(k), (field, k)
                            assert type(v) in ((int, float) if declaration['value_type'] in ('float', 'double') else (int,)), (field, k, v)
                    projection[field] = None if current_map is None else {str(k): v for k, v in current_map.items()}
                # Keep the original field ordering of this existing row.
                selected.append({k: projection[k] for k in row})
            except (AssertionError, KeyError, TypeError, ValueError) as error:
                (work / 'property-chunk-pending-row.json').write_bytes(encode(dict(
                    table=name, identity=key, previous=row, current=index.get(key), reason=str(error))))
                raise ValueError(('Review current property row format or identity', name, key, str(error))) from error
        after['tables'][name] = selected
        selection[name] = dict(keys=list(keys), rows=len(rows))
        print('Selected current installed property rows:', name, len(rows), flush=True)
    # A property group's rows and integer property keys are native dictionary
    # data. Preserve the installed group selection while using complete current
    # values; no additional group is decoded or installed.
    for group in properties.values():
        assert set(group) == {'min', 'max', 'rows'}
        assert type(group['min']) is int and type(group['max']) is int
        for level, values in group['rows'].items():
            assert str(int(level)) == level and isinstance(values, dict)
            assert all(str(int(key)) == key and type(value) is int for key, value in values.items())
    assert set(properties) == set(old['level_prop'])
    after['level_prop'] = properties
    # Native integer-key dictionaries become JSON object names at the existing
    # serialization boundary; compare their serialized representation.
    after = json.loads(encode(after))
    required_groups = set()
    for name in ('treasure', 'pet'):
        for row in after['tables'][name]:
            required_groups.update((row['LevelPropId'] or {}).values())
    required_groups.update(row['StarScalePropId'] for row in after['tables']['treasure'])
    for row in after['tables']['treasure_suit']:
        required_groups.update((row['Props'] or {}).values())
    required_groups.update(row['PropId'] for row in after['tables']['pet_ability_prop'])
    for row in after['tables']['player_subrank']:
        required_groups.update((row['TreasurePropBless'], row['PetPropBless']))
    required_groups.discard(0)
    required_new_groups = required_groups - {int(key) for key in properties}
    if required_new_groups:
        # Updated existing subrank rows refer to these native groups. Include
        # only that required closure inside the existing JSON payload.
        properties.update(decode_level_props(verified.data, required_new_groups))
        after['level_prop'] = properties
    payload = before.replace(old['manifest'].encode(), source.version.encode()) if after == dict(old, manifest=source.version) else encode(after)
    assert json.loads(payload) == after
    checksum = encode(dict(manifest=source.version, sha256=sha(payload)))
    for path in ('official-source.json', 'scripts/official_tables.py', 'scripts/current_native_apk.py',
                 'scripts/prepare_unity_character_catalog.py', 'scripts/refresh_current_existing_home_tables.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    outputs = []
    for path, raw, previous in ((TARGET, payload, before), (HASH, checksum, checksum_before)):
        staged = work / 'property-chunks-staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        outputs.append(dict(path=path, previous_sha256=sha(previous), sha256=sha(raw),
            meta_sha256=inputs[path + '.meta'], format_change=path == TARGET))
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, native_sources=origins, selection=selection, numeric_dictionary_fields=numeric_maps,
        nullable_item_string_fields=item_strings,
        added_required_property_groups=sorted(required_new_groups),
        format_change=True, removed_settings=removed_settings,
        values_unchanged=after == dict(old, manifest=source.version),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Replace existing home property chunk JSON and checksum using authenticated current table constructors and native binary level properties. Preserve selected table row identities, ordering and field projections; retain the existing treasure task-effect projection. Use complete current nested values of the selected game settings, removing fields absent from the current native table; this changes the format and requires actual consumer validation before installation. Decode installed level-property groups plus only newly required groups referenced by the updated existing rows, retaining complete current integer dictionaries inside the existing JSON. No unused tables, groups or graphics. Calculation code retains separate provenance.')
    (work / 'home-property-chunks-plan.json').write_bytes(encode(proof))
    print('Staged current property chunks; values unchanged:', proof['values_unchanged'], flush=True)


def install(work):
    proof = json.loads((work / 'home-property-chunks-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists() and proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    if proof['format_change']:
        validation_path = work / 'home-property-chunks-validation.json'
        validation = json.loads(validation_path.read_bytes())
        assert validation['passed'] is True and validation['unity_exit_code'] == 0
        assert validation['plan_sha256'] == sha((work / 'home-property-chunks-plan.json').read_bytes())
        for path, digest in validation['inputs'].items():
            assert sha((ROOT / path).read_bytes()) == digest, path
        proof['validation'] = validation
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    writes = {}
    for row in proof['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        before = (ROOT / path).read_bytes()
        assert sha(before) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        raw = (work / 'property-chunks-staged' / path).read_bytes()
        assert sha(raw) == row['sha256']
        backup = work / 'property-chunks-preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(before)
        assert sha(backup.read_bytes()) == row['previous_sha256']
        writes[path] = raw
    for path, raw in writes.items():
        (ROOT / path).write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current home property chunks and checksum', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
