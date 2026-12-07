"""Bind the existing whale-island standalone configuration to identical current tables."""
import argparse
import json
from pathlib import Path
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from official_tables import Constructors
import prepare_map16_alone_configuration as previous_extractor
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/official-map/map16-alone-configuration-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map16-alone-configuration-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Map16/world-alone-configuration.json'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'map16-alone-configuration-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and history['mapClassId'] == 16
    output = {row['path']: row['sha256'] for row in history['outputs']}
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(before) == output[TARGET] and sha(meta) == output[TARGET + '.meta']
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and old['mapClassId'] == 16
    source = OfficialSource()
    assert source.version == '911_156995'
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    native_inputs = []
    with Apk() as apk:
        assert apk.version == source.version

        def table(bundle, suffix, kind):
            obj = apk.asset(bundle, suffix)
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            native_inputs.append(dict(source=apk.provenance(obj), payload_sha256=sha(raw),
                                      bytes=len(raw), constructor=kind))
            return constructors.table(raw, kind)

        maps = table('config_luban_map', '/map_world_alone.g.bytes', 'TbMapWorldAloneInfo')
        conditions = table('config_luban', '/conditions.g.bytes', 'TbConditionInfo')
        stories = table('config_luban', '/story.g.bytes', 'TbStoryInfo')
    previous_extractor.VERSION = source.version
    current = previous_extractor.extract_configuration(maps, conditions, stories)
    current['manifest'] = old['manifest']
    assert current == old, 'Current whale-island configuration changed; review the migration.'
    assert before.count(b'884_156692') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    code_paths = []
    for name, content in constructors.sources.items():
        if not content:
            continue
        candidates = [code / 'common-source/Common' / (name + '.cs'),
                      code / 'common-source/Common.LubanGen' / (name + '.cs')]
        code_paths.append(next(path for path in candidates if path.exists()))
    for path, digest in source.verify_code_files(sorted(set(code_paths))).items():
        assert sha(read(path)) == digest
    for path in ('official-source.json', 'scripts/official_apk.py', 'scripts/official_source.py',
                 'scripts/official_tables.py', 'scripts/official_metadata.py',
                 'scripts/prepare_map16_alone_configuration.py', Path(__file__).relative_to(ROOT).as_posix(),
                 'unity/Assets/Game/Runtime/Offline/Progression/OfflineMainlineProgressSession.Map16Preparation.cs'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'world-alone-configuration.json').write_bytes(payload)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                native_inputs=native_inputs, format_changed=False,
                outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta))],
                operation='Decode the current standalone map, existing condition and seven existing story rows. Preserve the identical installed values, ordering and metadata and update their source version.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged identical current whale-island standalone configuration.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'map16-alone-configuration-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    payload = (folder / 'world-alone-configuration.json').read_bytes()
    assert sha(payload) == row['sha256'] and sha((ROOT / TARGET).read_bytes()) == row['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current whale-island standalone configuration source version.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
