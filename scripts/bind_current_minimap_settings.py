"""Bind existing minimap settings selectors and their installed dashed-line prefab."""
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
from bind_current_map14_environment_prefabs import hierarchy, pointers
from bind_current_minimap_prefab_graphs import sha
from bind_current_minimap_roots import root_layout
from refresh_current_weapon_meshes import documents, guid, same_native_fields


HISTORY = 'assets/reference/official-map/map13-native-minimap-settings-source-manifest.json'
TILES = 'assets/reference/official-map/current-minimap-tiles-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-minimap-settings-source-manifest.json'


def map_ids(row):
    raw = bytes.fromhex(row['MapClassIds'])
    assert len(raw) % 4 == 0
    return list(struct.unpack('<' + 'i' * (len(raw) // 4), raw))


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs = {}, []

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def output(path, history):
        row, = [r for r in history['outputs'] if r['path'] == path]
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == row['sha256'] and sha(meta) == row['meta_sha256']
        record = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), historical=dict(receipt=HISTORY, output=row))
        outputs.append(record)
        inputs.pop(path)
        return raw, record

    assert json.loads(read('official-source.json'))['active'] == source.version
    history = json.loads(read(HISTORY))
    tiles = json.loads(read(TILES))
    assert tiles['manifest'] == source.version and tiles['apk_sha256'] == source.apk_sha256 and not tiles['pending']
    for path, digest in tiles['inputs'].items():
        if path.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    settings_raw, settings_record = output(history['root'], history)
    local = documents(settings_raw)[11400000]['MonoBehaviour']
    settings_ids = {int(r['MinimapConfigId']) for r in local['Settings']}
    assert len(settings_ids) == len(local['Settings'])
    used_maps = {i for row in local['TileSettings'] for i in map_ids(row)}
    assert len(used_maps) == sum(len(map_ids(row)) for row in local['TileSettings'])
    script, = [r for r in history['script_bindings'] if r['original'].endswith('/MiniMapSettings.cs')]
    assert local['m_Script'] == dict(fileID=11500000, guid=script['guid'], type='3')
    assert guid(read(script['path'] + '.meta')) == script['guid']
    read(script['path'])
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        obj = apk.asset('scriptableconfig_modules_mapcommon', '/MiniMapSettings.asset')
        fields = schemas.read(obj)
        projected = deepcopy(fields)
        selected_settings = [i for i, r in enumerate(fields['Settings']) if r['MinimapConfigId'] in settings_ids]
        assert {fields['Settings'][i]['MinimapConfigId'] for i in selected_settings} == settings_ids
        selected_tiles = [i for i, r in enumerate(fields['TileSettings']) if used_maps.intersection(r['MapClassIds'])]
        projected['Settings'] = [projected['Settings'][i] for i in selected_settings]
        projected['TileSettings'] = [projected['TileSettings'][i] for i in selected_tiles]
        selected_maps = []
        for row in projected['TileSettings']:
            selected = [i for i in row['MapClassIds'] if i in used_maps]
            selected_maps.extend(selected)
            row['MapClassIds'] = b''.join(struct.pack('<i', i) for i in selected).hex()
        assert set(selected_maps) == used_maps and len(selected_maps) == len(used_maps)
        assert fields['m_GameObject']['m_PathID'] == 0
        projected['m_GameObject'], projected['m_Script'] = local['m_GameObject'], local['m_Script']
        tile_bindings = []
        for field, pointer in pointers(projected['TileSettings']):
            native = PPtr(**pointer, assetsfile=obj.assets_file).deref()
            native_source = apk.provenance(native)
            tile, = [r for r in tiles['outputs'] if '/NativeMiniMapSettings/' in r['path']
                and r['source']['bundle'] == native_source['bundle'] and r['source']['path_id'] == native_source['path_id']]
            assert tile['source'] == native_source and tile['object_sha256'] == sha(native.get_raw_data())
            assert sha(read(tile['path'])) == tile['sha256']
            meta = read(tile['path'] + '.meta')
            assert sha(meta) == tile['meta_sha256']
            target = dict(fileID=11400000, guid=guid(meta), type='2')
            tile_bindings.append(dict(field='/TileSettings' + field, path=tile['path'], source=native_source,
                object_sha256=tile['object_sha256'], pointer=target))
            pointer.clear()
            pointer.update(target)
        dashed_path, = [r['path'] for r in history['outputs'] if r['path'].endswith('/MinimapDashedLine.prefab')]
        dashed_raw, dashed_record = output(dashed_path, history)
        native_lines = {}
        for row in projected['Settings']:
            line = PPtr(**row['DescSetting']['DashedLinePrefab'], assetsfile=obj.assets_file).deref()
            key = line.assets_file.name.lower() + ':' + str(line.path_id)
            native_lines[key] = line
            assert line.type.name == 'GameObject' and line.peek_name() == 'MinimapDashedLine'
        assert len(native_lines) == 1
        line = next(iter(native_lines.values()))
        line_source = apk.provenance(line)
        previous, = [r for r in history['inputs'] if r.get('name') == line_source['bundle']]
        assert previous['raw_md5'] == line_source['bundle_hash']
        assert previous['raw_sha256'] == line_source.get('raw_sha256', line_source.get('bundle_sha256'))
        assert previous['raw_size'] == line_source.get('raw_size', line_source.get('bundle_size'))
        line_fields, line_objects = {}, {}
        for pid, component in hierarchy(line).items():
            value = schemas.read(component) if component.type.name == 'MonoBehaviour' else component.read_typetree(check_read=True)
            line_fields[pid] = value
            line_objects[pid] = dict(type=component.type.name, sha256=sha(component.get_raw_data()))
        count, projections = root_layout(line, line_fields, dashed_raw, {}, read)
        assert not projections
        dashed_docs = documents(dashed_raw)
        root_id, = [i for i, d in dashed_docs.items() if d['__class__'] == 1 and d['GameObject']['m_Name'] == line.peek_name()]
        dashed_pointer = dict(fileID=root_id, guid=guid(read(dashed_path + '.meta')), type='2')
        for row in projected['Settings']:
            row['DescSetting']['DashedLinePrefab'] = dashed_pointer
        same_native_fields(projected, local)
        # The projection covers every pre-existing selector and every field in
        # those rows. New map selectors would require currently unused Tiles,
        # and are deliberately left outside this installed resource scope.
        settings_record.update(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
            settings_ids=sorted(settings_ids), map_class_ids=sorted(used_maps),
            native_settings_indices=selected_settings, native_tile_settings_indices=selected_tiles,
            excluded_new_map_class_ids=sorted({i for r in fields['TileSettings'] for i in r['MapClassIds']} - used_maps),
            current_tile_bindings=tile_bindings, dashed_line_pointer=dashed_pointer,
            format='All native fields of existing settings/map selectors equal the installed projection; original hex int32 lists, PPtrs, script, metadata and bytes retained')
        dashed_record.update(source=line_source, object_sha256=sha(line.get_raw_data()), objects=line_objects,
            historical_bundle=previous, installed_managed_field_layouts_checked=count,
            format='Complete latest-APK bundle equals original MD5, SHA256 and size; current hierarchy and managed layouts parsed; original prefab and metadata retained')
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('bind_current_minimap_settings.py', 'refresh_current_weapon_meshes.py', 'bind_current_minimap_roots.py',
                 'current_component_schemas.py', 'official_unity_schema.py', 'current_native_apk.py', 'official_apk.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        schemas=schemas.records, operation='Bind only the existing settings/map selectors and installed dashed-line prefab. Compare every current projected field and actual Tile/script/prefab identity, keeping native loading identities and existing serialization. New map selectors and their unused Tiles are not converted. Same format/content requires no runtime validation.')
    work.mkdir(parents=True, exist_ok=True)
    (work / 'settings-binding.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Bound existing current minimap settings and dashed-line prefab:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work.resolve())
