"""Refresh the installed material-gathering projection from current official tables."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors

CATALOG = 'unity/Assets/Game/Resources/Official/Progression/material-gathering.json'
MANIFEST = 'unity/Assets/Game/Resources/Official/Progression/material-gathering-source-manifest.json'
LOADER = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialMaterialGatheringCatalog.cs'
RECEIPT = 'assets/reference/current-material-gathering-source-manifest.json'
DATA = '.tools/source-packages/current/official-data/tables.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'current-material-gathering-stage'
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
    previous, manifest = json.loads(raw), json.loads(manifest_raw)
    assert previous['manifest'] == manifest['manifest'] == '871_156598'
    assert manifest['output_sha256'] == sha(raw.replace(b'\r\n', b'\n'))
    source = OfficialSource()
    assert source.version == '911_156995'
    cached = json.loads(read(DATA))
    constructors = Constructors(source.prepared_path / 'official-code')
    table_sources, tables = {}, {}
    names = ('mop_up_dungeon', 'mop_up_material', 'reward_rule', 'level_number', 'stage_map_location', 'game_settings')
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)', constructors.source('Tables'))}
    with Apk.current() as apk:
        for name in names:
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            path = '.tools/source-packages/current/official-data/' + name + '.g.bytes'
            assert read(path) == data
            decoded = constructors.table(data, mapping[name])
            decoded = json.loads(json.dumps(decoded, ensure_ascii=False))
            assert decoded == cached[name], ('Current cached table differs from native decoding', name)
            tables[name] = decoded
            table_sources[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                                       payload_sha256=sha(data), constructor=mapping[name])
    for name, value in constructors.sources.items():
        if not value:
            continue
        paths = [(source.prepared_path / 'official-code' / directory / (name + '.cs')).relative_to(ROOT).as_posix()
                 for directory in ('common-source/Common', 'common-source/Common.LubanGen')]
        found = [path for path in paths if (ROOT / path).is_file()]
        assert found
        for path in found:
            read(path)
    for name in ('official-source.json', (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix(),
                 'scripts/refresh_current_material_gathering.py', 'scripts/official_apk.py', 'scripts/official_tables.py'):
        read(name)
    settings = tables['game_settings']['MopUp']
    assert previous['damageFloat'] == settings['DamageFloat'] and previous['maximumActionCount'] == settings['MopUpOnceMaxCount']
    current_dungeons = {row['Id']: row for row in tables['mop_up_dungeon']}
    for row in previous['dungeons']:
        current = current_dungeons[row['Id']]
        cost, = (current['CostDict'] or {}).items()
        assert (row['CostItemId'], row['CostCount']) == (int(cost[0]), cost[1])
        assert all(value == current[key] for key, value in row.items() if key not in ('CostItemId', 'CostCount'))
    for field, table, key in (('materials', 'mop_up_material', 'ClassId'), ('rewards', 'reward_rule', 'Id')):
        rows = {row[key]: row for row in tables[table]}
        assert all(row == rows[row[key]] for row in previous[field])
    locations = []
    wanted = {stage for row in previous['dungeons'] for stage in row['UnlockStages']}
    for row in tables['stage_map_location']:
        if row['StageId'] in wanted:
            for map_id, regions in ast.literal_eval(row['Params'])['RegionInfos'].items():
                locations.extend(dict(StageId=row['StageId'], MapClassId=int(map_id), Region=region) for region in regions)
    assert locations == previous['stageLocations']
    rows = {row['Id']: row for row in tables['level_number']}
    levels = [rows[row['Id']] for row in previous['levelNumbers']]
    assert all(set(a) == set(b) and type(a['Nums']) == type(b['Nums']) for a, b in zip(previous['levelNumbers'], levels))
    updated = dict(previous, manifest=source.version, levelNumbers=levels)
    payload = (json.dumps(updated, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    manifest.update(manifest=source.version, source=DATA, source_sha256=inputs[DATA], output_sha256=sha(payload))
    manifest_payload = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    assert loader.count(b'871_156598') == 1
    new_loader = loader.replace(b'871_156598', b'911_156995')
    outputs = []
    for path, before, after in ((CATALOG, raw, payload), (MANIFEST, manifest_raw, manifest_payload), (LOADER, loader, new_loader)):
        target = folder / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(after)
        outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(after), meta_sha256=inputs[path + '.meta']))
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in inputs.items())
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        tables=table_sources, outputs=outputs, format_changed=False,
        operation='Update only the installed material-gathering data and its loader/hash manifest. Existing dungeon, material, reward and location projections match current source; update the existing level-number identities with current values and retain the JSON structure and Unity metadata.')
    (folder / 'plan.json').write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Staged current material gathering, changed level rows:', sum(a != b for a, b in zip(previous['levelNumbers'], levels)))


def install(work):
    folder = work.resolve() / 'current-material-gathering-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    assert plan['manifest'] == '911_156995' and not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    for row in plan['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((folder / 'staged' / row['path']).read_bytes()) == row['sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((folder / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes((folder / 'plan.json').read_bytes())
    print('Installed current material-gathering catalog')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work)
