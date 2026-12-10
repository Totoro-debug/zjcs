"""Bind existing roadblock hierarchy projections to equal current native fields."""
import argparse
import hashlib
import json
from pathlib import Path

import UnityPy

from bind_current_884_shifted_ui_prefabs import canonical
from bind_current_map_radar_prefabs import references
from bind_current_reindexed_control_subtrees import exact_numbers
from bind_current_unchanged_map14_prefab_graphs import graph
from current_component_schemas import CurrentSchemas
from current_installed_output_proofs import InstalledOutputs
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import sha
from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents


HISTORY = 'assets/reference/npc-assistance/roadblock-native-source-manifest.json'
INPUTS = 'assets/reference/npc-assistance/roadblock-native-input-source-manifest.json'
RECEIPT = 'assets/reference/npc-assistance/current-roadblock-native-prefabs-source-manifest.json'


def bind(work, selection_work):
    assert work.parent == selection_work.parent == ROOT / 'output/validation'
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(selection_work, source)
    history, _ = installed.owner(HISTORY)
    prior_inputs, _ = installed.owner(INPUTS)
    graph_raw = installed.read(history['source_graph']['path'])
    assert history['source_graph']['sha256'] in {sha(graph_raw), sha(graph_raw.replace(b'\r\n', b'\n'))}
    historical = {(r['cab'].lower(), str(r['path_id'])): r for r in json.loads(graph_raw)['objects']}
    targets = {r['output']: r for r in history['assets'] if r.get('original_root')}
    assert len(targets) == 8
    outputs = []
    code_name = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(installed.read(code_name))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(installed.read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(installed.read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    old_loaded, old_proofs, adapters = {}, {}, {}
    resolver = work / 'roadblock-raw-only'
    resolver.mkdir(exist_ok=True)

    def old_object(name, pid):
        if name not in old_loaded:
            row, = [r for r in prior_inputs['inputs'] if r['name'] == name]
            path = '.tools/source-packages/cloud/DefaultPackage/' + row['raw_md5'] + '.bundle'
            raw = installed.read(path)
            assert sha(raw) == row['raw_sha256'] and len(raw) == row['raw_size']
            assert hashlib.md5(raw).hexdigest() == row['raw_md5']
            env = UnityPy.load(Apk.decode(raw))
            env.path = str(resolver)
            old_loaded[name] = env
            old_proofs[name] = dict(path=path, sha256=sha(raw), historical_input=row)
        return next(o for o in old_loaded[name].objects if str(o.path_id) == pid)

    def local_refs(value):
        if isinstance(value, dict):
            if set(value) == {'fileID', 'guid', 'type'}:
                if value['guid'].startswith('00000000'):
                    return
                path = installed.path(value)
                if path in targets:
                    raw = installed.read(path)
                    assert value == installed.reference(path, value['fileID'], value['type'])
                    assert value['fileID'] in documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
                elif path.endswith('.cs'):
                    assert value['fileID'] == 11500000
                    adapters[path] = dict(path=path, sha256=sha(installed.read(path)),
                        meta_sha256=sha(installed.read(path + '.meta')),
                        role='Existing runtime or sprite projection adapter; code migration is independent of native prefab fields.')
                else:
                    installed.dependency(value)
            else:
                for item in value.values():
                    local_refs(item)
        elif isinstance(value, list):
            for item in value:
                local_refs(item)

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(installed.read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        for path, row in targets.items():
            cab, root_pid = row['original_root']
            saved_root = historical[(cab.lower(), root_pid)]
            name = saved_root['input']
            objects = {str(o.path_id): o for o in apk.objects(name)}
            root = objects[root_pid]
            assert root.assets_file.name.lower() == cab.lower()
            current_graph = graph(root)
            typed = []
            for pid in current_graph:
                obj = objects[pid]
                saved = historical[(cab.lower(), pid)]
                assert obj.type.name == saved['type']
                fields = schemas.read(obj) if obj.type.name == 'MonoBehaviour' else obj.read_typetree(check_read=True)
                actual_refs = sorted(references(fields, obj))
                saved_refs = sorted((r['field'], r['cab'].lower(), str(r['path_id'])) for r in saved['references'])
                assert actual_refs == saved_refs, (path, pid, 'Actual reference target changed')
                digest = sha(obj.get_raw_data())
                reindexed = digest != saved['payload_sha256']
                if reindexed:
                    before = old_object(name, pid)
                    assert sha(before.get_raw_data()) == saved['payload_sha256']
                    old_fields = schemas.read(before) if before.type.name == 'MonoBehaviour' else before.read_typetree(check_read=True)
                    left = exact_numbers(canonical(old_fields, [r.path for r in before.assets_file.externals]))
                    right = exact_numbers(canonical(fields, [r.path for r in obj.assets_file.externals]))
                    assert left == right, (path, pid, 'Native content changed')
                typed.append(dict(path_id=pid, type=obj.type.name, sha256=digest,
                    previous_sha256=saved['payload_sha256'], reference_table_reindexed=reindexed,
                    references=actual_refs))
            installed_row = installed.historical(path, HISTORY)
            assert row['output_sha256'] in {installed_row['sha256'], sha(installed.read(path).replace(b'\r\n', b'\n'))}
            parsed = documents(installed.read(path).decode('utf-8-sig').replace('\r\n', '\n'))
            # The existing projection has one sprite-loading adapter where required.
            assert len(parsed) in {len(current_graph), len(current_graph) + 1}, path
            local_refs(parsed)
            outputs.append(dict(**installed_row, source=apk.provenance(root),
                object_sha256=sha(root.get_raw_data()), native_objects=typed,
                historical_projection=row))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_installed_output_proofs.py', 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_unity_schema.py',
                 'scripts/bind_current_map_radar_prefabs.py', 'scripts/bind_current_884_shifted_ui_prefabs.py',
                 'scripts/bind_current_reindexed_control_subtrees.py',
                 'scripts/bind_current_unchanged_map14_prefab_graphs.py', 'scripts/prepare_current_partner_native.py'):
        installed.read(name)
    installed.verify()
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs,
        outputs=outputs, dependencies=list(installed.dependencies.values()),
        historical_raw_inputs=old_proofs, runtime_adapters=list(adapters.values()),
        format_changed=False,
        operation='Bind only eight existing roadblock prefab hierarchy projections. Every GameObject/component/descendant has the same complete native payload, or complete strict fields after resolving external-table indices; actual used CAB/PID references are identical. Authenticate installed projection bytes against the historical generator and every external resource against complete current output receipts. Preserve runtime/sprite adapters as a separate code scope. Keep prefab bytes, local IDs, GUIDs and format; no unused conversion or same-format runtime validation. Native external object contents are covered by their separate current output receipts, not inferred from hierarchy equality.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound eight existing roadblock prefabs; current dependencies:', len(installed.dependencies), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection-work', type=Path, required=True)
    args = parser.parse_args()
    bind(args.work.resolve(), args.selection_work.resolve())
