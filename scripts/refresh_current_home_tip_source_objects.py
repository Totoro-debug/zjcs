"""Refresh installed home tip snapshots whose complete native objects are unchanged."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess

from UnityPy.classes.PPtr import PPtr

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import identity
from stage_current_npc_skeleton_data import schema_inputs

RECEIPT = 'assets/reference/current-home-tip-source-objects-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode('utf8')


def stage(work):
    assert work.parent == ROOT / 'output/validation'
    marker = json.loads((work / '.zjcs-validation.json').read_bytes())
    assert Path(marker['repository']).resolve() == ROOT
    os.utime(work, None)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    targets = [p for p in tracked if p.startswith('unity/Assets/Official/Home/UI/') and p.endswith('-tip-source-objects.json')]
    inputs = {row['path']: row['sha256'] for row in schema_inputs(source)}

    def read(path):
        assert path not in dirty, ('Concurrent tip snapshot input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    historical = {p: [] for p in targets}
    for path in tracked:
        if not path.startswith('assets/reference/') or not path.endswith('.json') or path in dirty:
            continue
        raw = (ROOT / path).read_bytes()
        try:
            document = json.loads(raw)
        except (ValueError, UnicodeError):
            continue
        used = False
        for target, digest, version, pointer, meta_digest in records(document):
            if target in historical and version and version != source.version:
                historical[target].append(dict(receipt=path, sha256=digest, pointer=pointer))
                used = True
        if used:
            inputs[path] = sha(raw)
    decoded, pending, outputs, origins = {}, [], [], {}
    schemas = CurrentSchemas()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        bundles = {}
        for path in targets:
            before = read(path)
            old = json.loads(before)
            if old['manifest'] == source.version:
                continue
            assert set(old) == {'manifest', 'scope', 'objects'}
            matches = [r for r in historical[path] if r['sha256'] in {sha(before), sha(before.replace(b'\r\n', b'\n'))}]
            assert matches, ('Historical snapshot bytes are not recorded', path)
            meta = read(path + '.meta')
            updated, failures = {}, []
            for key, record in old['objects'].items():
                origin = record['source']
                pair = origin['bundle'], origin['path_id']
                if pair not in decoded:
                    bundle, path_id = pair
                    if bundle not in bundles:
                        bundles[bundle] = {str(obj.path_id): obj for obj in apk.objects(bundle)}
                    obj = bundles[bundle].get(path_id)
                    if obj is None:
                        failures.append(dict(identity=key, reason='Historical native object is absent from current bundle'))
                        continue
                    assert obj.type.name == 'MonoBehaviour'
                    script = obj.read(check_read=False).m_Script.read()
                    full_type = '.'.join(filter(None, [script.m_Namespace, script.m_ClassName]))
                    decoded[pair] = (obj, sha(obj.get_raw_data()), full_type)
                obj, digest, full_type = decoded[pair]
                if digest != record['original_sha256']:
                    failures.append(dict(identity=key, reason='Complete current native bytes changed', current_sha256=digest))
                    continue
                assert identity(obj) == key and full_type == record['type'], (path, key)
                # Decode the complete current schema, including managed references.
                fields = schemas.read(obj)
                if fields != record['fields']:
                    failures.append(dict(identity=key, reason='Current complete field decoding differs from installed snapshot'))
                    continue

                def references(value, location=''):
                    if isinstance(value, dict):
                        if set(value) == {'m_FileID', 'm_PathID'}:
                            if not value['m_PathID']:
                                return
                            target = PPtr(**value, assetsfile=obj.assets_file).deref()
                            if location == '/m_Script':
                                assert target.type.name == 'MonoScript'
                                return
                            target_key = identity(target)
                            if target_key not in old['objects']:
                                failure = dict(identity=target_key, reason='Current dependency is absent from installed snapshot')
                                if failure not in failures:
                                    failures.append(failure)
                                return
                            if sha(target.get_raw_data()) != old['objects'][target_key]['original_sha256']:
                                failure = dict(identity=target_key, reason='Resolved dependency has changed current native bytes')
                                if failure not in failures:
                                    failures.append(failure)
                            return
                        for name, child in value.items():
                            references(child, location + '/' + str(name))
                    elif isinstance(value, (list, tuple)):
                        for index, child in enumerate(value):
                            references(child, location + '/' + str(index))

                references(fields)
                current_origin = apk.provenance(obj)
                updated[key] = dict(record, source=current_origin)
                origins[key] = dict(source=current_origin, object_sha256=digest, type=full_type)
            if failures:
                pending.append(dict(path=path, objects=len(old['objects']), failures=failures))
                print('Pending changed snapshot:', path, 'objects:', len(failures), flush=True)
                continue
            current = dict(old, manifest=source.version, objects=updated)
            payload = encode(current)
            if b'\r\n' in before:
                payload = payload.replace(b'\n', b'\r\n')
            destination = work / 'tip-snapshots-staged' / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(payload)
            outputs.append(dict(path=path, sha256=sha(payload), previous_sha256=sha(before), meta_sha256=sha(meta),
                historical_projections=matches, object_count=len(updated), format_change=False))
            print('Staged unchanged native snapshot:', path, len(updated), flush=True)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/official_bundle_reader.py', 'scripts/prepare_current_partner_native.py'):
        read(path)
    for row in outputs:
        inputs.pop(row['path'])
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending, native_objects=origins, schemas=schemas.records,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Refresh only existing home tip dependency JSON snapshots whose every native object has identical complete current bytes, complete decoded fields, identity and resolved dependency closure. Preserve all field values, graph IDs, local metadata and scope. Update source provenance to the fixed latest APK/current resource union. Changed snapshots remain pending; no unused graph conversion. Same contents and format require no runtime validation.')
    (work / 'home-tip-source-object-plan.json').write_bytes(encode(proof))
    print('Same-format snapshots:', len(outputs), 'pending:', len(pending), flush=True)


def install(work):
    proof = json.loads((work / 'home-tip-source-object-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert not (ROOT / RECEIPT).exists() and proof['outputs']
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    writes = {}
    for row in proof['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        before = (ROOT / path).read_bytes()
        assert sha(before) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        raw = (work / 'tip-snapshots-staged' / path).read_bytes()
        assert sha(raw) == row['sha256']
        backup = work / 'tip-snapshots-preimages' / path
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(before)
        assert sha(backup.read_bytes()) == row['previous_sha256']
        writes[path] = raw
    for path, raw in writes.items():
        (ROOT / path).write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current tip snapshots:', len(writes), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
