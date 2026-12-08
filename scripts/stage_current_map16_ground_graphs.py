"""Compare installed Whale Island ground and minimap native hierarchy roots."""
import argparse
import json
from pathlib import Path
from collections import Counter
import subprocess
import hashlib
import requests

from official_source import ROOT, OfficialSource
from official_apk import Apk, UnityPy
from current_native_apk import CurrentNativeApk
from bind_current_unchanged_map14_prefab_graphs import graph, sha
from prepare_unity_map10_battle_data import json_bytes
from current_component_schemas import CurrentSchemas


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty or name == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    items = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        assert sha(read(union['path'])) == union['sha256']
        for kind, receipt, output in (
            ('ground', 'map16-current-ground-source-manifest.json', 'unity/Assets/Official/World/Map/16/NativeCurrent/Resources/Map16/Native/current-ground.prefab'),
            ('minimapGround', 'map16-current-minimap-regions-source-manifest.json', 'unity/Assets/Official/World/Map/16/NativeMiniMapCurrent/Resources/Map16/Native/mini-map-ground.prefab')):
            name = 'assets/reference/official-map/' + receipt
            history = json.loads(read(name))
            assert history['manifest'] == '884_156692' and history['mapClassId'] == 16
            root = history['root_source']
            origin = root['originalSource']
            historical_bundle = '.tools/source-packages/cloud/DefaultPackage/' + origin['bundle_hash'] + '.bundle'
            bundle_path = ROOT / historical_bundle
            if not bundle_path.exists():
                response = requests.get(origin['url'], timeout=(15, 60))
                response.raise_for_status()
                recovered = response.content
                assert sha(recovered) == origin['bundle_sha256'] and len(recovered) == origin['bundle_size']
                assert hashlib.md5(recovered).hexdigest() == origin['bundle_hash']
                bundle_path.parent.mkdir(parents=True, exist_ok=True)
                bundle_path.write_bytes(recovered)
            raw = read(historical_bundle)
            assert sha(raw) == origin['bundle_sha256']
            env = UnityPy.load(Apk.decode(raw))
            old, = [obj for obj in env.objects if str(obj.path_id) == origin['path_id']]
            current, = [obj for obj in apk.objects(origin['bundle']) if str(obj.path_id) == origin['path_id']]
            assert old.type.name == current.type.name == 'GameObject'
            assert old.read().m_Name == current.read().m_Name == root['name']
            before, after = graph(old), graph(current)
            assert sha(read(output)) == history['outputs'][output]
            assert sha(read(output + '.meta')) == history['outputs'][output + '.meta']
            old_external = [value.path for value in old.assets_file.externals]
            current_external = [value.path for value in current.assets_file.externals]
            changed = [key for key in sorted(set(before) | set(after)) if before.get(key) != after.get(key)]
            differences = []
            for identity in changed:
                a, b = old.assets_file.objects[int(identity)], current.assets_file.objects[int(identity)]
                assert a.type.name == b.type.name
                if b.type.name == 'MonoBehaviour':
                    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
                    fields_a, fields_b = schemas.read(a), schemas.read(b)
                    schema_records = schemas.records
                else:
                    fields_a, fields_b = a.read_typetree(check_read=True), b.read_typetree(check_read=True)
                    schema_records = []
                differences.append(dict(path_id=identity, type=b.type.name, previous=fields_a, current=fields_b,
                                        schema_records=schema_records))
            items.append(dict(kind=kind, history=name, path=output, sha256=inputs[output], meta_sha256=inputs[output + '.meta'],
                historical_source=origin, current_source=apk.provenance(current),
                old_graph_sha256=sha(json_bytes(before)), current_graph_sha256=sha(json_bytes(after)),
                old_counts=dict(Counter(row['type'] for row in before.values())), current_counts=dict(Counter(row['type'] for row in after.values())),
                changed_objects=changed, field_differences=differences, old_external=old_external, current_external=current_external,
                same_graph=before == after, same_external_table=old_external == current_external))
            print(kind, 'objects:', len(before), len(after), 'changed:', len(changed), 'same external:', old_external == current_external, flush=True)
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/bind_current_unchanged_map14_prefab_graphs.py'):
        read(name)
    folder = work / 'map16-ground-current'
    folder.mkdir(exist_ok=True)
    (folder / 'plan.json').write_bytes(json_bytes(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        mapClassId=16, inputs=inputs, items=items, installed=False)))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    stage(parser.parse_args().work.resolve())
