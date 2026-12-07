"""Bind the existing travel-note entry projection to current native fields."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource
from prepare_dungeon_ui_bindings import relative_transform_path, route_texts
from refresh_current_home_tip_source_objects import encode, sha
from stage_current_partner_detail_prefab_components import normalize

HISTORY = 'assets/reference/dungeon-ui/matching-panel-source-manifest.json'
IMAGES = 'assets/reference/dungeon-ui/current-native-image-bindings-source-manifest.json'
ITEM = 'assets/reference/dungeon-ui/current-entry-item-layout-source-manifest.json'
TARGET = 'unity/Assets/Game/Resources/Dungeons/matching-panel-bindings.json'
RECEIPT = 'assets/reference/dungeon-ui/current-travel-entry-layout-source-manifest.json'
NAME = 'TravelNotesPanel'
BUNDLE = 'defaultpackage_assets_prefabs_ui_home.bundle'


def stage(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    folder = work / 'current-travel-entry-layout-stage'
    assert not folder.exists() and not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        path = Path(path).as_posix()
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw
    history, images, item = (json.loads(read(path)) for path in (HISTORY, IMAGES, ITEM))
    assert history['manifest'] == '884_156692' and images['manifest'] == item['manifest'] == '911_156995'
    data, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(data) == item['output']['sha256']
    previous_catalog = subprocess.check_output(['git', 'show', '1e21243ebc:' + TARGET], cwd=ROOT)
    image_catalog = subprocess.check_output(['git', 'show', 'a2019b7d02:' + TARGET], cwd=ROOT)
    assert sha(previous_catalog.replace(b'\r\n', b'\n')) == history['output']['sha256']
    image_output, = [entry for entry in images['installed_outputs'] if entry['path'] == TARGET]
    assert sha(image_catalog) == image_output['sha256']
    def selected(raw):
        row, = [value for value in json.loads(raw)['prefabs'] if value['name'] == NAME]
        return row
    previous, row = selected(previous_catalog), selected(data)
    assert row == selected(image_catalog) and row['sourceManifest'] == '884_156692'
    old_layout, new_layout = json.loads(previous['layoutJson']), json.loads(row['layoutJson'])
    assert previous.keys() == row.keys() and all(previous[key] == row[key] for key in row if key != 'layoutJson')
    assert old_layout.keys() == new_layout.keys() and all(old_layout[key] == new_layout[key] for key in old_layout if key != 'travelEntries')
    # The prior 911 image migration changes only three already-installed sprite hashes.
    for old_entry, new_entry in zip(old_layout['travelEntries'], new_layout['travelEntries']):
        assert old_entry.keys() == new_entry.keys()
        assert all(old_entry[key] == new_entry[key] for key in old_entry if key != 'sprites')
        assert len(old_entry['sprites']) == len(new_entry['sprites'])
        for old_sprite, new_sprite in zip(old_entry['sprites'], new_entry['sprites']):
            old_copy, new_copy = json.loads(json.dumps(old_sprite)), json.loads(json.dumps(new_sprite))
            old_copy['sprite'].pop('sha256'); new_copy['sprite'].pop('sha256')
            assert old_copy == new_copy
    assert len(old_layout['travelEntries']) == len(new_layout['travelEntries'])
    rows = [value for value in history['sources'] if value.get('prefab') == NAME]
    root_row, = [value for value in rows if 'fields' not in value]
    assert len(rows) == 146 and all(value['source']['bundle'] == BUNDLE for value in rows)
    old_bundle = read('.tools/source-packages/extracted/' + BUNDLE)
    old_source = root_row['source']
    assert sha(old_bundle) == old_source.get('raw_sha256', old_source.get('bundle_sha256'))
    assert hashlib.md5(old_bundle).hexdigest() == old_source['bundle_hash']
    old = {str(obj.path_id): obj for obj in UnityPy.load(Apk.decode(old_bundle)).objects}
    source = OfficialSource()
    assert source.version == '911_156995'
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, record in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT))) == record['decoded_sha256']
    schemas = CurrentSchemas(managed)
    selected_sources = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        current = {str(obj.path_id): obj for obj in apk.objects(BUNDLE)}
        pid = old_source['path_id']
        before_paths = {'/'.join(map(str, path)): names for _,path,names,_ in relative_transform_path(old[pid].read())}
        after_paths = {'/'.join(map(str, path)): names for _,path,names,_ in relative_transform_path(current[pid].read())}
        assert before_paths == after_paths and len(before_paths) == 356
        assert old[pid].get_raw_data() == current[pid].get_raw_data()
        for value in rows:
            if 'fields' not in value:
                continue
            pid = value['source']['path_id']
            obj = current[pid]
            fields = schemas.read(obj)
            assert normalize(value['fields'], old[pid]) == normalize(fields, obj), pid
            selected_sources.append(dict(source=apk.provenance(obj), sha256=sha(obj.get_raw_data()),
                                         previous_sha256=value['payload_sha256']))
        levels = [level for entry in new_layout['travelEntries'] for level in entry['levels']]
        keys = {level[key + 'Key'] for level in levels for key in ('title', 'layer')}
        texts, language_sources, missing = route_texts(apk, keys, keys)
        assert not missing
        current_text = {value['key']: value['value'] for value in texts}
        assert all(level[key + 'Format'] == current_text[level[key + 'Key']] for level in levels for key in ('title', 'layer'))
    for name in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/prepare_dungeon_matching_panels.py', Path(__file__).relative_to(ROOT)):
        read(name)
    old_token = b'"name": "TravelNotesPanel",\n      "sourceManifest": "884_156692"'
    new_token = b'"name": "TravelNotesPanel",\n      "sourceManifest": "911_156995"'
    assert data.count(old_token) == 1
    updated = data.replace(old_token, new_token)
    assert selected(updated) == dict(row, sourceManifest='911_156995')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    folder.mkdir()
    (folder / 'matching-panel-bindings.json').write_bytes(updated)
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
                 historical_catalog_sha256=sha(previous_catalog), image_catalog_sha256=sha(image_catalog),
                 native_root=old_source, hierarchy_paths=before_paths, selected_sources=selected_sources,
                 language_sources=language_sources, schemas=schemas.records,
                 output=dict(path=TARGET, previous_sha256=sha(data), sha256=sha(updated), meta_sha256=sha(meta)),
                 operation='Bind only the existing travel-note entry projection to the current official fields, hierarchy paths, localized text and previously updated image references. Keep the shared mixed-source catalog and other prefab resources independently sourced.')
    (folder / 'plan.json').write_bytes(encode(proof))
    print('Staged current travel-note entry layout source.')


def install(work):
    work = work.resolve()
    folder = work / 'current-travel-entry-layout-stage'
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
    print('Bound current travel-note entry layout source.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    (stage if args.mode == 'stage' else install)(args.work)
