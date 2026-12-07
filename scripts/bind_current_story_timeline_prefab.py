"""Bind the installed story Timeline prefab to byte-identical current native objects."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/official-map/story-timeline-source-manifest.json'
BINDING_PROOF = 'assets/reference/official-map/current-story-timeline-bindings-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-story-timeline-prefab-source-manifest.json'
CATALOG = 'unity/Assets/Official/StoryUI/Timeline/Resources/StoryUI/Timeline/bindings.json'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'story-timeline-prefab-source-proof'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    assert source.version == '911_156995'
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692' and history['prefab']['name'] == 'Earthquake1'
    binding = json.loads(read(BINDING_PROOF))
    assert binding['manifest'] == source.version and binding['apk_sha256'] == source.apk_sha256
    catalog_row, = [row for row in binding['outputs'] if row['path'] == CATALOG]
    assert sha(read(CATALOG)) == catalog_row['sha256']
    installed = []
    for row in history['installed']:
        if row['path'] == CATALOG:
            continue
        raw = read(row['path'])
        assert sha(raw) == row['sha256'], row['path']
        installed.append(row)
    assert any(row['path'].endswith('/Earthquake1.prefab') for row in installed)
    previous = history['prefab']['originalSource']
    assert previous['manifest'] == history['manifest']
    path = '.tools/source-packages/cloud/DefaultPackage/' + previous['bundle_hash'] + '.bundle'
    raw = read(path)
    assert len(raw) == previous['bundle_size'] and sha(raw) == previous['bundle_sha256']
    assert hashlib.md5(raw).hexdigest() == previous['bundle_hash']
    original = {str(obj.path_id): obj for obj in UnityPy.load(Apk.decode(raw)).objects}
    objects = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current = {str(obj.path_id): obj for obj in apk.objects(previous['bundle'])}
        assert original.keys() == current.keys() and len(original) == 36
        for key in sorted(original):
            old, new = original[key], current[key]
            assert old.type == new.type and old.assets_file.version == new.assets_file.version
            assert old.assets_file.name.lower() == new.assets_file.name.lower()
            assert old.get_raw_data() == new.get_raw_data()
            old_external = [row.path.lower() for row in old.assets_file.externals]
            new_external = [row.path.lower() for row in new.assets_file.externals]
            assert old_external == new_external
            objects.append(dict(path_id=key, type=old.type.name, sha256=sha(old.get_raw_data()),
                                source=apk.provenance(new), external_references=new_external))
        for row in history['dependencies'].values():
            key = row['source']['path_id']
            assert sha(original[key].get_raw_data()) == row['original_sha256']
        root = current[previous['path_id']]
        assert root.type.name == 'GameObject' and root.read().m_Name == 'Earthquake1'
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/prepare_story_timeline.py', Path(__file__).relative_to(ROOT).as_posix()):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                historical_bundle=dict(source=previous, sha256=sha(raw), bytes=len(raw)),
                native_objects=objects, installed_outputs=installed, format_changed=False,
                operation='Verify the complete installed Timeline prefab source bundle against the current source: all native object bytes, types, identities and external reference tables are identical. Preserve the existing converted prefab, graph assets and GUIDs.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged current source equivalence for the existing story Timeline prefab.')


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'story-timeline-prefab-source-proof'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in plan['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Installed current source equivalence for the existing story Timeline prefab.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
