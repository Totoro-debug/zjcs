"""Replace the installed hang-up tip configuration using the selected current tables."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from official_source import ROOT, OfficialSource
from official_tables import Constructors

TARGET = 'unity/Assets/Game/Resources/Home/hangup-tips.json'
RECEIPT = 'assets/reference/current-home-hangup-configuration-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert TARGET not in dirty and TARGET + '.meta' not in dirty
    old_raw = (ROOT / TARGET).read_bytes()
    old = json.loads(old_raw)
    source = OfficialSource()
    assert old['manifest'] != source.version
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, sources, inputs = {}, {}, {}
    code_path = source.prepared_path / 'code-manifest.json'
    code_manifest = json.loads(code_path.read_bytes())
    assert code_manifest['manifest'] == source.version
    inputs[code_path.relative_to(ROOT).as_posix()] = sha(code_path.read_bytes())
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code_manifest['assemblies'].items():
        path = managed / name
        assert sha(path.read_bytes()) == row['decoded_sha256'], name
        inputs[path.relative_to(ROOT).as_posix()] = row['decoded_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        settings_obj, = [obj for obj in apk.objects('scriptableconfig_modules_home')
            if obj.type.name == 'MonoBehaviour' and obj.read(check_read=False).m_Name == 'HomeSettings']
        settings = schemas.read(settings_obj)
        sources['home_settings'] = dict(source=apk.provenance(settings_obj), object_sha256=sha(settings_obj.get_raw_data()))
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
            if name != 'hang_up':
                continue
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            assert name not in tables
            tables[name] = constructors.table(raw, mapping[name])
            sources[name] = dict(source=apk.provenance(obj), sha256=sha(raw), constructor=mapping[name])
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    assert set(tables) == {'hang_up'}
    records = {row['Id']: row for row in tables['hang_up']}
    assert len(records) == len(tables['hang_up'])
    selected = [records[row['id']] for row in old['records']]
    assert all(row['NeedRecordData'] for row in selected)
    current = dict(manifest=source.version, settings=settings['mHangUpTipSettings'],
        expForLevelUpPercentTip=settings['mExpForLevelUpPercentTip'],
        directionGuideFocusDuration=settings['mDirectionGuideFocusDuration'],
        records=[dict(id=row['Id'], furniture=row['BindFurniture']) for row in selected])
    assert current.keys() == old.keys()
    canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))
    assert all(canonical(current[key]) == canonical(value) for key, value in old.items() if key != 'manifest'), \
        'Changed settings require a separate same-format projection or format migration'
    changed = []
    source_files = []
    for name in constructors.sources:
        path = code / 'common-source/Common' / (name + '.cs')
        if not path.is_file():
            path = code / 'common-source/Common.LubanGen' / (name + '.cs')
        assert path.is_file(), name
        source_files.append(path)
        inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    source.verify_code_files(source_files)
    for name in ('official-source.json', 'scripts/official_tables.py', 'scripts/current_native_apk.py'):
        inputs[name] = sha((ROOT / name).read_bytes())
    payload = old_raw.replace(old['manifest'].encode(), source.version.encode()) if not changed else (json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode()
    if changed and b'\r\n' in old_raw: payload = payload.replace(b'\n', b'\r\n')
    assert json.loads(payload) == current
    meta = (ROOT / (TARGET + '.meta')).read_bytes()
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert (ROOT / TARGET).read_bytes() == old_raw
    backup = work / 'preimage.json'
    assert not backup.exists()
    backup.write_bytes(old_raw)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=TARGET, sha256=sha(payload), previous_sha256=sha(old_raw), meta_sha256=sha(meta))],
        configuration=sources, changed_fields=changed,
        schemas=schemas.records, selection=dict(record_ids=[row['Id'] for row in selected]),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Read current native HomeSettings with authenticated current managed field schemas and hang-up rows with authenticated official table constructors. Require exact typed equality for the complete installed tip settings, thresholds and selected recorded furniture mappings. Update only the source marker; preserve JSON bytes, row selection, paths and Unity metadata. No unused resources or runtime code converted. Same format: no runtime validation.')
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated current hang-up tip configuration:', len(selected), 'existing recorded furniture rows; values and types unchanged', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
