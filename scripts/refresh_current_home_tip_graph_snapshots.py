"""Refresh changed installed tip snapshots from their existing selector roots."""
import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import subprocess
import zipfile

from bind_current_materials import pointers
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity, pointer
from refresh_current_home_tip_source_objects import sha, encode
from stage_current_npc_skeleton_data import schema_inputs

PREVIOUS = 'assets/reference/current-home-tip-source-objects-source-manifest.json'
RECEIPT = 'assets/reference/current-home-tip-graph-snapshots-source-manifest.json'


def formats(objects):
    """Compare declared JSON field shapes per native/managed type, ignoring values."""
    result = defaultdict(set)

    def visit(value, typ, path=''):
        if isinstance(value, dict):
            result[typ].add((path, 'object'))
            for name, child in value.items():
                if name == 'references' and isinstance(child, dict):
                    result[typ].add((path + '/references', 'managed-references-v' + str(child['version'])))
                    for row in child['RefIds']:
                        managed = row['type']
                        if managed['class']:
                            name = 'managed:' + ':'.join(managed[k] for k in ('asm', 'ns', 'class'))
                            visit(row.get('data', {}), name)
                else:
                    visit(child, typ, path + '/' + name)
        elif isinstance(value, list):
            result[typ].add((path, 'array'))
            for child in value:
                visit(child, typ, path + '[]')
        else:
            result[typ].add((path, type(value).__name__))

    for record in objects.values():
        visit(record['fields'], record['type'])
    return result


