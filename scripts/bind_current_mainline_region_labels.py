"""Bind existing Map12–14 label data to identical current official inputs."""
import hashlib
import json
import os
import re
import struct
import subprocess
from pathlib import Path

import xxhash
from current_component_schemas import CurrentSchemas
from official_apk import Apk, ROOT
from official_map_codec import entities, ground
from official_tables import Constructors

DATA = {i: f'unity/Assets/Official/World/Map/{i}/Resources/Map{i}/Native/region-label-data.json'
        for i in (12, 13, 14)}
RECEIPT = 'assets/reference/official-map/current-mainline-region-label-data-source-manifest.json'
LOADERS = {
    'unity/Assets/Game/Runtime/Presentation/World/NativeMap12/OfficialMap12NativeWorldView.cs':
        '"Map12/Native/region-label-data", 12, "871_156598", 99',
    'unity/Assets/Game/Runtime/Presentation/World/NativeMap13/OfficialMap13NativeWorldView.cs':
        '"Map13/Native/region-label-data", 13, "871_156598", 106',
    'unity/Assets/Game/Runtime/Presentation/World/NativeMap14/OfficialMap14NativeWorldView.cs':
        '"Map14/Native/region-label-data", 14, "871_156598", 111',
    'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.Map12SteleDialog.cs':
        '"Map12/Native/region-label-data", 12, "871_156598", 99',
    'unity/Assets/Game/Runtime/Presentation/World/Mainline/OfficialMainlineMapRuntime.GridVisibility.cs':
        '"Map13/Native/region-label-data", 13, "871_156598", 106',
    'unity/Assets/Game/Editor/Map13/OfficialMap13RegionLabelAcceptance.cs':
        'Data.manifest != "871_156598" || Data.regions.Length != 106',
    'unity/Assets/Game/Editor/Map14/Labels/OfficialMap14LabelAcceptance.cs':
        'data.manifest != "871_156598" || data.regions.Length != 111',
}
LANGUAGE = ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
            'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def clean():
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT)
                .decode().split('\0'))
    for path in (*DATA.values(), *(p + '.meta' for p in DATA.values()), *LOADERS): assert path not in dirty, path


