"""Refresh the existing task map-entry data without expanding its selected maps."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_map_codec import unpack
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from refresh_current_existing_home_tables import project

TARGET = 'unity/Assets/Game/Resources/Home/home-task-map-entry.json'
HASH = 'unity/Assets/Game/Resources/Home/home-task-map-entry-hash.json'
HISTORY = 'assets/reference/home-task-map-entry-source-manifest.json'
RECEIPT = 'assets/reference/current-home-task-map-entry-configuration-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent task map-entry edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    before, before_hash = read(TARGET), read(HASH)
    for path in (TARGET, HASH): read(path + '.meta')
    old = json.loads(before)
    history = json.loads(read(HISTORY))
    assert history['outputs'][TARGET] == sha(before)
    assert json.loads(before_hash)['output_sha256'] == sha(before)
    source = OfficialSource()
    constructors = Constructors(source.prepared_path / 'official-code')
    formatters = source.prepared_path / 'official-code/common-source/MessagePack.Formatters.Common'
    native_formats = {}
    for name, count, fields in (('MapSingleEntryInfo', 3, ['LoEntId', 'EntryType', 'Region']),
            ('MapEntryInfoPack', 1, ['MapRegionEntryDict']),
            ('MapEntityPeriodicityInteractionInfoPack', 1, ['MapEntityPeriodicityInteractionIdDict'])):
        path = formatters / (name + 'Formatter.cs')
        inputs.update(source.verify_code_files([path]))
        text = path.read_text('utf-8-sig').split(' Deserialize(', 1)[0]
        assert re.search(r'WriteFixedArrayHeaderUnsafe\(ref bytes, offset, ' + str(count) + r'\)', text)
        assert re.findall(r'value\.(\w+)', text) == fields, (name, fields)
        native_formats[name] = dict(array_count=count, fields=fields)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, originals = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for name in ('map_world', 'map_region', 'map_periodicity_interaction',
                     'MapEntryInfoPack', 'MapEntityPeriodicityInteractionInfoPack'):
            table = name in mapping
            bundle = 'defaultpackage_assets_config_luban_map.bundle' if table else 'defaultpackage_assets_config_map.bundle'
            obj = apk.asset(bundle, '/' + name + '.g.bytes')
            assert obj.type.name == 'TextAsset'
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            if table:
                tables[name] = constructors.table(raw, mapping[name])
            else:
                packed = unpack(raw)
                assert isinstance(packed, list) and len(packed) == 1 and isinstance(packed[0], dict)
                tables[name] = packed[0]
            originals[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    code_paths = []
    for name in constructors.sources:
        path = constructors.source_root / (name + '.cs')
        if not path.exists(): path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        assert path.is_file(), name
        code_paths.append(path)
    inputs.update(source.verify_code_files(code_paths))
    selected, failures = {}, []
    for field, table, keys in (('worlds', 'map_world', ('ClassId',)),
            ('regions', 'map_region', ('ClassId', 'Region')),
            ('periodicity', 'map_periodicity_interaction', ('PeriodicityGroupId',))):
        index = {tuple(row[k] for k in keys): row for row in tables[table]}
        assert len(index) == len(tables[table])
        try:
            selected[field] = [project(row, index[tuple(row[k] for k in keys)], selected_fields=True) for row in old[field]]
        except (AssertionError, KeyError, TypeError, ValueError) as error:
            failures.append(dict(field=field, reason=str(error)))
    for field, table in (('entries', 'MapEntryInfoPack'), ('periodicityIds', 'MapEntityPeriodicityInteractionInfoPack')):
        selected[field] = {str(mid): tables[table].get(mid, {}) for mid in old['maps']}
        assert set(selected[field]) == set(old[field])
        for mid, regions in selected[field].items():
            for identity, values in regions.items():
                assert isinstance(identity, int)
                if field == 'entries':
                    assert any(r['ClassId'] == int(mid) and r['Region'] == identity for r in old['regions'])
                    assert all(len(row) == 3 and all(type(v) is int for v in row) for row in values)
                else:
                    assert type(values) is int
    if not failures:
        used_periodicity = {value for rows in selected['periodicityIds'].values() for value in rows.values()}
        assert used_periodicity <= {r['PeriodicityGroupId'] for r in selected['periodicity']}
        after = dict(old, **selected, manifest=source.version)
        payload = (json.dumps(after, ensure_ascii=False, indent=2) + '\n').encode()
        values_unchanged = json.loads(payload) == dict(old, manifest=source.version)
        if values_unchanged:
            assert before.count(old['manifest'].encode()) == 1
            payload = before.replace(old['manifest'].encode(), source.version.encode())
        checksum = (json.dumps(dict(manifest=source.version, output_sha256=sha(payload)), indent=2) + '\n').encode()
        outputs = []
        for path, raw, previous in ((TARGET, payload, before), (HASH, checksum, before_hash)):
            staged = work / 'staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(raw)
            outputs.append(dict(path=path, sha256=sha(raw), previous_sha256=sha(previous),
                meta_sha256=inputs[path + '.meta'], format_change=False))
    else:
        outputs, values_unchanged = [], None
    inputs[Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__).read_bytes())
    inputs['scripts/refresh_current_existing_home_tables.py'] = sha((ROOT / 'scripts/refresh_current_existing_home_tables.py').read_bytes())
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        maps=old['maps'], sources=originals, native_formats=native_formats, pending=failures, values_unchanged=values_unchanged,
        selection={field: dict(table=table, keys=list(keys), identities=[[r[k] for k in keys] for r in old[field]])
            for field, table, keys in (('worlds', 'map_world', ('ClassId',)), ('regions', 'map_region', ('ClassId', 'Region')),
                ('periodicity', 'map_periodicity_interaction', ('PeriodicityGroupId',)))},
        operation='Refresh only installed task map-entry JSON and companion checksum. Decode current official Luban and native three-integer entry records; preserve selected maps, existing table identities and field projection. Keep complete current entry and periodicity mappings for those maps. New table fields and unused maps are not converted. Preserve paths and metadata. Same-format data requires no runtime validation; changed field/type/selection contracts remain pending.')
    (work / 'task-map-entry-plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Staged task map-entry outputs:', len(outputs), 'pending:', failures, flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    assert not (ROOT / RECEIPT).exists()
    proof = json.loads((work / 'task-map-entry-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not proof['pending'] and len(proof['outputs']) == 2
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    writes = {}
    for row in proof['outputs']:
        path = row['path']
        assert path in (TARGET, HASH) and not row['format_change']
        raw = (work / 'staged' / path).read_bytes()
        assert sha(raw) == row['sha256']
        before = (ROOT / path).read_bytes()
        assert sha(before) == row['previous_sha256']
        backup = work / 'preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(before)
        assert sha(backup.read_bytes()) == row['previous_sha256']
        writes[path] = raw
    assert json.loads(writes[HASH])['output_sha256'] == sha(writes[TARGET])
    for path, raw in writes.items():
        assert sha((ROOT / path).read_bytes()) == proof['inputs'][path]
        (ROOT / path).write_bytes(raw)
    (ROOT / RECEIPT).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Replaced task map-entry configuration and checksum', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else prepare)(args.work.resolve())
