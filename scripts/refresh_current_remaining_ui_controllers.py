"""Refresh existing flat UI controller references using installed current clips."""
import argparse
import copy
import json
import os
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace
import zipfile

from bind_current_materials import pointers
from bind_current_remaining_animation_inputs import historical_snapshot
from current_native_apk import CurrentNativeApk
from home_bottom_bar_animator_binding import verify_controller
from inventory_resource_source_versions import records
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity, pointer
from refresh_current_home_tip_source_objects import encode, sha

RECEIPT = 'assets/reference/current-remaining-ui-controllers-source-manifest.json'
PROVIDERS = (
    'assets/reference/current-native-animation-assets-source-manifest.json',
    'assets/reference/current-exported-ui-clips-source-manifest.json',
    'assets/reference/current-remaining-animation-inputs-source-manifest.json',
    'assets/reference/current-remaining-animation-recovered-inputs-source-manifest.json',
    'assets/reference/current-remaining-normal-clips-source-manifest.json',
)


def controller_records(value, location=''):
    if isinstance(value, dict):
        source = value.get('source')
        paths = [value.get(k, '') for k in ('path', 'output', 'native', 'native_path', 'native_source')]
        digest = value.get('original_sha256', value.get('raw_sha256', value.get('object_sha256', value.get('objectSha256'))))
        if isinstance(source, dict):
            digest = digest or source.get('objectSha256')
        if isinstance(source, dict) and source.get('bundle') and source.get('path_id') and digest and (
                value.get('type') in ('AnimatorController', 'AnimatorOverrideController') or
                isinstance(value.get('native'), dict) and 'm_Controller' in value['native'] or
                any(isinstance(p, str) and p.lower().endswith(('.controller', '.overridecontroller')) for p in paths)):
            yield dict(record=value, pointer=location, paths=paths, sha256=digest)
        for name, child in value.items():
            if isinstance(child, (dict, list)) and name not in ('inputs', 'source', 'validation', 'schemas'):
                yield from controller_records(child, location + '/' + str(name).replace('~', '~0').replace('/', '~1'))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            yield from controller_records(child, location + '/' + str(index))


