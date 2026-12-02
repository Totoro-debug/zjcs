"""Bind existing standalone assets to byte-identical current native source objects."""
from __future__ import annotations

import argparse
from collections import defaultdict
import gc
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer


RECEIPT = 'assets/reference/current-unchanged-native-objects-source-manifest.json'
CLASSES = {114: 'MonoBehaviour', 74: 'AnimationClip'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selection = json.loads((work / 'unchanged-native-object-install-selection.json').read_bytes())['selected']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, groups, outputs, pending = {}, defaultdict(list), [], []

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    cache = source.prepared_path / 'native-conversion'
    union_path = (cache / 'source-manifest.json').relative_to(ROOT).as_posix()
    union = json.loads(read(union_path))
    assert union['manifest'] == source.version and union['apk_sha256'] == source.apk_sha256
    bank = {r.get('name'): r for r in union['inputs']}
    for row in selection:
        path = row['path']
        identity = row['identity']
        if any(p in dirty for p in [path, path + '.meta', identity['receipt'], *[h['receipt'] for h in row['historical']]]):
            pending.append(dict(path=path, reason='Concurrent asset or historical source edit'))
            continue
        raw, meta = read(path), read(path + '.meta')
        headers = re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)', raw)
        assert row['class_id'] in CLASSES and len(headers) == 1 and int(headers[0][0]) == row['class_id']
        recorded = pointer(json.loads(read(identity['receipt'])), identity['pointer'])
        assert recorded == identity['record']
        original = recorded['source']
        while isinstance(original.get('source'), dict):
            original = original['source']
        assert original == identity['source']
        target = recorded.get('output', recorded.get('path', recorded.get('file')))
        if isinstance(target, dict):
            target = target['path']
        target = target.replace('\\', '/')
        assert path == target or path.endswith('/' + target)
        historical = []
        for previous in row['historical']:
            value = pointer(json.loads(read(previous['receipt'])), previous['pointer'])
            digest = value['sha256'] if isinstance(value, dict) else value
            assert digest == previous['sha256']
            if digest in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                historical.append(previous)
        assert historical, ('Installed asset no longer matches historical output', path)
        current = bank[original['bundle']]
        assert current == row['current_input']
        groups[current['name']].append((row, historical, sha(raw), sha(meta)))
        inputs.pop(path)
    with CurrentNativeApk(cache, source.version) as apk:
        assert apk.native_union_identity == dict(path=union_path, sha256=inputs[union_path])
        for name, rows in groups.items():
            record = bank[name]
            if record['source']['origin'] == 'apk_zip':
                origin = record['source']
                assert origin['apk_sha256'] == source.apk_sha256
                raw_current = apk.archive.read(origin['apk_entry'])
            else:
                current = apk.reader.read(record['package'], name)
                raw_current, origin = current.data, current.provenance
            assert sha(raw_current) == record['raw_sha256'] and hashlib.md5(raw_current).hexdigest() == record['hash']
            decoded = Apk.decode(raw_current)
            assert sha(decoded) == record['decoded_sha256']
            assert read((cache / record['output']).relative_to(ROOT).as_posix()) == decoded
            env = UnityPy.load(decoded)
            current_objects = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects}
            old_inputs = {}
            for row, historical, digest, meta_digest in rows:
                original = row['identity']['source']
                old_path = row['historical_input']
                if old_path not in old_inputs:
                    old_raw = read(old_path)
                    assert sha(old_raw) == row['historical_input_sha256']
                    assert hashlib.md5(old_raw).hexdigest() == original['bundle_hash']
                    expected = original.get('raw_sha256', original.get('bundle_sha256'))
                    assert expected and sha(old_raw) == expected
                    old_env = UnityPy.load(Apk.decode(old_raw))
                    old_inputs[old_path] = {(o.type.name, str(o.path_id)): o for o in old_env.objects}
                kind = CLASSES[row['class_id']]
                before = old_inputs[old_path][(kind, str(original['path_id']))]
                after = current_objects[(row['cab'].lower(), str(original['path_id']))]
                assert after.type.name == kind and before.get_raw_data() == after.get_raw_data()
                object_digest = sha(after.get_raw_data())
                assert object_digest == row['object_sha256']
                declared = row['identity']['record']
                expected = declared.get('original_sha256', declared.get('raw_sha256', declared.get('object_sha256', declared.get('payload_sha256'))))
                assert expected and expected == object_digest
                old_external = [e.path for e in before.assets_file.externals]
                new_external = [e.path for e in after.assets_file.externals]
                assert old_external == new_external == row['external_table']
                fields = ('origin', 'url', 'manifest', 'source_manifest', 'apk_manifest', 'apk_sha256', 'apk_entry', 'raw_size', 'raw_sha256')
                provenance = {k: origin[k] for k in fields if k in origin}
                provenance.update(bundle=name, bundle_hash=record['hash'], path_id=str(after.path_id))
                if origin['origin'] == 'official_cdn':
                    provenance.update(bundle_size=len(raw_current), bundle_sha256=sha(raw_current))
                outputs.append(dict(path=row['path'], sha256=digest, previous_sha256=digest, meta_sha256=meta_digest,
                    type=kind, source=provenance, cab=after.assets_file.name, object_sha256=object_digest,
                    historical=historical, historical_identity=dict(receipt=row['identity']['receipt'], pointer=row['identity']['pointer']),
                    historical_native_input=dict(path=old_path, sha256=inputs[old_path]), external_table=new_external,
                    format='Identical complete native object and ordered external reference table; retain standalone installed payload, local file ID and metadata'))
            current_objects.clear()
            old_inputs.clear()
            env = None
            gc.collect()
    for name in ('scripts/bind_current_unchanged_native_objects.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/refresh_current_existing_sprites.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    assert outputs
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, pending=pending,
        operation='Bind only historically installed standalone MonoBehaviour and AnimationClip assets after comparing full historical/current native bytes and exact ordered external-reference tables. Verify both raw official bundles, recorded object hashes and installed output snapshots. Preserve payload, GUID and local file ID. Same contents and format: no runtime validation or unused resource conversion. External asset contents, runtime code and embedded object owners remain separate migration scopes.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Retained complete current standalone native objects:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
