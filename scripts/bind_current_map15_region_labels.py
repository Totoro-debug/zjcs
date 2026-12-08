"""Bind the installed Map15/16 region-label data to identical current inputs."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess

import xxhash
from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT
from official_map_codec import entities, ground
from official_source import OfficialSource
from official_tables import Constructors
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/official-map/map15-world-view-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map15-region-labels-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Map15/Native/region-label-data.json'
LANGUAGE = ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
            'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile')


def stage(work, map_id=15):
    assert map_id in (15, 16)
    HISTORY = f'assets/reference/official-map/map{map_id}-world-view-source-manifest.json'
    RECEIPT = f'assets/reference/official-map/current-map{map_id}-region-labels-source-manifest.json'
    TARGET = f'unity/Assets/Game/Resources/Map{map_id}/Native/region-label-data.json'
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / f'map{map_id}-region-labels-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty or path == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and history['mapClassId'] == map_id
    before, meta = read(TARGET), read(TARGET + '.meta')
    previous, = [row for row in history['outputs'] if row['path'] == TARGET]
    assert sha(before) == previous['sha256']
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and old['mapClassId'] == map_id
    assert set(old) == {'manifest', 'mapClassId', 'width', 'height', 'origin', 'regions', 'regionGrid',
                        'maxProgress', 'texts', 'suppressUnlockRank', 'subRankToRank', 'combatRatingColors'}
    source = OfficialSource()
    assert source.version == '911_156995'
    code = source.prepared_path / 'official-code'
    code_receipt = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code_receipt['manifest'] == source.version and code_receipt['apk_sha256'] == source.apk_sha256
    metadata = (code / 'global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code_receipt['metadata_sha256']
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code_receipt['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    constructors, schemas = Constructors(code), CurrentSchemas(managed)
    native, languages = {}, []
    with Apk() as apk:
        assert apk.version == source.version

        def raw(bundle, suffix):
            obj = apk.asset(bundle, suffix)
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            native[suffix] = dict(source=apk.provenance(obj), payload_sha256=sha(data), bytes=len(data))
            return data

        region_rows = constructors.table(raw('config_luban_map', '/map_region.g.bytes'), 'TbMapRegionInfo')
        settings = constructors.table(raw('config_luban', '/game_settings.g.bytes'), 'TbGameSettings')
        settings = settings[0] if isinstance(settings, list) else settings
        navigation = ground(raw('config_ec_maprootentitylite', f'/{map_id}.g.bytes'))
        placement = entities(raw('config_mapinfowrap', f'/mapinfowrap_{map_id}.g.bytes'))
        color_obj = apk.asset('scriptableconfig_modules_combatrating', '/CombatRatingConfig.asset')
        color_fields = schemas.read(color_obj)
        native['combatRatingColors'] = dict(source=apk.provenance(color_obj),
                                            object_sha256=sha(color_obj.get_raw_data()))
        translated = {}
        for name in LANGUAGE:
            bundle = apk.reader.read('WwiseBnk', name)
            data = bundle.data
            count = struct.unpack_from('<i', data)[0]
            start = 4 + count * 12
            for index in range(count):
                identity, offset = struct.unpack_from('<Qi', data, 4 + index * 12)
                position = start + offset
                assert offset >= 0 and position + 2 <= len(data)
                length = struct.unpack_from('<H', data, position)[0]
                assert position + 2 + length <= len(data)
                translated[identity] = data[position + 2:position + 2 + length].decode('utf8')
            languages.append(dict(name=name, source=dict(bundle.provenance), sha256=sha(data), bytes=len(data)))
    assert old['suppressUnlockRank'] == settings['SuppressUnlockRank']
    current_regions = [row for row in region_rows if row['ClassId'] == map_id]
    assert len(current_regions) == len(old['regions'])
    for row in current_regions:
        row['RecommendCombatRatingIndex'] = settings['RecommendCombatRatingIndex']
        row['HasCombatRatingLevelValues'] = row['CombatRatingLevelValues'] is not None
    assert json.loads(json.dumps(current_regions, ensure_ascii=False)) == old['regions']
    colors = [dict(type=row['Key'], colors=color_fields['mColorTemplates'][row['Value']]['LevelColors']['mSerializeBuffer'])
              for row in color_fields['mTypeToThemes']['mSerializeBuffer']]
    assert colors == old['combatRatingColors']
    assert navigation['id'] == map_id and navigation['size'] == [old['width'], old['height']]
    assert navigation['origin'] == old['origin']
    area_region = {area: row['Region'] for row in current_regions for area in row['Areas'] or []}
    assert [area_region.get(cell[0], -1) for row in navigation['cells'] for cell in row] == old['regionGrid']
    assert [placement['progress'].get(index, placement['progress'].get(str(index), 0))
            for index in range(len(current_regions))] == old['maxProgress']
    for row in old['texts']:
        assert translated[xxhash.xxh64_intdigest(row['key'].encode('utf8'))] == row['value'], row['key']

    def enum_values(name):
        path = code / 'common-source/Common' / (name + '.cs')
        names = re.findall(r'(?m)^\t(\w+),?$', path.read_text(encoding='utf8'))
        assert names
        return {name: index for index, name in enumerate(names)}

    subranks, ranks = enum_values('SubRank'), enum_values('Rank')
    enum_path = code / 'common-source/Common/EnumExt.cs'
    text = enum_path.read_text(encoding='utf8')
    text = text[text.index('public static Rank ToRank(this SubRank subRank)'):]
    text = text[:text.index('\t\tdefault:')]
    rank_map = {}
    for cases, rank in re.findall(r'((?:\t\tcase SubRank\.\w+:\n)+)\t\t\treturn Rank\.(\w+);', text):
        for subrank in re.findall(r'SubRank\.(\w+):', cases):
            rank_map[subranks[subrank]] = ranks[rank]
    assert set(rank_map) == set(subranks.values())
    assert [rank_map[index] for index in range(len(rank_map))] == old['subRankToRank']
    code_paths = [enum_path, code / 'common-source/Common/SubRank.cs', code / 'common-source/Common/Rank.cs']
    for name, content in constructors.sources.items():
        if not content:
            continue
        paths = (code / 'common-source/Common' / (name + '.cs'),
                 code / 'common-source/Common.LubanGen' / (name + '.cs'))
        code_paths.append(next(path for path in paths if path.is_file()))
    for path, digest in source.verify_code_files(sorted(set(code_paths))).items():
        assert sha(read(path)) == digest
    assert before.count(b'884_156692') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    for path in ('official-source.json', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/official_tables.py', 'scripts/official_metadata.py', 'scripts/official_map_codec.py',
                 'scripts/current_component_schemas.py', 'scripts/official_unity_schema.py',
                 'scripts/prepare_mainline_map15_world_view.py', Path(__file__).relative_to(ROOT).as_posix(),
                 'unity/Assets/Game/Runtime/Official/World/NativeLabelUI/MainlineRegionGridData.cs',
                 'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.NativeGround.cs'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'region-label-data.json').write_bytes(payload)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                native_inputs=native, language_inputs=languages, schemas=schemas.records, format_changed=False,
                outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta))],
                operation=f'Compare the currently used Map{map_id} region, navigation cells, progress, localization, original UI settings, combat colors and rank mapping with the selected current official inputs. Preserve identical values, layout and metadata and update only the source version.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print(f'Staged identical current Map{map_id} region labels.')


def install(work, map_id=15):
    assert map_id in (15, 16)
    RECEIPT = f'assets/reference/official-map/current-map{map_id}-region-labels-source-manifest.json'
    TARGET = f'unity/Assets/Game/Resources/Map{map_id}/Native/region-label-data.json'
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / f'map{map_id}-region-labels-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert (path not in dirty or path == Path(__file__).relative_to(ROOT).as_posix()) and sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    payload = (folder / 'region-label-data.json').read_bytes()
    assert sha(payload) == row['sha256'] and sha((ROOT / TARGET).read_bytes()) == row['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print(f'Installed current Map{map_id} region-label source version.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--map', type=int, choices=(15, 16), default=15)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work, args.map)