def stage(work):
    source = OfficialSource()
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent snapshot input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    previous = json.loads(read(PREVIOUS))
    assert previous['manifest'] == source.version and previous['apk_sha256'] == source.apk_sha256
    historical = {}
    for path in previous['inputs']:
        if path.startswith('assets/reference/'):
            historical[path] = json.loads(read(path))
    targets, old_all, payload_guids = {}, {}, {}
    for row in previous['pending']:
        path = row['path']
        raw, meta = read(path), read(path + '.meta')
        old = json.loads(raw)
        assert set(old) == {'manifest', 'scope', 'objects'} and old['manifest'] != source.version
        origins = [dict(receipt=name, pointer=p, sha256=d) for name, receipt in historical.items()
                   for n, d, _, p, _ in records(receipt)
                   if n == path and d in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}]
        assert origins, ('Recover authenticated historical output', path)
        targets[path] = dict(old=old, raw=raw, meta=meta, origins=origins, roots=[], addresses=[])
        old_all.update(old['objects'])
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        assert guid not in payload_guids
        payload_guids[guid] = path
    # Shared address assets can live outside the folder containing their payload.
    tracked = subprocess.check_output(['git', 'ls-files', '-z', '--', 'unity/Assets/Official/Home/UI'], cwd=ROOT).decode().split('\0')
    for path in tracked:
        if '/TipAddresses/' not in path or not path.endswith('.asset'):
            continue
        raw = (ROOT / path).read_bytes()
        match = re.search(rb'sourceGraphData: \{fileID: 4900000, guid: ([a-f0-9]{32}), type: 3\}', raw)
        if not match or match[1].decode() not in payload_guids:
            continue
        read(path)
        read(path + '.meta')
        body = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))[11400000]['MonoBehaviour']
        target = targets[payload_guids[match[1].decode()]]
        key = body['originalIdentity']
        assert key in target['old']['objects']
        target['roots'].append(key)
        target['addresses'].append(dict(path=path, identity=key, fields=body))
    old_formats = formats(old_all)
    schemas = CurrentSchemas()
    for row in schema_inputs(source):
        assert sha(read(row['path'])) == row['sha256']
    current, bundles, edges = {}, {}, {}
    outputs, pending = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])

        def original(record):
            origin = record['source']
            bundle = origin['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            return bundles[bundle][str(origin['path_id'])]

        def collect(obj):
            key = identity(obj)
            if key in current:
                return key
            assert obj.type.name == 'MonoBehaviour'
            script = obj.read(check_read=False).m_Script.read()
            name = script.m_ClassName
            assert name.startswith('TipDot'), name
            fields = schemas.read(obj)
            current[key] = dict(type=name, fields=fields, original_sha256=sha(obj.get_raw_data()), source=apk.provenance(obj))
            edges[key] = []
            for value in pointers({k: v for k, v in fields.items() if k != 'm_Script'}):
                linked = pointer(value, obj)
                assert linked.type.name == 'MonoBehaviour'
                linked_script = linked.read(check_read=False).m_Script.read()
                assert linked_script.m_ClassName.startswith('TipDot'), linked_script.m_ClassName
                edges[key].append(collect(linked))
            return key

        for path, target in targets.items():
            assert target['roots'], ('Existing selector addresses not found', path)
            roots = []
            for key in target['roots']:
                obj = original(target['old']['objects'][key])
                assert identity(obj) == key
                roots.append(collect(obj))
            reachable = set()

            def visit(key):
                if key not in reachable:
                    reachable.add(key)
                    for linked in edges[key]:
                        visit(linked)

            for key in roots:
                visit(key)
            old_objects = target['old']['objects']
            ordered = [key for key in old_objects if key in reachable]
            ordered += [key for key in current if key in reachable and key not in old_objects]
            objects = {key: current[key] for key in ordered}
            # Selector adapters retain names, scopes and node IDs; migrate any
            # differing address explicitly instead of silently changing it here.
            for address in target['addresses']:
                body = address['fields']
                fields = current[address['identity']]['fields']
                assert body['m_Name'] == fields['m_Name'], address['path']
                for name in ('Type', 'Scope', 'TipDotNodeId'):
                    if name in body:
                        assert body[name] == fields[name], (address['path'], name)
            new_formats = formats(objects)
            changes = [dict(type=typ, added=sorted(shape - old_formats.get(typ, set())),
                            removed=sorted(old_formats.get(typ, set()) - shape))
                       for typ, shape in new_formats.items() if shape != old_formats.get(typ)]
            payload = encode(dict(manifest=source.version, scope=target['old']['scope'], objects=objects))
            if b'\r\n' in target['raw']:
                payload = payload.replace(b'\n', b'\r\n')
            staged = work / 'staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            outputs.append(dict(path=path, previous_sha256=sha(target['raw']), sha256=sha(payload),
                meta_sha256=sha(target['meta']), historical_projections=target['origins'],
                selector_addresses=[dict(path=r['path'], identity=r['identity']) for r in target['addresses']],
                root_identities=list(dict.fromkeys(roots)), object_count=len(objects),
                changed_native_objects=[key for key in objects.keys() & old_objects.keys()
                    if objects[key]['original_sha256'] != old_objects[key]['original_sha256']],
                added_dependency_objects=sorted(objects.keys() - old_objects.keys()),
                removed_dependency_objects=sorted(old_objects.keys() - objects.keys()),
                format_change=bool(changes), schema_changes=changes))
            inputs.pop(path)
            print('Staged current snapshot:', path, 'objects:', len(objects), flush=True)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/current_component_schemas.py',
                 'scripts/official_unity_schema.py', 'scripts/prepare_current_partner_native.py',
                 'scripts/refresh_current_home_tip_source_objects.py', 'scripts/stage_current_npc_skeleton_data.py',
                 'scripts/bind_current_materials.py', 'scripts/inventory_resource_source_versions.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        outputs=outputs, pending=pending,
        schemas={name: dict(sha256=sha(encode(value))) for name, value in schemas.records.items()},
        native_objects={key: {k: v for k, v in row.items() if k != 'fields'} for key, row in current.items()},
        operation='Replace only existing changed home tip source snapshots. Start from every already installed selector address bound to each snapshot, decode complete current native and managed fields and follow only the current TipDot dependency closure. Preserve snapshot container/scope, asset identity and selector name/type/scope/node-ID contracts. Add only newly required dependencies inside the existing JSON; remove dependencies no longer reachable. New managed payload types or changed field formats require actual Unity import and selector binding validation before installation.')
    (work / 'home-tip-graph-snapshots-plan.json').write_bytes(encode(proof))
    print('Current snapshots:', len(outputs), 'pending:', len(pending), flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    proof = json.loads((work / 'home-tip-graph-snapshots-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    assert not (ROOT / RECEIPT).exists() and proof['outputs']
    if any(row['format_change'] for row in proof['outputs']):
        validation_path = work / 'tip-graph-validation-proof.json'
        validation = json.loads(validation_path.read_bytes())
        assert validation['passed'] and validation['plan_sha256'] == sha((work / 'home-tip-graph-snapshots-plan.json').read_bytes())
        assert validation['manifest'] == source.version and validation['exit_code'] == 0
        for path, digest in validation['inputs'].items():
            assert sha((ROOT / path).read_bytes()) == digest, path
        proof['validation'] = validation
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((work / 'staged' / path).read_bytes()) == row['sha256']
    with zipfile.ZipFile(work / 'installed-preimages.zip', 'x', zipfile.ZIP_DEFLATED) as backup:
        for row in proof['outputs']:
            for path in (row['path'], row['path'] + '.meta'):
                backup.write(ROOT / path, path)
    with zipfile.ZipFile(work / 'installed-preimages.zip') as backup:
        assert backup.testzip() is None
        for row in proof['outputs']:
            assert sha(backup.read(row['path'])) == row['previous_sha256']
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current tip graph snapshots:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else stage)(args.work.resolve())
