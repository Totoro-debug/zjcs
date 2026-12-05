"""Stage current data for only the installed pet battle table rows and property groups."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_unity_character_catalog import decode_level_props
from refresh_current_existing_home_tables import project


TARGET = 'unity/Assets/Game/Resources/Combat/pet-battle-rules.json'
CHECKSUM = 'unity/Assets/Game/Resources/Combat/pet-battle-rules-source-manifest.json'
RECEIPT = 'assets/reference/battle-rules/current-pet-battle-tables-source-manifest.json'
KEYS = {'pet': ('ClassId',), 'pet_evolution': ('ClassId', 'EvolutionPhase'),
    'pet_ability_prop': ('ClassId', 'NodeId', 'NodeLevel'), 'pet_ability_prop_scale_factor': ('ClassId',),
    'skill': ('ClassId',), 'skill_rank': ('Rank', 'Quality'), 'item': ('ClassId',)}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert all(name not in dirty for name in (TARGET, TARGET + '.meta', CHECKSUM, CHECKSUM + '.meta'))
    before = (ROOT / TARGET).read_bytes()
    checksum_before = (ROOT / CHECKSUM).read_bytes()
    old, checksum = json.loads(before), json.loads(checksum_before)
    assert sha(before) == checksum['output_sha256'] and checksum['manifest'] == old['manifest']
    source = OfficialSource()
    assert old['manifest'] != source.version and set(old['tables']) == set(KEYS)
    constructors = Constructors(source.prepared_path / 'official-code')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, provenance, inputs = {}, {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
            if name not in KEYS:
                continue
            assert name not in tables
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            tables[name] = constructors.table(raw, mapping[name])
            provenance[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                payload_sha256=sha(raw), constructor=mapping[name])
            print('Read current pet battle table:', name, flush=True)
        assert set(tables) == set(KEYS)
        verified = apk.reader.read('WwiseBnk', 'wwisebnk_assets_config_binary_level_prop_g_bytes.rawfile')
        native_properties = decode_level_props(verified.data, {int(key) for key in old['level_prop']})
        property_source = dict(source=dict(verified.provenance), sha256=sha(verified.data),
            groups=list(old['level_prop']))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    source_files = []
    for name in constructors.sources:
        path = source.prepared_path / 'official-code/common-source/Common' / (name + '.cs')
        if not path.is_file():
            path = source.prepared_path / 'official-code/common-source/Common.LubanGen' / (name + '.cs')
        source_files.append(path)
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    source.verify_code_files(source_files)
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_tables.py',
            'scripts/prepare_unity_character_catalog.py', 'scripts/refresh_current_existing_home_tables.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    current, selection = {}, {}
    for name, keys in KEYS.items():
        index = {tuple(row[key] for key in keys): row for row in tables[name]}
        assert len(index) == len(tables[name]), name
        projected = []
        for row in old['tables'][name]:
            identity = tuple(row[key] for key in keys)
            assert identity in index, ('Existing table row removed', name, identity)
            incoming = index[identity]
            # Keep the installed field projection. The first pass deliberately
            # leaves changed schemas for a focused migration instead of dropping values.
            projected.append({field: incoming[field] for field in row})
        current[name] = json.loads(json.dumps(projected, ensure_ascii=False, allow_nan=False))
        selection[name] = dict(keys=list(keys), ids=[[row[key] for key in keys] for row in old['tables'][name]])
    value = dict(manifest=source.version, tables=current,
        level_prop={key: native_properties[key] for key in old['level_prop']})
    (work / 'current-pet-battle-values.json').write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    (work / 'pet-battle-inputs.json').write_text(json.dumps(dict(inputs=inputs, tables=provenance,
        properties=property_source, selection=selection), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    try:
        for name, rows in current.items():
            for previous_row, current_row in zip(old['tables'][name], rows):
                project(previous_row, current_row)
    except (AssertionError, KeyError, ValueError, TypeError) as error:
        print('Review current pet table field formats:', name, repr(error), flush=True)
        return
    canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))
    changed = [name for name in current if canonical(current[name]) != canonical(old['tables'][name])]
    if canonical(value['level_prop']) != canonical(old['level_prop']):
        changed.append('level_prop')
    print('Selected current pet tables have matching field formats; changed sections:', changed, flush=True)
    # Do not install a changed property packet until its consumer format and
    # stored checksum are reviewed together with the staged table projection.
    if changed:
        return
    assert before.count(old['manifest'].encode()) == 1
    payload = before.replace(old['manifest'].encode(), source.version.encode())
    assert json.loads(payload) == value
    checksum_payload = (json.dumps(dict(manifest=source.version, output_sha256=sha(payload)), indent=2) + '\n').encode()
    outputs = [dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload),
        meta_sha256=sha((ROOT / (TARGET + '.meta')).read_bytes())),
        dict(path=CHECKSUM, previous_sha256=sha(checksum_before), sha256=sha(checksum_payload),
            meta_sha256=sha((ROOT / (CHECKSUM + '.meta')).read_bytes()))]
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert (ROOT / TARGET).read_bytes() == before and (ROOT / CHECKSUM).read_bytes() == checksum_before
    (work / 'pet-battle-rules-preimage.json').write_bytes(before)
    (work / 'pet-battle-checksum-preimage.json').write_bytes(checksum_before)
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / CHECKSUM).write_bytes(checksum_payload)
    (ROOT / RECEIPT).write_text(json.dumps(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, tables=provenance, properties=property_source, selection=selection,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Read current official tables with authenticated constructors and the current property binary. Select only installed row identities, fields and property groups. Complete selected values match the installed data; update the existing resource source marker and its paired checksum together, preserving Unity metadata. No new resource conversion or same-format runtime validation. Runtime implementation provenance is separate.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Bound existing pet battle tables and paired checksum to current source', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
