"""Bind the existing airborne playable to its identical current native graph."""
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from bind_current_region_label_graphs import pointers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource

HISTORY = 'assets/reference/battle-animation/air-combo-assets-source-manifest.json'
PREFAB = 'unity/Assets/Official/Combat/AirCombo/Resources/Combat/AirCombo/GameObject/playable_AirCombo.prefab'
CATALOG = 'unity/Assets/Game/Resources/Combat/air-combo.json'
RECEIPT = 'assets/reference/battle-animation/current-air-combo-playable-source-manifest.json'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}
    def read(path):
        assert path not in dirty, ('Concurrent edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw
    previous = json.loads(read(HISTORY))
    assert previous['manifest'] == '884_156692'
    original, = [row for row in previous['originals'] if row['id'] == -24269]
    source = original['source']
    old_path = '.tools/source-packages/cloud/DefaultPackage/' + source['bundle_hash'] + '.bundle'
    raw = read(old_path)
    assert sha(raw) == source['raw_sha256'] and len(raw) == source['raw_size']
    old_env = UnityPy.load(Apk.decode(raw))
    old, = [obj for obj in old_env.objects if str(obj.path_id) == source['path_id']]
    assert old.type.name == 'GameObject' and old.peek_name() == original['original_game_object_name']
    assert sha(old.get_raw_data()) == original['original_game_object_sha256']
    prefab, meta = read(PREFAB), read(PREFAB + '.meta')
    history_outputs = {row['path']: row['sha256'] for row in previous['outputs']}
    assert sha(prefab) == history_outputs[PREFAB] and sha(meta) == history_outputs[PREFAB + '.meta']
    guid, = re.findall(rb'^guid: ([0-9a-f]{32})\r?$', meta, re.M)
    catalog = json.loads(read(CATALOG))
    assert any(row['id'] == -24269 and row['resource'] == 'Combat/AirCombo/GameObject/playable_AirCombo'
               for row in catalog['graphs'])
    selected = OfficialSource()
    assert selected.version == '911_156995'
    code_path = (selected.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == selected.version and code['apk_sha256'] == selected.apk_sha256
    managed = selected.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    metadata = (selected.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata)) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    with CurrentNativeApk(selected.prepared_path / 'native-conversion', selected.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        current, = [obj for obj in apk.objects(source['bundle']) if str(obj.path_id) == source['path_id']]
        assert current.assets_file.name.lower() == old.assets_file.name.lower()
        previous_graph, current_graph = graph(old), graph(current)
        assert previous_graph == current_graph
        old_external = [entry.path for entry in old.assets_file.externals]
        new_external = [entry.path for entry in current.assets_file.externals]
        changed = [i + 1 for i in range(max(len(old_external), len(new_external)))
                   if (old_external[i] if i < len(old_external) else None) != (new_external[i] if i < len(new_external) else None)]
        decoded = []
        for identity in current_graph:
            obj = current.assets_file.objects[int(identity)]
            if not any(struct.pack('<i', index) in obj.get_raw_data() for index in changed):
                continue
            fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
            assert not [pointer for pointer in pointers(fields) if pointer['m_PathID'] and pointer['m_FileID'] in changed]
            decoded.append(dict(path_id=identity, type=obj.type.name))
        current_source = apk.provenance(current)
    for path in ('official-source.json', 'scripts/bind_current_air_combo_playable.py', 'scripts/bind_current_region_label_graphs.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(path)
    assert all(sha((ROOT / path).read_bytes()) == digest for path, digest in inputs.items())
    proof = dict(format=1, manifest=selected.version, apk_sha256=selected.apk_sha256, inputs=inputs,
        output=dict(path=PREFAB, sha256=sha(prefab), meta_sha256=sha(meta), guid=guid.decode()),
        previous_source=source, current_source=current_source, native_objects=current_graph,
        previous_external=old_external, current_external=new_external, changed_external_indices=changed,
        decoded_changed_reference_candidates=decoded, format_changed=False,
        operation='Bind the existing airborne playable to the identical current native object graph; retain its installed prefab, local identity and metadata. Other airborne status prefabs retain their own source and validation requirements.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode())
    print('Bound the existing airborne playable to its identical current native graph')


if __name__ == '__main__':
    main()
