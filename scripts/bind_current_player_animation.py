"""Bind the installed player animation projection to identical current objects."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from bind_current_map14_environment_prefabs import pointers
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_map13_ui_particles import scalar_changes

HISTORY = 'assets/reference/battle-animation/player-animation-binding-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-player-animation-binding-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Combat/player-animation-binding.json'
BUNDLE = 'defaultpackage_assets_prefabs_ecentity_fight_fightcharacter_3100.bundle'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'player-animation-current-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and len(history['originals']) == 11
    before, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(before) == history['outputs'][TARGET] and sha(meta) == history['outputs'][TARGET + '.meta']
    assert sha(read('scripts/prepare_battle_player_animation_binding.py')) == history['generator_sha256']
    old = json.loads(before)
    assert old['manifest'] == history['manifest']
    previous_source = history['originals'][0]['source']
    assert previous_source['manifest'] == history['manifest'] and previous_source['bundle'] == BUNDLE
    old_path = work / 'grid-motion-884-inputs' / (previous_source['bundle_hash'] + '.bundle')
    raw = old_path.read_bytes()
    assert len(raw) == previous_source['bundle_size'] and sha(raw) == previous_source['bundle_sha256']
    assert hashlib.md5(raw).hexdigest() == previous_source['bundle_hash']
    old_env = UnityPy.load(Apk.decode(raw))
    old_objects = {str(obj.path_id): obj for obj in old_env.objects}
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    objects = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current_objects = {str(obj.path_id): obj for obj in apk.objects(BUNDLE)}
        for row in history['originals']:
            previous = row['source']
            assert previous['manifest'] == history['manifest'] and previous['bundle_hash'] == previous_source['bundle_hash']
            original, current = old_objects[previous['path_id']], current_objects[previous['path_id']]
            assert original.type == current.type and original.assets_file.version == current.assets_file.version
            assert original.assets_file.name.lower() == current.assets_file.name.lower()
            assert sha(original.get_raw_data()) == row['sha256'] and original.get_raw_data() == current.get_raw_data()
            old_fields = schemas.read(original) if original.type.name == 'MonoBehaviour' else original.read_typetree(check_read=True)
            fields = schemas.read(current) if current.type.name == 'MonoBehaviour' else current.read_typetree(check_read=True)
            assert not scalar_changes(old_fields, fields)
            old_external = [e.path.lower() for e in original.assets_file.externals]
            current_external = [e.path.lower() for e in current.assets_file.externals]
            refs = []
            for field, pointer in pointers(fields):
                if pointer['m_FileID']:
                    cab = current_external[pointer['m_FileID'] - 1]
                    assert old_external[pointer['m_FileID'] - 1] == cab
                else:
                    cab = current.assets_file.name.lower()
                refs.append(dict(field=field, pointer=pointer, cab=cab))
            objects.append(dict(historical_source=previous, historical_sha256=row['sha256'],
                                source=apk.provenance(current), object_sha256=sha(current.get_raw_data()), references=refs))
    assert before.count(b'884_156692') == 1
    payload = before.replace(b'884_156692', source.version.encode())
    current = json.loads(payload)
    assert current['manifest'] == source.version
    current['manifest'] = old['manifest']
    assert current == old
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/official_apk.py',
                 'scripts/bind_current_map14_environment_prefabs.py', 'scripts/refresh_current_map13_ui_particles.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'player-animation-binding.json').write_bytes(payload)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                  historical_bundle=dict(source=previous_source, sha256=sha(raw), bytes=len(raw)), native_objects=objects,
                  outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(payload), meta_sha256=sha(meta), format_change=False)],
                  generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
                  operation='Retain the existing player animation projection after verifying all 11 original native objects and their actual references against the current source. Update its version without changing the binding values or format; attachments retain separate provenance.')
    (folder / 'plan.json').write_bytes(encode(result))
    print('Staged existing player animation binding:', folder)


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'player-animation-current-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists() and sha(Path(__file__).read_bytes()) == plan['generator']['sha256']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    payload = (folder / 'player-animation-binding.json').read_bytes()
    assert sha(payload) == row['sha256'] and sha((ROOT / TARGET).read_bytes()) == row['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current player animation binding source version.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
