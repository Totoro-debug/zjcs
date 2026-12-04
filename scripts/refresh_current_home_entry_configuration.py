"""Replace the installed right-entry configuration using the selected current tables."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from official_tables import Constructors

TARGET = 'unity/Assets/Game/Resources/Home/HomeRightEntryConfig.json'
RECEIPT = 'assets/reference/current-home-entry-configuration-source-manifest.json'
LOADER = 'unity/Assets/Game/Runtime/Official/HomeHudInfrastructureUI/OfficialHomeRightEntryConfig.cs'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert TARGET not in dirty and TARGET + '.meta' not in dirty
    assert LOADER not in dirty and LOADER + '.meta' not in dirty
    loader_raw = (ROOT / LOADER).read_bytes()
    old_raw = (ROOT / TARGET).read_bytes()
    old = json.loads(old_raw)
    source = OfficialSource()
    assert old['manifest'] != source.version
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in
        re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    tables, sources, inputs = {}, {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for obj in apk.objects('defaultpackage_assets_config_luban.bundle'):
            if obj.type.name != 'TextAsset':
                continue
            name = obj.read().m_Name.rsplit('/', 1)[-1].removesuffix('.g')
            if name not in ('game_settings', 'home_right_entry_ui_activity'):
                continue
            raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            assert name not in tables
            tables[name] = constructors.table(raw, mapping[name])
            sources[name] = dict(source=apk.provenance(obj), sha256=sha(raw), constructor=mapping[name])
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    assert set(tables) == {'game_settings', 'home_right_entry_ui_activity'}
    entries = {row['Id']: row for row in tables['home_right_entry_ui_activity']}
    assert len(entries) == len(tables['home_right_entry_ui_activity'])
    selected = [entries[row['id']] for row in old['entries']]
    parser_source = constructors.source('HomeRightEntryUIActivityInfoParser')
    assert 'a.Id.CompareTo(b.Id)' in parser_source and '.SortedId' not in parser_source
    assert all('SortedId' not in row for row in selected)
    # The installed JSON has a sort-key projection. The current official parser
    # uses Id as that key; retain the existing field name consumed by the adapter.
    current = dict(manifest=source.version,
        checkConditionId=tables['game_settings']['PlayAsYouDownloadCheckConditionId'],
        entries=[dict(id=row['Id'], sortedId=row['Id'], entryPath=row['EntryPath'], isActivity=row['IsActivity'],
            hasActivityType=row['ActivityType'] is not None, activityType=row['ActivityType'] or 0,
            hasActivityId=row['ActivityId'] is not None, activityId=row['ActivityId'] or 0) for row in selected])
    assert current.keys() == old.keys()
    canonical = lambda value: json.dumps(value, sort_keys=True, allow_nan=False, separators=(',', ':'))
    if any(canonical(current[key]) != canonical(value) for key, value in old.items() if key != 'manifest'):
        (work / 'changed-current-entry-configuration.json').write_bytes((json.dumps(current, ensure_ascii=False, indent=2) + '\n').encode())
        raise ValueError('Review changed entry paths or conditions before replacing the configuration')
    token = ('data.manifest!="' + old['manifest'] + '"').encode()
    assert loader_raw.count(token) == 1
    loader_current = loader_raw.replace(token, ('data.manifest!="' + source.version + '"').encode())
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
    payload = old_raw.replace(old['manifest'].encode(), source.version.encode())
    assert json.loads(payload) == current
    meta = (ROOT / (TARGET + '.meta')).read_bytes()
    loader_meta = (ROOT / (LOADER + '.meta')).read_bytes()
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    assert (ROOT / TARGET).read_bytes() == old_raw and (ROOT / LOADER).read_bytes() == loader_raw
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=TARGET, sha256=sha(payload), previous_sha256=sha(old_raw), meta_sha256=sha(meta))],
        configuration=sources, selection=dict(entry_ids=[row['Id'] for row in selected],
            native_fields=['Id', 'EntryPath', 'IsActivity', 'ActivityType', 'ActivityId'],
            sort_key='Existing sortedId projection uses current official parser Id ordering',
            scope='Only installed download condition and entry field projections; new exclusive-conflict configuration and activity-controller logic are outside this resource projection'),
        loader_marker=dict(path=LOADER, previous_sha256=sha(loader_raw), sha256=sha(loader_current), meta_sha256=sha(loader_meta),
            scope='Only the exact accepted resource manifest marker changes; runtime implementation provenance remains separate'),
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Read current native download condition and existing ordered home-right-entry rows with authenticated official table constructors. Require exact typed equality of all installed fields, including nullable activity markers. Update only the JSON source marker and the matching loader marker guard; preserve keys, order, paths and Unity metadata. Do not add unused entries or migrate runtime logic. Same format: no runtime validation.')
    (ROOT / LOADER).write_bytes(loader_current)
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated current home-right-entry configuration:', len(selected), 'existing rows; values and types unchanged; loader marker synchronized', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work)
