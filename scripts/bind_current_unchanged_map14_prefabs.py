"""Retain existing Map14 prefabs only when their complete official source bundle is unchanged."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


SOURCE = 'assets/reference/official-map/map14-native-entity-input-source-manifest.json'
BINDING = 'assets/reference/official-map/map14-entity-prefab-catalog-binding-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map14-unchanged-entity-prefabs-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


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

    previous, binding = json.loads(read(SOURCE)), json.loads(read(BINDING))
    assert previous['manifest'] == binding['manifest'] and previous['mapClassId'] == binding['mapClassId'] == 14
    original_input, = [r for r in binding['inputs'] if r['path'] == SOURCE]
    historical_input = None
    if original_input['sha256'] != inputs[SOURCE]:
        revision = subprocess.check_output(['git', 'rev-parse', '751c61d5bd'], cwd=ROOT).decode().strip()
        snapshot = subprocess.check_output(['git', 'show', revision + ':' + SOURCE], cwd=ROOT)
        assert sha(snapshot) == original_input['sha256']
        original = json.loads(snapshot)
        assert original['selection'] == previous['selection'] and original['inputs'] == previous['inputs']
        historical_input = dict(revision=revision, path=SOURCE, sha256=sha(snapshot),
            method='Exact Git snapshot named by the binding receipt; current selection and bundle inputs are unchanged')
        previous = original
    cache = source.prepared_path / 'native-conversion'
    union_path = (cache / 'source-manifest.json').relative_to(ROOT).as_posix()
    union = json.loads(read(union_path))
    assert union['manifest'] == source.version and union['apk_sha256'] == source.apk_sha256
    old_bundles = {r['name']: (index, r) for index, r in enumerate(previous['inputs'])}
    new_bundles = {r['name']: (index, r) for index, r in enumerate(union['inputs']) if r.get('package') == 'DefaultPackage'}
    installed = {r['originalPath']: (index, r) for index, r in enumerate(binding['bindings'])}
    outputs, pending, bundles = [], [], {}
    with CurrentNativeApk(cache, source.version) as apk:
        assert apk.native_union_identity == dict(path=union_path, sha256=inputs[union_path])
        for index, row in enumerate(previous['selection']['prefabs']):
            name = row['source']['bundle']
            old_index, old_bundle = old_bundles[name]
            if name not in new_bundles or old_bundle['raw_sha256'] != new_bundles[name][1]['raw_sha256']:
                pending.append(dict(original_path=row['path'], reason='Whole official bundle differs; current prefab field migration required'))
                continue
            new_index, new_bundle = new_bundles[name]
            binding_index, installed_row = installed[row['path']]
            path = installed_row['prefab']['path']
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, original_path=row['path'], reason='Concurrent edit'))
                continue
            raw, meta = read(path), read(path + '.meta')
            assert sha(raw.replace(b'\r\n', b'\n')) == installed_row['prefab']['sha256'], path
            assert sha(meta.replace(b'\r\n', b'\n')) == installed_row['meta']['sha256'], path
            local_id = int(installed_row['fileID'])
            assert re.search(rb'(?m)^--- !u!1 &' + str(local_id).encode() + rb'\r?$', raw), path
            # The source comparison covers every object and external-reference
            # table in this bundle, rather than just the root GameObject bytes.
            if name not in bundles:
                native_input = (cache / new_bundle['output']).relative_to(ROOT).as_posix()
                native_bytes = read(native_input)
                assert sha(native_bytes) == new_bundle['decoded_sha256']
                verified = apk.reader.read('DefaultPackage', name)
                assert sha(verified.data) == old_bundle['raw_sha256'] == new_bundle['raw_sha256']
                apk.load(name)
                bundles[name] = dict(bundle=name, raw_sha256=new_bundle['raw_sha256'],
                    current_input=native_input, decoded_sha256=new_bundle['decoded_sha256'],
                    historical=dict(receipt=SOURCE, pointer='/inputs/' + str(old_index), raw_sha256=old_bundle['raw_sha256']),
                    current=dict(receipt=union_path, pointer='/inputs/' + str(new_index)))
            root = apk.asset(name, row.get('container_path', row['path']))
            origin = apk.provenance(root)
            assert root.type.name == 'GameObject' and str(root.path_id) == row['source']['path_id']
            assert sha(root.get_raw_data()) == row['object_sha256']
            assert origin['bundle'] == name
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                source=origin, object_sha256=sha(root.get_raw_data()), file_id=local_id,
                original_path=row['path'],
                historical=dict(receipt=BINDING, pointer='/bindings/' + str(binding_index), binding=installed_row),
                native_input=dict(receipt=SOURCE, pointer='/selection/prefabs/' + str(index)),
                bundle_proof=name,
                format='Exact existing prefab payload, object IDs, GUID and serialized layouts retained; entire native source bundle is byte-identical'))
            inputs.pop(path)
    read('scripts/bind_current_unchanged_map14_prefabs.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    assert outputs
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        historical_input_snapshot=historical_input, bundles=list(bundles.values()), outputs=outputs, pending=pending,
        operation='Bind only already installed Map14 entity prefabs whose complete official bundle is unchanged. Verify the current input payload, historical installed snapshot, metadata and root identity; preserve all local prefab bytes. External resource contents and runtime code are migrated separately. Same format: no runtime validation. Changed bundles remain explicitly pending; this is not a whole-map completion claim.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Retained current Map14 prefab payloads:', len(outputs), 'unchanged whole bundles:', len(bundles), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    bind()
