"""Bind installed minimap region/dependency prefabs whose native graphs are unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request

from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from bind_current_map14_environment_prefabs import hierarchy, pointers
from bind_current_minimap_prefab_graphs import managed_indices, sha
from bind_current_minimap_roots import root_layout
from compare_native_pointer_indices import compare


RECEIPT = 'assets/reference/official-map/current-minimap-region-dependency-graphs-source-manifest.json'


def bind(work, selection):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    snapshot = json.loads(selection.read_bytes())
    assert snapshot['manifest'] == source.version
    wanted = {r['path']: r['sha256'] for r in snapshot['remaining']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, bundles = {}, [], [], {}

    def read(path):
        assert path not in dirty, ('Concurrent input edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    config = json.loads(read('official-source.json'))
    assert config['active'] == source.version
    roots = []
    for map_id in (10, 11, 12, 13, 14, 16):
        for kind, key in (('root', 'dependency_prefabs'), ('regions', 'original_region_sources')):
            receipt = f'assets/reference/official-map/map{map_id}-current-minimap-{kind}-source-manifest.json'
            document = json.loads(read(receipt))
            for record in document[key]:
                paths = [p for p in document['outputs'] if p.endswith('/' + record['name'] + '.prefab') and p in wanted]
                if not paths:
                    continue
                assert len(paths) == 1
                roots.append((receipt, document, record, paths[0]))
    basis = json.loads(read('assets/reference/official-map/current-region-label-native-graphs-source-manifest.json'))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    for path, digest in basis['inputs'].items():
        if path.endswith(('.dll', '/code-manifest.json', '/global-metadata.dat')):
            assert sha(read(path)) == digest
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    old_objects, current_objects = {}, {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def historical(record):
            original = record['originalSource']
            digest = original['bundle_hash']
            if digest not in old_objects:
                profile = config['profiles'][original['manifest']]
                target = ROOT / profile['cloud_cache'] / 'DefaultPackage' / (digest + '.bundle')
                assert target.resolve().is_relative_to((ROOT / '.tools/source-packages').resolve())
                paths = (target, ROOT / '.tools/source-packages/cloud/DefaultPackage' / (digest + '.bundle'))
                path = next((p for p in paths if p.exists()), target)
                if path.exists():
                    raw = read(path.relative_to(ROOT).as_posix())
                else:
                    with urllib.request.urlopen(original['url'], timeout=30) as response:
                        raw = response.read()
                    assert hashlib.md5(raw).hexdigest() == digest and sha(raw) == original['bundle_sha256']
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(raw)
                    read(target.relative_to(ROOT).as_posix())
                assert hashlib.md5(raw).hexdigest() == digest and sha(raw) == original['bundle_sha256']
                env = UnityPy.load(Apk.decode(raw))
                old_objects[digest] = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects}
                bundles[digest] = dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(raw), source=original)
            return old_objects[digest][tuple(record['originalRoot'].split(':'))]

        for receipt, document, record, path in roots:
            context = None
            try:
                raw, meta = read(path), read(path + '.meta')
                assert sha(raw) == wanted[path] == document['outputs'][path]
                assert sha(meta) == document['outputs'][path + '.meta']
                before = historical(record)
                original = record['originalSource']
                name = original['bundle']
                if name not in current_objects:
                    current_objects[name] = {str(o.path_id): o for o in apk.objects(name)}
                after = current_objects[name][original['path_id']]
                assert before.type.name == after.type.name == 'GameObject'
                assert before.peek_name() == after.peek_name() == record['name']
                assert before.assets_file.name.lower() == after.assets_file.name.lower()
                a, b = hierarchy(before), hierarchy(after)
                assert a.keys() == b.keys(), 'Native hierarchy selection changed'
                objects, fields, indices = {}, {}, {}
                for pid, obj in b.items():
                    context = dict(path_id=pid, type=obj.type.name)
                    previous = a[pid]
                    assert previous.type == obj.type and previous.assets_file.unity_version == obj.assets_file.unity_version
                    if obj.type.name == 'MonoBehaviour':
                        value = schemas.read(obj)
                        script = obj.read(check_read=False).m_Script.read()
                        full = '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                        tree = schemas.tree(script.m_AssemblyName, full)
                        has_registry = any(n['type'] == 'ReferencedObject' for n in schemas.records[script.m_AssemblyName + ':' + full])
                        proof = managed_indices(previous, obj, value, tree, schemas, has_registry)
                    else:
                        value = obj.read_typetree(check_read=True)
                        if previous.get_raw_data() == obj.get_raw_data():
                            for _, pointer in pointers(value):
                                if pointer['m_FileID']:
                                    i = pointer['m_FileID'] - 1
                                    assert previous.assets_file.externals[i].path == obj.assets_file.externals[i].path
                            proof = dict(changes=[], comparison='Complete native bytes and all used external entries identical')
                        else:
                            proof = compare(previous, obj)
                    fields[pid] = value
                    objects[pid] = dict(type=obj.type.name, historical_sha256=sha(previous.get_raw_data()), sha256=sha(obj.get_raw_data()))
                    if proof['changes']:
                        indices[pid] = proof
                    for _, pointer in pointers(value):
                        if not pointer['m_FileID'] and str(pointer['m_PathID']) not in b:
                            x, y = previous.assets_file.objects[pointer['m_PathID']], obj.assets_file.objects[pointer['m_PathID']]
                            assert x.type == y.type and x.peek_name() == y.peek_name()
                count, projections = root_layout(after, fields, raw, document['scripts'], read)
                outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(after),
                    objects=objects, typed_reference_index_changes=indices, installed_managed_field_layouts_checked=count,
                    existing_field_projections=projections, historical=dict(receipt=receipt, root=record),
                    historical_external_table=[r.path for r in before.assets_file.externals], current_external_table=[r.path for r in after.assets_file.externals],
                    format='Complete native hierarchy, serialization and actual references unchanged after typed index normalization; existing installed projection and metadata retained'))
                inputs.pop(path)
            except (AssertionError, KeyError, ValueError, OSError) as error:
                pending.append(dict(path=path, reason=str(error), object=context))
            print('Compared region/dependency:', path, 'bound', len(outputs), 'pending', len(pending), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for name in ('bind_current_minimap_dependency_graphs.py', 'bind_current_minimap_roots.py', 'bind_current_minimap_prefab_graphs.py',
                 'compare_native_pointer_indices.py', 'bind_current_map14_environment_prefabs.py', 'current_component_schemas.py',
                 'official_unity_schema.py', 'current_native_apk.py', 'official_apk.py'):
        path = 'scripts/' + name
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        pending=pending, historical_bundle_inputs=list(bundles.values()), schemas=schemas.records,
        operation='Bind only installed region and dependency prefabs selected from remaining historical resources. Keep unchanged source graphs, local projections and metadata; no unused resource is converted. Changed graphs remain separate. Same format/content requires no runtime validation.')
    work.mkdir(parents=True, exist_ok=True)
    (work / 'region-dependency-selection.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8')
    if outputs:
        (ROOT / RECEIPT).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    args = parser.parse_args()
    bind(args.work.resolve(), args.selection.resolve())