def stage(work, selection_path):
    source = OfficialSource()
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    os.utime(work, None)
    selection_raw = selection_path.read_bytes()
    selection = json.loads(selection_raw)
    assert selection['manifest'] == source.version
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, providers, history = {}, {}, {}

    def read(path):
        assert path not in dirty, ('Concurrent controller input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def snapshot_controllers(name, data, seen=None):
        seen = set() if seen is None else seen
        if name in seen:
            return []
        seen.add(name)
        related = [(r[0], r[1]) for r in records(data) if r[0].endswith('.json')]
        source_inputs = data.get('inputs', {})
        if isinstance(source_inputs, dict):
            related += [(p, d) for p, d in source_inputs.items() if p.endswith('.json') and isinstance(d, str)]
        elif isinstance(source_inputs, list):
            related += [(r['path'], r['sha256']) for r in source_inputs if isinstance(r, dict)
                        and r.get('path', '').endswith('.json') and r.get('sha256')]
        found = []
        for path, expected in related:
            if path in seen or path in dirty or not (ROOT / path).is_file():
                continue
            raw = (ROOT / path).read_bytes()
            revision = None
            if expected not in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}:
                if not path.startswith('unity/Assets/') or not list(controller_records(json.loads(raw))):
                    continue
                raw, revision = historical_snapshot(path, expected)
                if raw is None:
                    continue
            else:
                read(path)
            decoded = json.loads(raw)
            if path.startswith('assets/reference/'):
                found.extend(snapshot_controllers(path, decoded, seen))
            else:
                seen.add(path)
                found.extend(dict(row, snapshot=dict(path=path, sha256=sha(raw), revision=revision, owner_receipt=name))
                             for row in controller_records(decoded))
        return found

    for path in PROVIDERS:
        receipt = json.loads(read(path))
        assert receipt['manifest'] == source.version and receipt['apk_sha256'] == source.apk_sha256
        for row in receipt['outputs']:
            if not row['path'].endswith('.anim'):
                continue
            origins = row.get('native_inputs', [row])
            for origin in origins:
                native = origin.get('source', {})
                digest = origin.get('object_sha256', origin.get('original_sha256'))
                if native.get('bundle') and native.get('path_id') and digest:
                    providers.setdefault((native['bundle'], str(native['path_id']), digest), []).append(dict(row, receipt=path))
    outputs, pending, bundles = [], [], {}
    targets = [r for r in selection['remaining'] if Path(r['path']).suffix.lower() in ('.controller', '.overridecontroller')]
    targets.sort(key=lambda r: (not any(h['manifest'] == '884_156692' for h in r['historical']), r['path']))
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])

        def original(origin):
            bundle = origin['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id): o for o in apk.objects(bundle)}
            return bundles[bundle][str(origin['path_id'])]

        def current_clip(obj, old_guid):
            origin = apk.provenance(obj)
            key = origin['bundle'], str(obj.path_id), sha(obj.get_raw_data())
            choices = []
            for row in providers.get(key, []):
                path = row['path']
                if path in dirty or path + '.meta' in dirty:
                    continue
                raw, meta = (ROOT / path).read_bytes(), (ROOT / (path + '.meta')).read_bytes()
                if sha(raw) != row['sha256'] or sha(meta) != row.get('meta_sha256'):
                    continue
                guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
                # Retain an authenticated existing binding where possible. A
                # shared fallback uses the complete current native common clip.
                if guid != old_guid and '/CartWindows/Animation/UI/Common/' not in path:
                    continue
                docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
                roots = [(oid, d['AnimationClip']) for oid, d in docs.items() if 'AnimationClip' in d]
                if len(roots) != 1 or len(docs) != 1:
                    continue
                oid, fields = roots[0]
                if fields['m_Legacy'] != 0 or fields['m_Name'] != obj.read().m_Name:
                    continue
                choices.append((guid != old_guid, path, row, guid, oid))
            if not choices:
                raise ValueError('Bind current installed Animator clip: ' + obj.read().m_Name)
            _, path, row, guid, oid = min(choices, key=lambda c: c[:2])
            read(path)
            read(path + '.meta')
            return dict(fileID=oid, guid=guid, type=2), dict(path=path, sha256=row['sha256'],
                meta_sha256=row['meta_sha256'], receipt=row['receipt'], source=origin,
                object_sha256=key[2], name=obj.read().m_Name)

        for target in targets:
            path = target['path']
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Concurrent controller edit'))
                continue
            before, meta = read(path), read(path + '.meta')
            assert sha(before) == target['sha256'], ('Refresh resource selection', path)
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            docs = documents(before.decode('utf-8-sig').replace('\r\n', '\n'))
            roots = [(oid, d['AnimatorController']) for oid, d in docs.items() if 'AnimatorController' in d]
            if len(roots) != 1:
                pending.append(dict(path=path, reason='Migrate override controller separately'))
                continue
            root, body = roots[0]
            candidates = []
            for historical in target['historical']:
                name = historical['receipt']
                if name in dirty:
                    continue
                if name not in history:
                    data = json.loads(read(name))
                    history[name] = data, list(controller_records(data)) + snapshot_controllers(name, data)
                data, native = history[name]
                recorded = [r for r in records(data) if r[0] == path and r[1] in {sha(before), sha(before.replace(b'\r\n', b'\n'))}]
                if not recorded:
                    continue
                preferred = [r for r in native if r['record'].get('guid') == guid]
                preferred = preferred or [r for r in native if any(isinstance(p, str) and Path(p).name == Path(path).name for p in r['paths'])]
                if not preferred:
                    for row in native:
                        try:
                            candidate_object = original(row['record']['source'])
                            if candidate_object.type.name == 'AnimatorController' and candidate_object.read_typetree().get('m_Name') == body['m_Name']:
                                preferred.append(row)
                        except (KeyError, FileNotFoundError):
                            continue
                for row in preferred:
                    candidates.append(dict(row, receipt=name, installed_output_pointers=[r[3] for r in recorded]))
            unique = {(r['record']['source']['bundle'], str(r['record']['source']['path_id']), r['sha256']): r for r in candidates}
            if len(unique) != 1:
                pending.append(dict(path=path, reason='Recover unique historical controller projection', candidate_count=len(unique)))
                continue
            candidate, = unique.values()
            try:
                obj = original(candidate['record']['source'])
                assert obj.type.name == 'AnimatorController', 'Current object type changed'
                assert sha(obj.get_raw_data()) == candidate['sha256'], 'Complete current controller data changed'
                binding = SimpleNamespace(recovery=SimpleNamespace(fields=lambda value: value.read_typetree(check_read=True)), objects={})
                subassets = verify_controller(binding, obj, docs, root)
                expected = copy.deepcopy(docs)
                aliases, dependencies = {}, []
                for old_guid, clip in binding.objects.items():
                    replacement, proof = current_clip(clip, old_guid)
                    aliases[old_guid] = replacement
                    dependencies.append(dict(proof, previous_guid=old_guid, current_pointer=replacement))
                referenced = {identity(pointer(value, obj)) for value in pointers(obj.read_typetree(check_read=True))}
                assert referenced == {identity(clip) for clip in binding.objects.values()}, 'Unsupported controller dependency'
                for value in expected.values():
                    if 'AnimatorState' in value and value['AnimatorState'].get('m_Motion', {}).get('guid'):
                        value['AnimatorState']['m_Motion'] = aliases[value['AnimatorState']['m_Motion']['guid']]
                pattern = rb'm_Motion: \{fileID: -?\d+, guid: ([a-f0-9]{32}), type: \d+\}'

                def replace(match):
                    ptr = aliases[match[1].decode()]
                    return ('m_Motion: {fileID: ' + str(ptr['fileID']) + ', guid: ' + ptr['guid'] + ', type: 2}').encode()

                updated = re.sub(pattern, replace, before)
                assert documents(updated.decode('utf-8-sig').replace('\r\n', '\n')) == expected
                staged = work / 'staged' / path
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(updated)
                outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(updated), meta_sha256=sha(meta), guid=guid,
                    source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                    historical_receipt=candidate['receipt'], historical_object_pointer=candidate['pointer'],
                    historical_snapshot=candidate.get('snapshot'),
                    historical_installed_output_pointers=candidate['installed_output_pointers'],
                    serialized_version=body['serializedVersion'], format_change=False,
                    native_subassets=subassets, motion_bindings=dependencies,
                    changed_motion_guids=[g for g, ptr in aliases.items() if g != ptr['guid']]))
                inputs.pop(path)
                print('Staged current controller:', path, flush=True)
            except (AssertionError, ValueError, KeyError) as error:
                pending.append(dict(path=path, reason=str(error)))
                print('Pending controller:', path, str(error), flush=True)
    for path in ('official-source.json', 'scripts/current_native_apk.py', 'scripts/home_bottom_bar_animator_binding.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/bind_current_materials.py',
                 'scripts/bind_current_remaining_animation_inputs.py',
                 'scripts/inventory_resource_source_versions.py', 'scripts/refresh_current_home_tip_source_objects.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        selection_sha256=sha(selection_raw), outputs=outputs, pending=pending,
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())),
        operation='Refresh only installed historical flat UI controllers whose complete current native controller bytes match their authenticated historical input. Verify states, parameters, ordered transitions, conditions, default/entry/exit branches and all motion identities against current native constants. Retain all installed serialized fields and object IDs; change only external motion pointers to authenticated already installed current non-legacy clips. Preserve importer/GUID bytes. No unused animation conversion or same-format runtime validation.')
    (work / 'remaining-ui-controller-plan.json').write_bytes(encode(result))
    print('Current controller outputs:', len(outputs), 'pending:', len(pending), flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    proof = json.loads((work / 'remaining-ui-controller-plan.json').read_bytes())
    source = OfficialSource()
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    assert proof['generator']['sha256'] == sha(Path(__file__).read_bytes())
    assert not (ROOT / RECEIPT).exists() and proof['outputs']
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
    print('Installed current UI controller bindings:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection', type=Path)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    if args.install:
        install(args.work.resolve())
    else:
        stage(args.work.resolve(), args.selection.resolve())