def bind():
    clean()
    assert not (ROOT / RECEIPT).exists()
    head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip()
    original = {path: (ROOT / path).read_bytes() for path in (*DATA.values(), *LOADERS)}
    old = {i: json.loads(original[path]) for i, path in DATA.items()}
    assert all(old[i]['manifest'] == '871_156598' and old[i]['mapClassId'] == i
               and len(old[i]['regions']) == {12:99, 13:106, 14:111}[i] for i in DATA)
    metas = {path: sha((ROOT / (path + '.meta')).read_bytes()) for path in DATA.values()}
    os.environ['PATH'] = 'D:/Tool/Unity/Editor/Data/NetCoreRuntime' + os.pathsep + os.environ.get('PATH', '')
    native, languages = {}, []
    with Apk.current() as apk:
        assert apk.version == '911_156995'
        code = apk.source.prepared_path / 'official-code'
        constructors, schemas = Constructors(code), CurrentSchemas()

        def raw(bundle, suffix):
            obj = apk.asset(bundle, suffix)
            data = obj.read().m_Script.encode('utf-8', 'surrogateescape')
            native[suffix] = {'source': apk.provenance(obj), 'payload_sha256': sha(data)}
            return data

        region_rows = constructors.table(raw('config_luban_map', '/map_region.g.bytes'), 'TbMapRegionInfo')
        settings = constructors.table(raw('config_luban', '/game_settings.g.bytes'), 'TbGameSettings')
        settings = settings[0] if isinstance(settings, list) else settings
        color_obj = apk.asset('scriptableconfig_modules_combatrating', '/CombatRatingConfig.asset')
        color_fields = schemas.read(color_obj)
        native['combatRatingColors'] = {'source': apk.provenance(color_obj),
                                        'object_sha256': sha(color_obj.get_raw_data())}
        colors = [dict(type=row['Key'], colors=color_fields['mColorTemplates'][row['Value']]['LevelColors']['mSerializeBuffer'])
                  for row in color_fields['mTypeToThemes']['mSerializeBuffer']]
        translated = {}
        for name in LANGUAGE:
            bundle = apk.reader.read('WwiseBnk', name)
            data = bundle.data
            assert data is not None
            count = struct.unpack_from('<i', data)[0]
            start = 4 + count * 12
            assert count >= 0 and start <= len(data)
            for index in range(count):
                identity, offset = struct.unpack_from('<Qi', data, 4 + index * 12)
                position = start + offset
                assert offset >= 0 and position + 2 <= len(data)
                length = struct.unpack_from('<H', data, position)[0]
                assert position + 2 + length <= len(data)
                translated[identity] = data[position + 2:position + 2 + length].decode('utf-8')
            languages.append({'name': name, 'source': dict(bundle.provenance), 'sha256': sha(data)})
        for map_id, value in old.items():
            assert value['suppressUnlockRank'] == settings['SuppressUnlockRank']
            rows = [dict(row) for row in region_rows if row['ClassId'] == map_id]
            for row in rows:
                row['RecommendCombatRatingIndex'] = settings['RecommendCombatRatingIndex']
                row['HasCombatRatingLevelValues'] = row['CombatRatingLevelValues'] is not None
            rows = json.loads(json.dumps(rows, ensure_ascii=False))
            assert rows == value['regions'], map_id
            navigation = ground(raw('config_ec_maprootentitylite', f'/{map_id}.g.bytes'))
            placement = entities(raw('config_mapinfowrap', f'/mapinfowrap_{map_id}.g.bytes'))
            assert navigation['id'] == map_id and navigation['size'] == [value['width'], value['height']]
            assert navigation['origin'] == value['origin']
            area_region = {area: row['Region'] for row in rows for area in row['Areas'] or []}
            assert [area_region.get(cell[0], -1) for row in navigation['cells'] for cell in row] == value['regionGrid']
            assert [placement['progress'].get(i, placement['progress'].get(str(i), 0))
                    for i in range(len(rows))] == value['maxProgress']
            if 'combatRatingColors' in value: assert colors == value['combatRatingColors']
            for row in value.get('texts', []):
                key = row['key']
                assert translated.get(xxhash.xxh64_intdigest(key.encode('utf-8')), key) == row['value'], key

        def enum_values(name):
            path = code / 'common-source/Common' / (name + '.cs')
            return {value: index for index, value in enumerate(re.findall(r'(?m)^\t(\w+),?$', path.read_text(encoding='utf-8')))}

        subranks, ranks = enum_values('SubRank'), enum_values('Rank')
        enum_path = code / 'common-source/Common/EnumExt.cs'
        text = enum_path.read_text(encoding='utf-8')
        text = text[text.index('public static Rank ToRank(this SubRank subRank)'):]
        text = text[:text.index('\t\tdefault:')]
        rank_map = {}
        for cases, rank in re.findall(r'((?:\t\tcase SubRank\.\w+:\n)+)\t\t\treturn Rank\.(\w+);', text):
            for subrank in re.findall(r'SubRank\.(\w+):', cases): rank_map[subranks[subrank]] = ranks[rank]
        assert set(rank_map) == set(subranks.values())
        for value in old.values():
            if 'subRankToRank' in value:
                assert [rank_map[i] for i in range(len(rank_map))] == value['subRankToRank']
        code_paths = [enum_path, code / 'common-source/Common/SubRank.cs', code / 'common-source/Common/Rank.cs']
        for name, content in constructors.sources.items():
            if not content: continue
            candidates = (code / 'common-source/Common' / (name + '.cs'),
                          code / 'common-source/Common.LubanGen' / (name + '.cs'))
            if name in ('Pos2d', 'Vector2', 'Vector3'): candidates = candidates[1:]
            code_paths.append(next(path for path in candidates if path.is_file()))
        verified_code = apk.source.verify_code_files(sorted(set(code_paths)))
        apk_hash = apk.source.apk_sha256
    outputs = {}
    for path in DATA.values():
        assert original[path].count(b'871_156598') == 1
        outputs[path] = original[path].replace(b'871_156598', b'911_156995')
    for path, value in LOADERS.items():
        before = value.encode()
        assert original[path].count(before) == 1, path
        outputs[path] = original[path].replace(before, before.replace(b'871_156598', b'911_156995'))
    proof = {'manifest': '911_156995', 'apk_sha256': apk_hash, 'previous_head': head,
             'native_inputs': native, 'language_inputs': languages, 'schemas': schemas.records,
             'official_code': verified_code,
             'binding_tool': {'path': Path(__file__).relative_to(ROOT).as_posix(),
                              'sha256': sha(Path(__file__).read_bytes())},
             'operation': 'Bind existing Map12–14 regions, navigation, progress, texts and display settings to identical current inputs.',
             'meta_sha256': metas, 'previous_outputs': {path: sha(raw) for path, raw in original.items()},
             'outputs': {path: sha(raw) for path, raw in outputs.items()}}
    receipt = (json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    clean()
    assert subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip() == head
    for path, raw in original.items(): assert (ROOT / path).read_bytes() == raw, path
    for path, digest in metas.items(): assert sha((ROOT / (path + '.meta')).read_bytes()) == digest
    for path, raw in outputs.items(): (ROOT / path).write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(receipt)
    print('Bound existing Map12–14 region label data to the current source.')


if __name__ == '__main__':
    bind()
