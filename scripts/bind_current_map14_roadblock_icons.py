"""Bind the five already installed roadblock dialog icon prefab projections."""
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

HISTORY = 'assets/reference/npc-assistance/roadblock-source-manifest.json'
UI = 'unity/Assets/Official/World/Map/14/UI/Roadblock/roadblock-ui.json'
RECEIPT = 'assets/reference/npc-assistance/current-roadblock-dialog-icons-source-manifest.json'


def bind(work, selection_work):
    assert work.parent == selection_work.parent == ROOT / 'output/validation'
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    installed = InstalledOutputs(selection_work, source)
    history, _ = installed.owner(HISTORY)
    ui = json.loads(installed.read(UI))
    keys = [str(i) + '_14_DialogIcon' for i in (8625, 8626, 8634, 8637, 8633)]
    previous = ui['source']['prefabs'][keys[0]]
    original = '.tools/source-packages/cloud/DefaultPackage/' + previous['bundle_hash'] + '.bundle'
    raw = installed.read(original)
    assert sha(raw) == previous['bundle_sha256'] and len(raw) == previous['bundle_size']
    assert hashlib.md5(raw).hexdigest() == previous['bundle_hash']
    old = UnityPy.load(Apk.decode(raw))
    resolver = work / 'roadblock-raw-only'
    resolver.mkdir(exist_ok=True)
    old.path = str(resolver)
    old_objects = {str(o.path_id): o for o in old.objects}
    code = json.loads(installed.read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    managed = source.prepared_path / 'native-conversion/inputs/Managed'
    for name, row in code['assemblies'].items():
        assert sha(installed.read((managed / name).relative_to(ROOT).as_posix())) == row['decoded_sha256']
    assert sha(installed.read((source.prepared_path / 'official-code/global-metadata.dat').relative_to(ROOT).as_posix())) == code['metadata_sha256']
    schemas = CurrentSchemas(managed)
    outputs, adapters = [], {}

    def local_refs(value):
        if isinstance(value, dict):
            if set(value) == {'fileID', 'guid', 'type'}:
                if value['guid'].startswith('00000000'):
                    return
                if value['fileID'] == 11500000:
                    paths = installed.lookup.get(value['guid'], [])
                    if not paths:
                        # The stock uGUI Image script is supplied by its package.
                        assert value['guid'] == 'fe87c0e1cc204ed48ad3b37840f39efc'
                        adapters[value['guid']] = dict(guid=value['guid'], role='Stock package-owned UnityEngine.UI.Image')
                    else:
                        path, = paths
                        assert path.endswith('.cs')
                        adapters[path] = dict(path=path, sha256=sha(installed.read(path)),
                            meta_sha256=sha(installed.read(path + '.meta')), role='Existing runtime adapter; code migration is independent.')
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
        current = {str(o.path_id): o for o in apk.objects(previous['bundle'])}
        for key in keys:
            saved = ui['source']['prefabs'][key]
            root = apk.asset(saved['bundle'], '/' + key + '.prefab')
            before_root = old_objects[saved['path_id']]
            assert str(root.path_id) == saved['path_id']
            before, after = graph(before_root), graph(root)
            assert before.keys() == after.keys()
            native = []
            for pid in after:
                a, b = old_objects[pid], current[pid]
                assert a.type.name == b.type.name
                left = schemas.read(a) if a.type.name == 'MonoBehaviour' else a.read_typetree(check_read=True)
                right = schemas.read(b) if b.type.name == 'MonoBehaviour' else b.read_typetree(check_read=True)
                assert exact_numbers(canonical(left, [r.path for r in a.assets_file.externals])) == exact_numbers(canonical(right, [r.path for r in b.assets_file.externals])), (key, pid)
                native.append(dict(path_id=pid, type=b.type.name, previous_sha256=sha(a.get_raw_data()),
                    sha256=sha(b.get_raw_data()), references=sorted(references(right, b))))
            path = 'unity/Assets/Game/Resources/Map14/UI/' + key + '.prefab'
            output = installed.historical(path, HISTORY)
            parsed = documents(installed.read(path).decode('utf-8-sig').replace('\r\n', '\n'))
            assert len(parsed) == len(after), key
            local_refs(parsed)
            outputs.append(dict(**output, source=apk.provenance(root), object_sha256=sha(root.get_raw_data()),
                previous_source=saved, native_objects=native))
    # This producer adds the helper's single-sprite PNG binding support in the
    # same change. Pin its actual source bytes, including during that first run.
    proof_tool = 'scripts/current_installed_output_proofs.py'
    installed.inputs[proof_tool] = sha((ROOT / proof_tool).read_bytes())
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/current_component_schemas.py',
                 'scripts/current_native_apk.py', 'scripts/official_unity_schema.py',
                 'scripts/bind_current_884_shifted_ui_prefabs.py', 'scripts/bind_current_reindexed_control_subtrees.py',
                 'scripts/bind_current_map_radar_prefabs.py', 'scripts/bind_current_unchanged_map14_prefab_graphs.py',
                 'scripts/prepare_current_partner_native.py'):
        installed.read(name)
    installed.verify()
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=installed.inputs, outputs=outputs,
        historical_bundle=dict(path=original, sha256=sha(raw)), dependencies=list(installed.dependencies.values()),
        runtime_adapters=list(adapters.values()), format_changed=False,
        operation='Bind only the five existing roadblock dialog icon prefabs. All hierarchy IDs/types and complete strict fields are equal after resolving external-table indices to actual references. Authenticate installed prefab bytes against the historical generator and external resources against complete current output receipts. Preserve package scripts and local runtime adapters as a separate code scope. No payload, GUID, local ID, importer format, unused conversion or same-format runtime validation changes.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Bound five roadblock dialog icon prefabs; current dependencies:', len(installed.dependencies), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection-work', type=Path, required=True)
    args = parser.parse_args()
    bind(args.work.resolve(), args.selection_work.resolve())
