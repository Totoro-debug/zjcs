"""Bind installed 884 trial prefabs to their authenticated current sources."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess

from bind_current_region_label_graphs import pointers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT, UnityPy
from official_source import OfficialSource

HISTORY = 'assets/reference/character-creation/trial-ui-source-manifest.json'
LAYOUT = 'unity/Assets/Official/CharacterCreation/TrialUI/current-layout-source-manifest.json'
SPRITES = 'unity/Assets/Official/CharacterCreation/TrialUI/native-sprites-source-manifest.json'
UI = 'unity/Assets/Official/CharacterCreation/TrialUI/trial-ui.json'
OLD_BUNDLE = '.tools/source-packages/cloud/runtime/202610291150884/DefaultPackage/bfd713c764b26e98f41207e65a768801.bundle'
RECEIPT = 'assets/reference/character-creation/current-trial-prefab-bindings-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def matches(raw, digest):
    return digest in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))


def main():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent change', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history, layout, sprites = (json.loads(read(p)) for p in (HISTORY, LAYOUT, SPRITES))
    assert history['manifest'] == '884_156692'
    source = OfficialSource()
    assert all(r['manifest'] == source.version and r['apk_sha256'] == source.apk_sha256 for r in (layout, sprites))
    ui_raw = read(UI)
    ui = json.loads(ui_raw)
    assert ui['manifest'] == source.version
    for record in (layout, sprites):
        entry, = [r for r in record['outputs'] if r['path'] == UI]
        assert matches(ui_raw, entry['sha256'])
    data_path = (source.prepared_path / 'official-data/tables.json').relative_to(ROOT).as_posix()
    data_raw = read(data_path)
    assert sha(data_raw) == sprites['item_table_sha256']
    rows = {r['ClassId']: r for r in json.loads(data_raw)['item']}
    items = {r['id']: r['quality'] for r in ui['trial_items']}
    assert len(items) == len(ui['trial_items']) == 12
    assert all(rows[k]['Quality'] == v for k, v in items.items())
    historical_outputs = {r['path']: r for r in history['unity_outputs']}
    bound_layout = {r['path']: r['sha256'] for r in layout['binding_outputs']}
    bound_sprites = {r['path']: r['sha256'] for r in sprites['binding_outputs']}
    outputs = []
    for identity in sorted(items):
        path = f'unity/Assets/Game/Resources/CharacterCreation/Trial/Item{identity}.prefab'
        assert path in historical_outputs and path + '.meta' in historical_outputs
        assert bound_layout[path] == bound_sprites[path]
        assert bound_layout[path + '.meta'] == bound_sprites[path + '.meta']
        payload, meta = read(path), read(path + '.meta')
        assert matches(payload, bound_layout[path]) and matches(meta, bound_layout[path + '.meta'])
        outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), item_id=identity,
            quality=items[identity], current_layout_sha256=bound_layout[path],
            historical_sha256=historical_outputs[path]['sha256']))
    old_raw = read(OLD_BUNDLE)
    assert sha(old_raw) == history['source']['raw_sha256']
    old_env = UnityPy.load(old_raw)
    old_root, = [o for o in old_env.objects if str(o.path_id) == history['source']['path_id']]
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        current, = [o for o in apk.objects(history['source']['bundle']) if str(o.path_id) == history['source']['path_id']]
        before, after = graph(old_root), graph(current)
        assert before == after and old_root.assets_file.name.lower() == current.assets_file.name.lower()
        old_external = [e.path for e in old_root.assets_file.externals]
        new_external = [e.path for e in current.assets_file.externals]
        assert len(old_external) == len(new_external)
        changed = [i + 1 for i, (a, b) in enumerate(zip(old_external, new_external)) if a != b]
        candidates = [pid for pid in after if any(struct.pack('<i', i) in current.assets_file.objects[int(pid)].get_raw_data() for i in changed)]
        code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
        code = json.loads(read(code_path))
        assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
        managed = source.prepared_path / 'native-conversion/inputs/Managed'
        for name, record in code['assemblies'].items():
            path = (managed / name).relative_to(ROOT).as_posix()
            assert sha(read(path)) == record['decoded_sha256']
        metadata_path = (source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
        assert sha(read(metadata_path)) == code['metadata_sha256']
        schemas = CurrentSchemas(managed)
        decoded = []
        for pid in candidates:
            obj = current.assets_file.objects[int(pid)]
            fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
            used = [p for p in pointers(fields) if p['m_PathID'] and p['m_FileID'] in changed]
            assert not used, ('Changed native external reference is used', pid, used)
            decoded.append(dict(path_id=pid, type=obj.type.name))
        config = apk.asset(history['config_source']['bundle'], '/ItemIconConfig.asset')
        config_proof = apk.provenance(config)
        assert config_proof['raw_sha256'] == history['config_source']['raw_sha256']
        root_proof = apk.provenance(current)
        assert root_proof['bundle_hash'] == layout['roots'][0]['bundle_hash']
    for path in ('scripts/bind_current_884_creation_trial_prefabs.py', 'scripts/bind_current_region_label_graphs.py',
            'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/current_component_schemas.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        native=dict(source=root_proof, config=config_proof, objects=after, previous_external=old_external,
            current_external=new_external, changed_external_indices=changed, fully_decoded_candidates=decoded),
        operation='Bind the twelve already installed trial item prefabs to their authenticated current layout and image bindings. The complete historical and current native hierarchy objects match; typed pointer inspection excludes use of changed external table entries. Current selected item qualities match the existing projection. Preserve existing prefab bytes, local IDs and GUIDs; animation, audio and external image payloads retain separate provenance.')
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound existing 884 trial prefabs:', len(outputs), 'native hierarchy objects:', len(after), flush=True)


if __name__ == '__main__':
    main()
