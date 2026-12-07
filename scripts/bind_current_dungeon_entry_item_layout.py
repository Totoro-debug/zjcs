"""Bind the installed daily-dungeon entry item layout to its identical current graph."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from bind_current_map14_environment_prefabs import hierarchy
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from refresh_current_home_tip_source_objects import encode, sha

HISTORY = 'assets/reference/dungeon-ui/matching-panel-source-manifest.json'
IMAGES = 'assets/reference/dungeon-ui/current-native-image-bindings-source-manifest.json'
NATIVE = 'assets/reference/dungeon-ui/884_156692/prefab-binding-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Dungeons/matching-panel-bindings.json'
RECEIPT = 'assets/reference/dungeon-ui/current-entry-item-layout-source-manifest.json'
BUNDLE = 'defaultpackage_assets_prefabs_ui_dailydungeon.bundle'
NAME = 'DailyDungeonEntryPanelItem'
HISTORICAL_REVISION = '1e21243ebc'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'current-dungeon-entry-item-layout-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw
    history = json.loads(read(HISTORY))
    images = json.loads(read(IMAGES))
    native = json.loads(read(NATIVE))
    assert history['manifest'] == native['manifest'] == '884_156692' and images['manifest'] == '911_156995'
    data, meta = read(TARGET), read(TARGET + '.meta')
    installed, = [row for row in images['installed_outputs'] if row['path'] == TARGET]
    assert sha(data) == installed['sha256']
    historical_raw = subprocess.check_output(['git', 'show', HISTORICAL_REVISION + ':' + TARGET], cwd=ROOT)
    assert sha(historical_raw.replace(b'\r\n', b'\n')) == history['output']['sha256']
    old_doc, doc = json.loads(historical_raw), json.loads(data)
    old_row, = [row for row in old_doc['prefabs'] if row['name'] == NAME]
    row, = [row for row in doc['prefabs'] if row['name'] == NAME]
    assert row == old_row and row['sourceManifest'] == '884_156692'
    sources = [value for value in history['sources'] if value.get('prefab') == NAME]
    assert len(sources) == 14 and all(value['source']['bundle'] == BUNDLE for value in sources)
    native_row, = [value for value in native['prefabs'] if value['name'] == NAME]
    source_row = native_row['source']
    root_row, = [value for value in sources if 'fields' not in value]
    assert root_row['source']['path_id'] == source_row['path_id']
    old_path = '.tools/source-packages/extracted/' + BUNDLE
    old_bundle = read(old_path)
    assert len(old_bundle) == source_row['bundle_size'] and sha(old_bundle) == source_row['bundle_sha256']
    assert hashlib.md5(old_bundle).hexdigest() == source_row['bundle_hash']
    old = {str(obj.path_id): obj for obj in UnityPy.load(Apk.decode(old_bundle)).objects}
    source = OfficialSource()
    assert source.version == '911_156995'
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        current = {str(obj.path_id): obj for obj in apk.objects(BUNDLE)}
        root_id = source_row['path_id']
        previous_graph, current_graph = hierarchy(old[root_id]), hierarchy(current[root_id])
        assert previous_graph.keys() == current_graph.keys() and len(current_graph) == 297
        assert [entry.path.lower() for entry in old[root_id].assets_file.externals] == [entry.path.lower() for entry in current[root_id].assets_file.externals]
        graph = []
        for pid in sorted(current_graph):
            original, obj = previous_graph[pid], current_graph[pid]
            assert original.type.name == obj.type.name and original.get_raw_data() == obj.get_raw_data()
            graph.append(dict(path_id=pid, type=obj.type.name, sha256=sha(obj.get_raw_data())))
        selected = []
        for value in sources:
            obj = current[str(value['source']['path_id'])]
            assert sha(obj.get_raw_data()) == value['payload_sha256']
            selected.append(dict(source=apk.provenance(obj), sha256=value['payload_sha256']))
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_apk.py',
                 'scripts/prepare_dungeon_matching_panels.py', Path(__file__).relative_to(ROOT)):
        read(name)
    old_token = b'"name": "DailyDungeonEntryPanelItem",\n      "sourceManifest": "884_156692"'
    new_token = b'"name": "DailyDungeonEntryPanelItem",\n      "sourceManifest": "911_156995"'
    assert data.count(old_token) == 1
    updated = data.replace(old_token, new_token)
    updated_doc = json.loads(updated)
    updated_row, = [value for value in updated_doc['prefabs'] if value['name'] == NAME]
    assert updated_row == dict(row, sourceManifest='911_156995')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'matching-panel-bindings.json').write_bytes(updated)
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                historical_revision=HISTORICAL_REVISION, historical_catalog_sha256=sha(historical_raw),
                source=source_row, native_graph=graph, projected_sources=selected,
                output=dict(path=TARGET, previous_sha256=sha(data), sha256=sha(updated), meta_sha256=sha(meta)),
                operation='Bind only the already installed daily-dungeon entry item projection to the byte-identical current native hierarchy and its unchanged ordered external references. Preserve all other mixed-version rows and the shared document format.')
    (folder / 'plan.json').write_bytes(encode(plan))
    print('Staged the identical current daily-dungeon entry item layout.')


def install(work):
    work = work.resolve()
    folder = work / 'current-dungeon-entry-item-layout-stage'
    plan = json.loads((folder / 'plan.json').read_bytes())
    source = OfficialSource()
    assert source.version == plan['manifest'] and source.apk_sha256 == plan['apk_sha256']
    assert not (ROOT / RECEIPT).exists()
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    data = (folder / 'matching-panel-bindings.json').read_bytes()
    assert sha(data) == plan['output']['sha256'] and sha((ROOT / TARGET).read_bytes()) == plan['output']['previous_sha256']
    (ROOT / TARGET).write_bytes(data)
    (ROOT / RECEIPT).write_bytes(encode(plan))
    print('Bound the current daily-dungeon entry item layout.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
