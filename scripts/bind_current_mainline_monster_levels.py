"""Bind existing mainline monster levels to identical pinned current data."""
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import Apk, ROOT
from official_ec_codec import Formats
from official_map_codec import entities, unpack
from official_source import OfficialSource
from official_tables import Constructors
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/official-map/mainline-monster-levels-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-mainline-monster-levels-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/World/Mainline/monster-levels.json'
CONSUMER = 'unity/Assets/Game/Runtime/Offline/Progression/OfficialMainlineMonsterLevelCatalog.cs'


def dirty_files():
    return set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
               .decode().split('\0'))


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'monster-levels-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty, inputs = dirty_files(), {}

    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        value = (ROOT / path).read_bytes()
        inputs[path] = sha(value)
        return value

    previous = json.loads(read(HISTORY))
    assert previous['manifest'] == '884_156692'
    history = {row['path']: row['sha256'] for row in previous['outputs']}
    before, meta, consumer = read(TARGET), read(TARGET + '.meta'), read(CONSUMER)
    assert sha(before) == history[TARGET] and sha(meta) == history[TARGET + '.meta']
    old = json.loads(before)
    assert old['manifest'] == previous['manifest'] and len(old['monsters']) == previous['count']
    existing = {(row['MapClassId'], row['PlacementId'])
                for key in ('monsters', 'missing') for row in old[key]}
    assert len(existing) == len(old['monsters']) + len(old['missing'])
    assert consumer.count(b'"884_156692"') == 1
    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    formats, constructors = Formats(code), Constructors(code)
    sources = {}
    with Apk() as apk:
        assert apk.version == source.version == '911_156995'

        def raw(bundle, suffix):
            obj = apk.asset(bundle, suffix)
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            sources[suffix] = dict(apk.provenance(obj), decoded_sha256=sha(data))
            return data

        parameters = constructors.table(raw('config_luban_map', '/entity_extend_parameter.g.bytes'),
                                        'TbEntityExtendParameterInfo')
        regions = constructors.table(raw('config_luban_map', '/map_region.g.bytes'), 'TbMapRegionInfo')
        parameter_by_id = {row['EntityClassId']: row for row in parameters}
        region_by_id = {(row['ClassId'], row['Region']): row for row in regions}
        records, missing = [], []
        for map_id in (10, 11, 12, 13, 14, 16):
            placed = entities(raw('config_mapinfowrap', f'/mapinfowrap_{map_id}.g.bytes'))['entities']
            local = {identity: components for parent, identity, components in
                     unpack(raw('config_ec', f'/map_{map_id}.g.bytes'))[0]}
            for entity in placed:
                if entity['type'] not in (101, 102, 103, 104) or (map_id, entity['id']) not in existing:
                    continue
                parameter, region = parameter_by_id[entity['entity']], region_by_id[(map_id, entity['region'])]
                levels = [formats.component(typ.removeprefix('Common.'), data)
                          for typ, data in local[entity['id']] if typ.endswith('LoLevelComponent')]
                if not levels:
                    missing.append(dict(MapClassId=map_id, PlacementId=entity['id'], EntityClassId=entity['entity']))
                    continue
                level, = levels
                records.append(dict(MapClassId=map_id, PlacementId=entity['id'], EntityClassId=entity['entity'],
                    Region=entity['region'], Level=level['Level'], SubRank=level['SubRank'], Absolute=level['Absolute'],
                    RegionLevel=region['Level'], RegionSubRank=region['SubRank'],
                    PrivateLevelType=parameter['LevelTypeInPrivateMap'], PublicLevelType=parameter['LevelTypeInPublicMap']))
    assert records == old['monsters'] and missing == old['missing'], 'Existing level data changed; review migration.'
    assert before.count(b'884_156692') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    current_consumer = consumer.replace(b'"884_156692"', b'"911_156995"')
    parsed = json.loads(payload)
    parsed['manifest'] = old['manifest']
    assert parsed == old
    code_paths = set(formats.sources.values())
    for name, content in constructors.sources.items():
        if not content:
            continue
        candidates = [code / 'common-source/Common' / (name + '.cs'),
                      code / 'common-source/Common.LubanGen' / (name + '.cs')]
        code_paths.add(next(path for path in candidates if path.exists()))
    verified_code = source.verify_code_files(sorted(code_paths))
    for path, digest in verified_code.items():
        assert sha(read(path)) == digest
    for path in ('official-source.json', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/official_tables.py', 'scripts/official_ec_codec.py', 'scripts/official_map_codec.py',
                 'scripts/official_metadata.py', 'scripts/prepare_mainline_monster_levels.py',
                 Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'monster-levels.json').write_bytes(payload)
    (folder / Path(CONSUMER).name).write_bytes(current_consumer)
    outputs = [dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta)),
               dict(path=CONSUMER, previous_sha256=sha(consumer), sha256=sha(current_consumer))]
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                native_inputs=sources, outputs=outputs, count=len(records), missing=missing, format_changed=False,
                operation='Bind only the existing placement identities after decoding the current official tables and map components and matching every projected value and ordering. Preserve the historical missing entry and existing metadata.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged existing mainline monster level bindings:', len(records))


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'monster-levels-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = dirty_files()
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in plan['outputs']:
        staged = (folder / Path(row['path']).name).read_bytes()
        assert sha(staged) == row['sha256'] and sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        if 'meta_sha256' in row:
            assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((folder / Path(row['path']).name).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current mainline monster level source bindings.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
