"""Bind/refresh existing native minimap Tiles through current settings references."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import struct
import subprocess

from UnityPy.classes.PPtr import PPtr
from official_apk import ROOT
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_map14_environment_prefabs import pointers
from bind_current_minimap_prefab_graphs import sha
from refresh_current_weapon_meshes import documents, same_native_fields, same_format, guid
from refresh_current_map13_ui_particles import replace_scalar


RECEIPT = 'assets/reference/official-map/current-minimap-tiles-source-manifest.json'
HISTORIES = ('map13-native-minimap-settings-source-manifest.json', 'map13-native-minimap-regions-source-manifest.json')
SPRITES = 'assets/reference/current-existing-sprites-source-manifest.json'
EDITOR_FIELDS = {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance', 'm_PrefabAsset',
    'm_EditorHideFlags', 'm_EditorClassIdentifier'}


def update_scalars(text, current, installed, path=()):
    if isinstance(current, dict):
        for key, value in current.items():
            text = update_scalars(text, value, installed[key], path + (key,))
        return text
    if isinstance(current, float):
        equal = struct.pack('<f', current) == struct.pack('<f', float(installed))
    elif isinstance(current, (int, bool)):
        equal = int(current) == int(installed)
    else:
        assert current == installed, ('Non-numeric Tile field changed', path)
        return text
    return text if equal else replace_scalar(text, path, current)


def refresh(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, writes = {}, [], [], {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    assert json.loads(read('official-source.json'))['active'] == source.version
    histories = []
    for name in HISTORIES:
        path = 'assets/reference/official-map/' + name
        histories.append((path, json.loads(read(path))))
    sprite_receipt = json.loads(read(SPRITES))
    assert sprite_receipt['manifest'] == source.version and sprite_receipt['apk_sha256'] == source.apk_sha256
    sprite_proofs = {}
    for row in sprite_receipt['sprites']:
        sprite_proofs.setdefault(row['guid'], []).append(row)
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        settings = apk.asset('scriptableconfig_modules_mapcommon', '/MiniMapSettings.asset')
        settings_fields = schemas.read(settings)
        candidates, references = {}, {}
        for field, pointer in pointers(settings_fields['TileSettings']):
            obj = PPtr(**pointer, assetsfile=settings.assets_file).deref()
            assert obj.type.name == 'MonoBehaviour'
            script = obj.read(check_read=False).m_Script.read()
            assert (script.m_Namespace, script.m_ClassName) == ('UnityEngine.Tilemaps', 'Tile')
            key = obj.assets_file.name.lower() + ':' + str(obj.path_id)
            candidates.setdefault(obj.peek_name(), {})[key] = obj
            references.setdefault(key, []).append('/TileSettings' + field)
        for history_path, history in histories:
            for row in history['outputs']:
                path = row['path']
                if '/Image/MapWorld/MiniMapTile/' not in path or not path.endswith('.asset'):
                    continue
                try:
                    raw, meta = read(path), read(path + '.meta')
                    assert sha(raw) == row['sha256'] and sha(meta) == row['meta_sha256']
                    docs = documents(raw)
                    assert len(docs) == 1 and docs[11400000]['__class__'] == 114
                    local = docs[11400000]['MonoBehaviour']
                    assert local['m_Script'] == dict(fileID=13312, guid='0000000000000000e000000000000000', type='0')
                    selected = candidates[local['m_Name']]
                    assert len(selected) == 1, 'Current Tile name resolves to more than one real object'
                    key, obj = next(iter(selected.items()))
                    fields = schemas.read(obj)
                    assert fields['m_Name'] == Path(path).stem
                    assert not fields['m_GameObject']['m_PathID'] and not fields['m_InstancedGameObject']['m_PathID']
                    script_pointer = obj.read(check_read=False).m_Script
                    assert script_pointer.m_PathID == 13312
                    script_object = script_pointer.deref()
                    assert script_object.assets_file.name.lower() == 'unity default resources'
                    script_source = dict(source=apk.provenance(script_object), object_sha256=sha(script_object.get_raw_data()))
                    sprite = PPtr(**fields['m_Sprite'], assetsfile=obj.assets_file).deref()
                    assert sprite.type.name == 'Sprite'
                    sprite_pointer = local['m_Sprite']
                    assert sprite_pointer['fileID'] == 21300000 and sprite_pointer['type'] == '2'
                    matches = [p for p in sprite_proofs[sprite_pointer['guid']] if p['path'].startswith(path.split('/Image/')[0] + '/')]
                    sprite_proof, = matches
                    assert sha(read(sprite_proof['path'])) == sprite_proof['sha256']
                    sprite_meta = read(sprite_proof['path'] + '.meta')
                    assert sha(sprite_meta) == sprite_proof['meta_sha256'] and guid(sprite_meta) == sprite_pointer['guid']
                    assert sprite_proof['object_sha256'] == sha(sprite.get_raw_data())
                    assert sprite_proof['source'] == apk.provenance(sprite)
                    projected = deepcopy(fields)
                    projected['m_GameObject'] = dict(fileID=0)
                    projected['m_InstancedGameObject'] = dict(fileID=0)
                    projected['m_Script'] = local['m_Script']
                    projected['m_Sprite'] = sprite_pointer
                    projected['m_Transform'] = {'e' + k[1:]: v for k, v in fields['m_Transform'].items()}
                    assert local.keys() == projected.keys() | EDITOR_FIELDS, 'Tile serialized field schema changed'
                    # Null/PPtr fields and script/native Sprite identity are
                    # authenticated above; only numeric Tile fields can change.
                    text = raw.decode('utf8').replace('\r\n', '\n')
                    for field in ('m_Enabled', 'm_Color', 'm_Transform', 'm_Flags', 'm_ColliderType'):
                        text = update_scalars(text, projected[field], local[field], (field,))
                    converted = text.replace('\n', '\r\n' if b'\r\n' in raw else '\n').encode()
                    current = documents(converted)[11400000]['MonoBehaviour']
                    same_format(local, current)
                    same_native_fields(projected, current)
                    outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(converted), meta_sha256=sha(meta),
                        source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), fields=fields,
                        current_settings_reference_paths=references[key], builtin_script=script_source,
                        sprite=dict(receipt=SPRITES, path=sprite_proof['path'], sha256=sprite_proof['sha256'],
                            source=sprite_proof['source'], object_sha256=sprite_proof['object_sha256']),
                        historical=dict(receipt=history_path, output=row),
                        format='Existing native Tile class 114, builtin script 13312, complete fields, matrix layout, native Sprite binding, GUID and local ID retained; current numeric contents projected without new dependencies'))
                    if converted != raw:
                        writes[path] = converted
                    inputs.pop(path)
                except (AssertionError, KeyError, ValueError) as error:
                    pending.append(dict(path=path, reason=str(error)))
            print('Compared existing Tiles:', history_path, 'bound', len(outputs), 'pending', len(pending), flush=True)
        settings_proof = dict(source=apk.provenance(settings), object_sha256=sha(settings.get_raw_data()),
            scope='Current settings are used only to locate real referenced Tiles; settings/configuration payloads retain separate provenance')
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('refresh_current_minimap_tiles.py', 'current_component_schemas.py', 'official_unity_schema.py',
                 'current_native_apk.py', 'official_apk.py', 'refresh_current_weapon_meshes.py', 'refresh_current_map13_ui_particles.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        pending=pending, current_settings=settings_proof, schemas=schemas.records,
        operation='Project current native fields only into existing minimap Tile files. Resolve objects through actual current settings references and authenticate the builtin script and already-migrated Sprite by complete object hashes. Same serialization requires no runtime validation. No new Tile, Sprite or texture is converted.')
    work.mkdir(parents=True, exist_ok=True)
    (work / 'tile-replacement.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    for path, payload in writes.items():
        (ROOT / path).write_bytes(payload)
    if outputs:
        (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Tiles bound:', len(outputs), 'changed:', len(writes), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work.resolve())
