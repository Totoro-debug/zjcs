"""Bind remaining installed clips whose complete current native inputs are identical."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents
from UnityPy.classes.PPtr import PPtr

RECEIPT = 'assets/reference/current-remaining-animation-inputs-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def native_records(value, pointer=''):
    if isinstance(value, dict):
        source = value.get('source', {})
        digest = value.get('original_sha256', value.get('raw_sha256', value.get('object_sha256', value.get('objectSha256'))))
        paths = [value.get(key, '') for key in ('output', 'path', 'native_path', 'native_source')]
        paths = [path.replace('\\', '/') for path in paths if isinstance(path, str)]
        if isinstance(source, dict) and source.get('bundle') and source.get('path_id') and digest and (
                value.get('type') == 'AnimationClip' or any(path.endswith('.anim') for path in paths)
                or isinstance(value.get('name'), str) and isinstance(value.get('tracks'), list)):
            yield dict(record=value, pointer=pointer, paths=paths, sha256=digest)
        for key, child in value.items():
            if isinstance(child, (dict, list)) and key not in ('inputs', 'source', 'schemas', 'validation'):
                yield from native_records(child, pointer + '/' + str(key).replace('~', '~0').replace('/', '~1'))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from native_records(child, pointer + '/' + str(index))


def object_inputs(value, pointer=''):
    if isinstance(value, dict):
        digest = value.get('original_sha256', value.get('object_sha256', value.get('payload_sha256')))
        if value.get('bundle') and value.get('path_id') and isinstance(digest, str) and re.fullmatch('[a-f0-9]{64}', digest):
            yield dict(record=dict(source=value), pointer=pointer, paths=[], sha256=digest)
        for key, child in value.items():
            if isinstance(child, (dict, list)):
                yield from object_inputs(child, pointer + '/' + str(key).replace('~', '~0').replace('/', '~1'))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from object_inputs(child, pointer + '/' + str(index))


def historical_snapshot(path, expected):
    revisions = subprocess.check_output(['git', 'log', '--format=%H', '--', path], cwd=ROOT).decode().splitlines()
    for revision in revisions:
        raw = subprocess.check_output(['git', 'show', revision + ':' + path], cwd=ROOT)
        if raw.startswith(b'version https://git-lfs.github.com/spec/v1'):
            oid = re.search(rb'(?m)^oid sha256:([a-f0-9]{64})$', raw)[1].decode()
            blob = ROOT / '.git/lfs/objects' / oid[:2] / oid[2:4] / oid
            if not blob.is_file():
                continue
            raw = blob.read_bytes()
            assert sha(raw) == oid
        if expected in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
            return raw, revision
    return None, None


def stage(work, selection_path, recovered=False):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    receipt_path = RECEIPT.replace('animation-inputs-', 'animation-recovered-inputs-') if recovered else RECEIPT
    assert not (ROOT / receipt_path).exists()
    os.utime(work, None)
    source = OfficialSource()
    selection_raw = selection_path.read_bytes()
    selection = json.loads(selection_raw)
    assert selection['manifest'] == source.version
    targets = [row for row in selection['remaining'] if row['path'].endswith('.anim')]
    if recovered:
        previous = json.loads((ROOT / RECEIPT).read_bytes())
        wanted = {row['path'] for row in previous['pending']}
        targets = [row for row in targets if row['path'] in wanted]
    targets.sort(key=lambda row: (not any(r['manifest'] == '884_156692' for r in row['historical']), row['path']))
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, receipts, bundles, outputs, pending = {}, {}, {}, [], []
    historical_snapshots = {}

    def read(path):
        assert path not in dirty, ('Concurrent animation input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def recover_snapshot_clips(name, data, seen=None):
        seen = set() if seen is None else seen
        if name in seen:
            return []
        seen.add(name)
        found = []
        related = [(r[0], r[1]) for r in records(data) if r[0].endswith('.json')]
        source_inputs = data.get('inputs', [])
        if isinstance(source_inputs, dict):
            related += [(path, digest) for path, digest in source_inputs.items() if path.endswith('.json') and isinstance(digest, str)]
        elif isinstance(source_inputs, list):
            related += [(r['path'], r['sha256']) for r in source_inputs if isinstance(r, dict) and isinstance(r.get('path'), str)
                and r['path'].endswith('.json') and r.get('sha256')]
        for path, expected in related:
            if path in dirty or not (ROOT / path).is_file() or path in seen:
                continue
            raw = (ROOT / path).read_bytes()
            revision = None
            if expected not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                if not path.startswith('unity/Assets/') or not any(native_records(json.loads(raw))):
                    continue
                key = path, expected
                if key not in historical_snapshots:
                    historical_snapshots[key] = historical_snapshot(path, expected)
                raw, revision = historical_snapshots[key]
                if raw is None:
                    continue
            else:
                read(path)
            snapshot = json.loads(raw)
            if path.startswith('assets/reference/'):
                found.extend(recover_snapshot_clips(path, snapshot, seen))
            else:
                seen.add(path)
                for row in native_records(snapshot):
                    found.append(dict(row, snapshot=dict(path=path, revision=revision, sha256=sha(raw), owner_receipt=name)))
        return found

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        if recovered:
            read(RECEIPT)

        def original(origin):
            bundle = origin['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(obj.path_id): obj for obj in apk.objects(bundle)}
            return bundles[bundle][str(origin['path_id'])]

        for target in targets:
            path = target['path']
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Concurrent installed clip or importer edit'))
                continue
            raw, meta = read(path), read(path + '.meta')
            digest_set = {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
            assert sha(raw) == target['sha256'], ('Selection changed', path)
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            clip_docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
            clip_roots = [body['AnimationClip'] for body in clip_docs.values() if 'AnimationClip' in body]
            if len(clip_roots) != 1:
                pending.append(dict(path=path, reason='Existing animation is not one serialized AnimationClip',
                    serialized_types=[kind for body in clip_docs.values() for kind in body]))
                continue
            clip, = clip_roots
            candidates = []
            for historical in target['historical']:
                name = historical['receipt']
                if name in dirty:
                    continue
                if name not in receipts:
                    data = json.loads(read(name))
                    native = list(native_records(data))
                    if recovered:
                        native += recover_snapshot_clips(name, data)
                    receipts[name] = data, native, list(object_inputs(data.get('inputs', []), '/inputs'))
                data, native, bare_inputs = receipts[name]
                installed = [r for r in records(data) if r[0] == path and r[1] in digest_set]
                if not installed:
                    continue
                matched_guid = [r for r in native if r['record'].get('guid') == guid]
                matched_path = [r for r in native if any(Path(p).name == Path(path).name for p in r['paths'])]
                matched_snapshot = [r for r in native if r.get('snapshot') and r['record'].get('name') == clip['m_Name']]
                matches = matched_guid or matched_path or matched_snapshot
                if not matches:
                    # Older importers record object hashes without an output
                    # member. Recover their named clip identity from those
                    # authenticated object inputs, rather than a global name.
                    matches = []
                    for candidate in bare_inputs:
                        try:
                            obj = original(candidate['record']['source'])
                            if obj.type.name == 'AnimationClip' and obj.read().m_Name == clip['m_Name']:
                                matches.append(candidate)
                        except (KeyError, FileNotFoundError):
                            continue
                for candidate in matches:
                    candidates.append(dict(candidate, receipt=name, installed_output_pointers=[r[3] for r in installed]))
            if not candidates:
                pending.append(dict(path=path, reason='Recover the historical native clip-to-installed projection mapping'))
                continue
            proofs, reasons = [], []
            seen = set()
            for candidate in candidates:
                record = candidate['record']
                origin = record['source']
                key = origin['bundle'], str(origin['path_id']), candidate['sha256']
                if key in seen:
                    continue
                seen.add(key)
                try:
                    obj = original(origin)
                    assert obj.type.name == 'AnimationClip', 'Current object kind differs'
                    assert sha(obj.get_raw_data()) == candidate['sha256'], 'Complete current animation bytes changed'
                    fields = obj.read_typetree(check_read=True)
                    assert fields['m_Name'] == clip['m_Name'], 'Preserve the original installed clip-name adaptation'
                    script_references = []
                    scripts = receipts[candidate['receipt']][0].get('native_scripts', {})
                    required_guids = set()
                    for pointer in pointers(fields):
                        linked = PPtr(**pointer, assetsfile=obj.assets_file).deref()
                        assert linked.type.name == 'MonoScript', 'Bind non-script animation references separately'
                        script = linked.read()
                        full_name = '.'.join(filter(None, (script.m_Namespace, script.m_ClassName)))
                        binding = scripts.get(full_name)
                        assert binding, 'Recover installed script binding: ' + full_name
                        script_path = binding['path']
                        assert sha(read(script_path)) == binding['sha256'], ('Historical script implementation changed', full_name)
                        script_meta = read(script_path + '.meta')
                        assert sha(script_meta) == binding['meta_sha256']
                        script_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode()
                        assert binding['pointer'] == dict(fileID=11500000, guid=script_guid, type=3)
                        required_guids.add(script_guid)
                        script_references.append(dict(source=apk.provenance(linked), object_sha256=sha(linked.get_raw_data()),
                            full_name=full_name, installed_binding=binding))
                    assert set(g.decode() for g in re.findall(rb'guid: ([a-f0-9]{32})', raw)) == required_guids, 'Installed clip script reference set differs'
                    proofs.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                        name=fields['m_Name'], script_references=script_references, historical_receipt=candidate['receipt'],
                        historical_object_pointer=candidate['pointer'], installed_output_pointers=candidate['installed_output_pointers'],
                        historical_snapshot=candidate.get('snapshot')))
                except (KeyError, FileNotFoundError, AssertionError, ValueError) as error:
                    reasons.append(dict(bundle=key[0], path_id=key[1], reason=str(error)))
            if reasons or not proofs:
                pending.append(dict(path=path, reason='Native identity, content or reference adaptation requires migration', candidates=reasons))
                print('Pending animation:', path, flush=True)
                continue
            outputs.append(dict(path=path, sha256=sha(raw), previous_sha256=sha(raw), meta_sha256=sha(meta),
                guid=guid, format_change=False, native_inputs=proofs,
                operation='Complete current native input is identical and all used script references retain their authenticated installed bindings; preserve the existing projection, consumer mode, local IDs, path and metadata bytes.'))
            inputs.pop(path)
            print('Bound identical current animation:', path, flush=True)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/official_bundle_reader.py',
                 'scripts/inventory_resource_source_versions.py', 'scripts/prepare_current_partner_native.py', 'scripts/bind_current_materials.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        receipt_path=receipt_path,
        selection_sha256=sha(selection_raw), outputs=outputs, pending=pending,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Bind only remaining already installed clips with matching recorded historical projections, GUID/output filename mapping or named native object inputs from the same historical importer. Require identical complete current native bytes and verify every script pointer against its historical installed binding and unchanged script/meta bytes. Require all candidate native inputs to pass. Preserve all existing imported clip data and consumer adaptations. Same input contents and resource format require no runtime validation. Changed, relocated or unsupported references remain pending; no unused animation conversion.')
    (work / 'remaining-animation-input-plan.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound current identical clips:', len(outputs), 'pending:', len(pending), flush=True)


def install(work):
    proof = json.loads((work / 'remaining-animation-input-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    receipt_path = proof.get('receipt_path', RECEIPT)
    assert receipt_path in (RECEIPT, RECEIPT.replace('animation-inputs-', 'animation-recovered-inputs-'))
    assert not (ROOT / receipt_path).exists() and proof['outputs']
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        assert path not in dirty and sha((ROOT / path).read_bytes()) == digest, path
    for row in proof['outputs']:
        path = row['path']
        assert path not in dirty and path + '.meta' not in dirty
        assert sha((ROOT / path).read_bytes()) == row['sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
    (ROOT / receipt_path).write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed current native clip bindings:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--recovered-projections', action='store_true')
    args = parser.parse_args()
    if args.install:
        install(args.work.resolve())
    else:
        assert args.selection is not None
        stage(args.work.resolve(), args.selection.resolve(), args.recovered_projections)
