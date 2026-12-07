"""Bind existing movement animation cues to identical current native objects."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from bind_current_map14_environment_prefabs import pointers
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_map13_ui_particles import scalar_changes

HISTORY = 'assets/reference/battle-animation/move-animators-source-manifest.json'
RECEIPT = 'assets/reference/battle-animation/current-move-animators-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Combat/move-animators.json'


def normalize(value):
    if isinstance(value, dict):
        return {key: normalize(child) for key, child in value.items()}
    if isinstance(value, list):
        return [normalize(child) for child in value]
    if value == 'Infinity':
        return float('inf')
    if value == '-Infinity':
        return float('-inf')
    return value


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    directory = work / 'move-animators-current-stage'
    assert not directory.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        data = (ROOT / path).read_bytes()
        inputs[path] = sha(data)
        return data

    source = OfficialSource()
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    before, meta = read(TARGET), read(TARGET + '.meta')
    expected = {row['path']: row['sha256'] for row in history['outputs']}
    assert expected[TARGET] == sha(before) and expected[TARGET + '.meta'] == sha(meta)
    old = json.loads(before)
    assert old['manifest'] == history['manifest'] and len(old['skills']) == 21
    generator = history['generator']
    assert sha(read(generator['path'])) == generator['sha256']
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == record['decoded_sha256']
    metadata = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    old_envs, current_objects, bundles, objects = {}, {}, {}, []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for row in history['objects']:
            previous = row['source']
            assert previous['manifest'] == history['manifest']
            bundle_hash, name, path_id = previous['bundle_hash'], previous['bundle'], previous['path_id']
            if bundle_hash not in old_envs:
                raw = (work / 'grid-motion-884-inputs' / (bundle_hash + '.bundle')).read_bytes()
                assert hashlib.md5(raw).hexdigest() == bundle_hash
                assert sha(raw) == previous.get('raw_sha256', previous.get('bundle_sha256'))
                assert len(raw) == previous.get('raw_size', previous.get('bundle_size'))
                old_envs[bundle_hash] = UnityPy.load(Apk.decode(raw))
                bundles[bundle_hash] = dict(sha256=sha(raw), bytes=len(raw), source=previous,
                    historical_url='https://zhangjcsdl.leiting.com/patch/202610291150884/Android/DefaultPackage/' + bundle_hash + '.bundle')
            if name not in current_objects:
                current_objects[name] = {str(o.path_id): o for o in apk.objects(name)}
            original, = [o for o in old_envs[bundle_hash].objects if str(o.path_id) == path_id]
            current = current_objects[name][path_id]
            assert original.type == current.type and original.assets_file.version == current.assets_file.version
            assert original.assets_file.name.lower() == current.assets_file.name.lower()
            historical = normalize(row['fields'])
            previous_fields = schemas.read(original) if original.type.name == 'MonoBehaviour' else original.read_typetree(check_read=True)
            current_fields = schemas.read(current) if current.type.name == 'MonoBehaviour' else current.read_typetree(check_read=True)
            assert not scalar_changes(historical, previous_fields), ('Historical projection changed', name, path_id)
            old_refs, current_refs = dict(pointers(historical)), dict(pointers(current_fields))
            assert old_refs.keys() == current_refs.keys()
            old_external = [e.path.lower() for e in original.assets_file.externals]
            current_external = [e.path.lower() for e in current.assets_file.externals]
            replacements, reindexed = {}, []
            for field, pointer in current_refs.items():
                prior = old_refs[field]
                assert prior['m_PathID'] == pointer['m_PathID'] and bool(prior['m_FileID']) == bool(pointer['m_FileID'])
                if pointer['m_FileID']:
                    assert old_external[prior['m_FileID'] - 1] == current_external[pointer['m_FileID'] - 1]
                if prior['m_FileID'] != pointer['m_FileID']:
                    new = struct.pack('<iq', pointer['m_FileID'], pointer['m_PathID'])
                    old_bytes = struct.pack('<iq', prior['m_FileID'], prior['m_PathID'])
                    assert new not in replacements or replacements[new] == old_bytes
                    replacements[new] = old_bytes
                    reindexed.append(dict(field=field, historical_file_id=prior['m_FileID'], current_file_id=pointer['m_FileID']))
            changed = [p for p, _, _ in scalar_changes(historical, current_fields)
                       if p[-1] not in ('m_FileID', 'm_PathID')]
            assert not changed, (name, path_id, changed)
            current_raw = current.get_raw_data()
            restored = re.sub(b'|'.join(re.escape(k) for k in replacements),
                              lambda match: replacements[match[0]], current_raw) if replacements else current_raw
            assert restored == original.get_raw_data(), ('Native content changed', name, path_id)
            objects.append(dict(historical_source=previous, historical_sha256=sha(original.get_raw_data()),
                                source=apk.provenance(current), object_sha256=sha(current_raw),
                                restored_sha256=sha(restored), reindexed=reindexed))
    assert len(objects) == len(history['objects']) == 140
    assert before.count(b'884_156692') == 1
    updated = before.replace(b'884_156692', source.version.encode())
    parsed = json.loads(updated)
    assert parsed['manifest'] == source.version
    parsed['manifest'] = old['manifest']
    assert parsed == old
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/official_apk.py',
                 'scripts/bind_current_map14_environment_prefabs.py', 'scripts/refresh_current_map13_ui_particles.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    directory.mkdir()
    (directory / 'move-animators.json').write_bytes(updated)
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                  historical_bundles=bundles, native_objects=objects,
                  outputs=[dict(path=TARGET, previous_sha256=sha(before), sha256=sha(updated), meta_sha256=sha(meta), format_change=False)],
                  generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
                  operation='Retain the existing 21 movement animation projections after comparing all historical fields and complete native bytes to current objects, restoring only external reference indices. Update the source version without changing any animation cue values or formats; movement rule selection keeps its separate provenance.')
    (directory / 'plan.json').write_bytes(encode(result))
    print('Staged 21 existing movement animation sets:', directory)


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    directory = work / 'move-animators-current-stage'
    plan = json.loads((directory / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists() and sha(Path(__file__).read_bytes()) == plan['generator']['sha256']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    payload = (directory / 'move-animators.json').read_bytes()
    assert sha(payload) == row['sha256'] and sha((ROOT / TARGET).read_bytes()) == row['previous_sha256']
    assert sha((ROOT / (TARGET + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / TARGET).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current movement animation source version and provenance.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
