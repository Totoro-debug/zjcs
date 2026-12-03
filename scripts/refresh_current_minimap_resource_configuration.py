"""Refresh only installed minimap resource JSONs and their existing catalogs."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess

from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_minimap_prefab_graphs import sha
from bind_current_map14_environment_prefabs import hierarchy
from refresh_current_weapon_meshes import documents


RECEIPT = 'assets/reference/official-map/current-minimap-resource-configuration-source-manifest.json'
ROOTS = 'assets/reference/official-map/current-minimap-root-manager-graphs-source-manifest.json'
MAPS = (10, 11, 12, 13, 14, 16)
TABLES = dict(map_entity_group='TbMapEntityGroupInfo', item_map_location='TbItemMapLocationInfo',
    map_world_refresh_group_location='TbMapWorldRefreshGroupLocationInfo', map_region='TbMapRegionInfo')


def layout(value, result, path=()):
    """Array cardinalities and numeric dictionary keys are data, not field layout."""
    if value is None:
        return
    kind = 'dict' if isinstance(value, dict) else 'number' if isinstance(value, (int, float)) and not isinstance(value, bool) else type(value).__name__
    result[path].add(kind)
    if isinstance(value, dict):
        for key, child in value.items():
            layout(child, result, path + ('#' if re.fullmatch(r'-?\d+', str(key)) else key,))
    elif isinstance(value, list):
        for child in value:
            layout(child, result, path + ('[]',))


def refresh(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, writes, table_inputs = {}, [], {}, []
    old_layout, new_layout = defaultdict(set), defaultdict(set)

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def output(path, value, historical):
        raw = read(path)
        assert sha(raw) == historical['outputs'][path]
        meta = read(path + '.meta')
        assert sha(meta) == historical['outputs'][path + '.meta']
        payload = raw if value is None or json.loads(raw) == value else (json.dumps(value, ensure_ascii=False, indent=2) + '\n').replace('\n', '\r\n' if b'\r\n' in raw else '\n').encode()
        row = dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta))
        outputs.append(row)
        if payload != raw:
            writes[path] = payload
        inputs.pop(path)
        return row

    config = json.loads(read('official-source.json'))
    assert config['active'] == source.version
    roots = json.loads(read(ROOTS))
    assert roots['manifest'] == source.version and roots['apk_sha256'] == source.apk_sha256
    for name, digest in roots['inputs'].items():
        if name.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(name)) == digest
    code = source.prepared_path / 'official-code'
    code_manifest = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code_manifest['manifest'] == source.version and code_manifest['apk_sha256'] == source.apk_sha256
    metadata_path = (code / 'global-metadata.dat').relative_to(ROOT).as_posix()
    assert sha(read(metadata_path)) == code_manifest['metadata_sha256']
    constructors = Constructors(code)
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        tables = {}
        for name, typ in TABLES.items():
            obj = apk.asset('config_luban_map', '/' + name + '.g.bytes')
            raw = obj.read().m_Script
            if not isinstance(raw, bytes):
                raw = raw.encode('utf8', 'surrogateescape')
            tables[name] = constructors.table(raw, typ)
            table_inputs.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw), constructor=typ))
        for map_id in MAPS:
            receipt = f'assets/reference/official-map/map{map_id}-current-minimap-resources-source-manifest.json'
            historical = json.loads(read(receipt))
            data_path, = [p for p in historical['outputs'] if p.endswith('/resource-point-data.json')]
            fields_path, = [p for p in historical['outputs'] if p.endswith('/resource-point-manager-fields.json')]
            manager_path, = [p for p in historical['outputs'] if p.endswith('/resource-point-manager.prefab')]
            root_proof, = [r for r in roots['outputs'] if r['path'] == manager_path]
            assert sha(read(manager_path)) == root_proof['sha256']
            assert sha(read(manager_path + '.meta')) == root_proof['meta_sha256']
            original = historical['root_source']['originalSource']
            current = {str(o.path_id): o for o in apk.objects(original['bundle'])}
            root = current[original['path_id']]
            managers = []
            for pid, obj in hierarchy(root).items():
                if obj.type.name != 'MonoBehaviour':
                    continue
                script = obj.read(check_read=False).m_Script.read()
                if script.m_ClassName == 'MiniMapResourcePointManager':
                    managers.append((pid, obj, schemas.read(obj)))
            pid, manager, fields = managers[0]
            assert len(managers) == 1 and sha(manager.get_raw_data()) == root_proof['objects'][pid]['sha256']
            old_fields = json.loads(read(fields_path))
            assert old_fields == historical['manager_fields']
            assert old_fields == fields, 'Manager field values changed; migrate the existing projection explicitly'
            layer = fields['mResourceLayerPrefabGuidDict']['mSerializeBuffer']
            wanted = {r['Key'] for r in layer}
            assert len(wanted) == len(layer)
            groups = [dict(Id=r['Id'], Icon=r['Icon']) for r in tables['map_entity_group'] if r['Id'] in wanted]
            assert {r['Id'] for r in groups} == wanted
            previous = json.loads(read(data_path))
            assert groups == previous['Groups'], 'Existing icon bindings changed; migrate only required dependencies first'
            value = dict(Groups=groups, ItemLocations=tables['item_map_location'],
                WorldLocations=tables['map_world_refresh_group_location'],
                Regions=[r for r in tables['map_region'] if r['ClassId'] == map_id])
            assert value['Regions']
            layout(previous, old_layout)
            layout(value, new_layout)
            row = output(data_path, value, historical)
            row.update(map=map_id, historical_receipt=receipt,
                selection='Existing manager group IDs and map regions; complete already-installed location table projections',
                source_counts={k: len(v) for k, v in value.items()}, previous_counts={k: len(v) for k, v in previous.items()})
            row = output(fields_path, fields, historical)
            row.update(map=map_id, source=apk.provenance(manager), object_sha256=sha(manager.get_raw_data()))
            catalog_path, = [p for p in historical['outputs'] if p.endswith('/current-resource-point-assets.asset')]
            raw_catalog = read(catalog_path)
            catalog = documents(raw_catalog)[11400000]['MonoBehaviour']
            assert {int(r['RefreshGroup']) for r in catalog['Boards']} == wanted
            assert {r['Path'] for r in catalog['Icons']} == {r['Icon'] for r in groups}
            for field, path in (('ManagerPrefab', manager_path), ('SourceData', data_path), ('ManagerFields', fields_path)):
                guid, = re.findall(rb'(?m)^guid: ([0-9a-f]{32})\r?$', read(path + '.meta'))
                assert catalog[field]['guid'] == guid.decode()
            row = output(catalog_path, None, historical)
            row.update(map=map_id, source_manager=root_proof['source'],
                format='Existing catalog fields, group/icon selection and loading GUIDs retained')
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    assert old_layout == new_layout, ('JSON field layout changed', sorted(new_layout.keys() - old_layout.keys()), sorted(old_layout.keys() - new_layout.keys()), [(p, old_layout[p], new_layout[p]) for p in old_layout.keys() & new_layout.keys() if old_layout[p] != new_layout[p]])
    code_paths = []
    for name, text in constructors.sources.items():
        if not text:
            continue
        path = constructors.source_root / (name + '.cs')
        if not path.exists() or name in ('Pos2d', 'Vector2', 'Vector3'):
            path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        assert path.read_text(encoding='utf-8-sig') == text
        code_paths.append(path)
    for path, digest in source.verify_code_files(code_paths).items():
        assert sha(read(path)) == digest
    for name in ('refresh_current_minimap_resource_configuration.py', 'official_tables.py', 'current_native_apk.py',
                 'official_source.py', 'official_unity_schema.py', 'current_component_schemas.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, table_inputs=table_inputs, schemas=schemas.records,
        installed_json_layout={'/'.join(p): sorted(v) for p, v in sorted(new_layout.items())},
        operation='Replace existing resource-point JSON projections from current official tables, retaining their exact JSON field/type layout, metadata, manager selection and existing icon/catalog bindings. Same format requires no runtime validation. No unused prefab, icon or configuration asset is converted.')
    work.mkdir(parents=True, exist_ok=True)
    (work / 'resource-configuration-replacement.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    for path, payload in writes.items():
        (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Refreshed resource configuration:', len(writes), 'changed;', len(outputs), 'bound existing outputs', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    refresh(parser.parse_args().work.resolve())
