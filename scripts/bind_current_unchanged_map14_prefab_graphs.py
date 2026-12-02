"""Retain installed prefabs only after comparing every native hierarchy object."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess

from bind_current_unchanged_map14_prefabs import SOURCE, BINDING, sha
from current_native_apk import CurrentNativeApk
from official_apk import Apk, ROOT, UnityPy
from official_source import OfficialSource


BUNDLES = 'assets/reference/official-map/current-map14-unchanged-entity-prefabs-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map14-unchanged-prefab-graphs-source-manifest.json'


def graph(root):
    objects, pending = {}, [root]
    while pending:
        obj = pending.pop()
        key = str(obj.path_id)
        assert key not in objects, ('Repeated hierarchy object', key)
        assert obj.assets_file is root.assets_file, 'Hierarchy crosses serialized source files'
        objects[key] = dict(type=obj.type.name, sha256=sha(obj.get_raw_data()))
        for pair in obj.read().m_Component:
            component = pair.component.deref()
            key = str(component.path_id)
            assert key not in objects and component.assets_file is root.assets_file
            objects[key] = dict(type=component.type.name, sha256=sha(component.get_raw_data()))
            if component.type.name in ('Transform', 'RectTransform'):
                pending.extend(child.read().m_GameObject.deref() for child in component.read().m_Children)
    return objects


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    inputs = {}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    binding, prior = json.loads(read(BINDING)), json.loads(read(BUNDLES))
    assert prior['manifest'] == source.version and prior['apk_sha256'] == source.apk_sha256
    snapshot = prior['historical_input_snapshot']
    historical = subprocess.check_output(['git', 'show', snapshot['revision'] + ':' + SOURCE], cwd=ROOT)
    assert sha(historical) == snapshot['sha256']
    previous = json.loads(historical)
    assert any(r['path'] == SOURCE and r['sha256'] == sha(historical) for r in binding['inputs'])
    old_bundles = {r['name']: (index, r) for index, r in enumerate(previous['inputs'])}
    installed = {r['originalPath']: (index, r) for index, r in enumerate(binding['bindings'])}
    covered = {r['original_path'] for r in prior['outputs']}
    loaded, bundles, outputs, pending = {}, {}, [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
        for index, row in enumerate(previous['selection']['prefabs']):
            if row['path'] in covered:
                continue
            name = row['source']['bundle']
            old_index, old_bundle = old_bundles[name]
            path = '.tools/source-packages/cloud/DefaultPackage/' + old_bundle['raw_md5'] + '.bundle'
            if not (ROOT / path).exists():
                pending.append(dict(original_path=row['path'], reason='Historical raw bundle requires recovery'))
                continue
            if name not in loaded:
                raw = read(path)
                assert sha(raw) == old_bundle['raw_sha256']
                env = UnityPy.load(Apk.decode(raw))
                loaded[name] = {str(o.path_id): o for o in env.objects}
                bundles[name] = dict(bundle=name, historical_input=path, historical_sha256=sha(raw),
                    historical_receipt=dict(snapshot=snapshot, pointer='/inputs/' + str(old_index)))
            original = loaded[name][row['source']['path_id']]
            assert sha(original.get_raw_data()) == row['object_sha256']
            current = apk.asset(name, row.get('container_path', row['path']))
            before, after = graph(original), graph(current)
            old_external = [r.path for r in original.assets_file.externals]
            new_external = [r.path for r in current.assets_file.externals]
            if before != after or old_external != new_external:
                changed = [pid for pid in set(before) | set(after) if before.get(pid) != after.get(pid)]
                pending.append(dict(original_path=row['path'], different_objects=len(changed),
                    external_table_changed=old_external != new_external,
                    reason='Native prefab content differs; migrate current fields separately'))
                continue
            binding_index, record = installed[row['path']]
            target = record['prefab']['path']
            if target in dirty or target + '.meta' in dirty:
                pending.append(dict(path=target, original_path=row['path'], reason='Concurrent edit'))
                continue
            payload, meta = read(target), read(target + '.meta')
            assert sha(payload.replace(b'\r\n', b'\n')) == record['prefab']['sha256'], target
            assert sha(meta.replace(b'\r\n', b'\n')) == record['meta']['sha256'], target
            file_id = int(record['fileID'])
            assert re.search(rb'(?m)^--- !u!1 &' + str(file_id).encode() + rb'\r?$', payload)
            outputs.append(dict(path=target, previous_sha256=sha(payload), sha256=sha(payload), meta_sha256=sha(meta),
                source=apk.provenance(current), object_sha256=sha(current.get_raw_data()), file_id=file_id,
                original_path=row['path'], original_selection_pointer='/selection/prefabs/' + str(index),
                bundle_proof=name, objects=after, external_table=new_external,
                historical=dict(receipt=BINDING, pointer='/bindings/' + str(binding_index), binding=record),
                format='Same native hierarchy objects and complete raw fields, including MonoBehaviours; same ordered external table; existing local prefab bytes and GUID retained'))
            inputs.pop(target)
    read('scripts/bind_current_unchanged_map14_prefab_graphs.py')
    read('scripts/bind_current_unchanged_map14_prefabs.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    assert outputs
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_input_snapshot=snapshot, bundles=list(bundles.values()), outputs=outputs, pending=pending,
        operation='Compare every GameObject, component and descendant in both verified official source prefabs, including exact full raw object bytes and ordered external-reference tables. Bind only identical hierarchies to their verified historical installed snapshots. Preserve existing prefab payloads, local object IDs and metadata. Same format: no runtime validation. External asset contents, changed hierarchies and runtime code are separate migration scopes.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Retained complete current Map14 prefab graphs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    bind()
