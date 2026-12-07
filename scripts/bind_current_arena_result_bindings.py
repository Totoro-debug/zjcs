"""Bind the existing arena result text and timing to identical current inputs."""
import argparse
import json
from pathlib import Path
import re
import struct
import subprocess

import xxhash
from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/arena-result-native-source-manifest.json'
PREFAB_PROOF = 'assets/reference/current-arena-result-panel-prefab-source-manifest.json'
RECEIPT = 'assets/reference/current-arena-result-bindings-source-manifest.json'
TARGET = 'unity/Assets/Official/Combat/ArenaResult/bindings.json'
PREFAB = 'unity/Assets/Official/Combat/ArenaResult/GameEndPanelArena.prefab'
LANGUAGE = ('wwisebnk_assets_launch_config_binary_language_zh_cn_text_g_bytes.rawfile',
            'wwisebnk_assets_config_binary_language_zh_cn_text_g_bytes.rawfile')


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'arena-result-bindings-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(before) == history['installed_output_sha256'][TARGET]
    assert sha(meta) == history['installed_output_sha256'][TARGET + '.meta']
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and old['schema'] == 1
    assert set(old) == {'schema', 'manifest', 'texts', 'end_delays'}
    source = OfficialSource()
    assert source.version == '911_156995'
    proof = json.loads(read(PREFAB_PROOF))
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert proof['output']['path'] == PREFAB and sha(read(PREFAB)) == proof['output']['sha256']
    assert sha(read(PREFAB + '.meta')) == proof['output']['meta_sha256']
    text_keys = {row['key'] for row in old['texts']}
    prefab_keys = {key.strip().strip("\"'") for key in
                   re.findall(r'(?m)^  myKey: (.+)$', (ROOT / PREFAB).read_text(encoding='utf8'))}
    prefab_keys.discard('')
    assert prefab_keys <= text_keys
    code = source.prepared_path / 'official-code'
    code_receipt = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code_receipt['manifest'] == source.version and code_receipt['apk_sha256'] == source.apk_sha256
    metadata = (code / 'global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code_receipt['metadata_sha256']
    constructors = Constructors(code)
    languages, translated = [], {}
    with Apk() as apk:
        assert apk.version == source.version
        obj = apk.asset('config_luban', '/game_settings.g.bytes')
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        settings = constructors.table(raw, 'TbGameSettings')
        settings = settings[0] if isinstance(settings, list) else settings
        settings_source = dict(source=apk.provenance(obj), payload_sha256=sha(raw), bytes=len(raw))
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
    assert old['end_delays'] == dict(normal=settings['GameEndDelayTime'],
                                     round_limit=settings['GameEndOverRoundDelayTime'])
    for row in old['texts']:
        assert translated[xxhash.xxh64_intdigest(row['key'].encode('utf8'))] == row['text'], row['key']
    paths = []
    for name, content in constructors.sources.items():
        if not content:
            continue
        candidates = (code / 'common-source/Common' / (name + '.cs'),
                      code / 'common-source/Common.LubanGen' / (name + '.cs'))
        paths.append(next(path for path in candidates if path.is_file()))
    for path, digest in source.verify_code_files(sorted(set(paths))).items():
        assert sha(read(path)) == digest
    assert before.count(b'884_156692') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    for path in ('official-source.json', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/official_tables.py', 'scripts/official_metadata.py',
                 'scripts/prepare_arena_result_native.py', Path(__file__).relative_to(ROOT).as_posix(),
                 'unity/Assets/Game/Runtime/Presentation/Home/ArenaResultWindow.cs',
                 'unity/Assets/Game/Runtime/Presentation/Home/OfficialArenaResultAssets.cs'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'bindings.json').write_bytes(payload)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                settings_input=settings_source, language_inputs=languages, prefab_keys=sorted(prefab_keys),
                format_changed=False,
                outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta))],
                operation='Compare all existing arena result text keys and end delays against the selected current official language and settings, and retain their identical values and format while updating the source version.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged identical current arena result text and timing.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'arena-result-bindings-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    payload = (folder / 'bindings.json').read_bytes()
    assert sha(payload) == row['sha256'] and sha((ROOT / TARGET).read_bytes()) == row['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current arena result binding source version.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
