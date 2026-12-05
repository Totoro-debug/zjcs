"""Recover installed flat UI graphs and bind their existing current animation assets."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
from types import SimpleNamespace

from bind_current_materials import pointers
from current_native_apk import CurrentNativeApk
from home_bottom_bar_animator_binding import verify_controller
from official_source import ROOT, OfficialSource
from prepare_current_partner_native import documents, identity, pointer
from refresh_current_home_tip_source_objects import encode, sha
from refresh_current_remaining_ui_controllers import PROVIDERS
from replace_current_native_images import serialization_format


RECEIPT = 'assets/reference/current-recovered-flat-ui-controllers-source-manifest.json'
EXTRA_PROVIDER = 'assets/reference/dungeon-ui/current-legacy-common-button-source-manifest.json'


def stage(work):
    source = OfficialSource()
    guide = json.loads((work / 'preflight.json').read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z', 'unity/Assets'], cwd=ROOT).decode().split('\0'))
    inputs, providers, outputs = {}, {}, []

    def read(path):
        if path in dirty:
            raise ValueError('Concurrent controller input edit: ' + path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    for path in PROVIDERS + (EXTRA_PROVIDER,):
        receipt = json.loads(read(path))
        if (receipt['manifest'], receipt['apk_sha256']) != (source.version, source.apk_sha256):
            raise ValueError('Animation provider belongs to another selected source')
        for index, row in enumerate(receipt['outputs']):
            if not row['path'].endswith('.anim'):
                continue
            for origin in row.get('native_inputs', [row]):
                native = origin.get('source', {})
                digest = origin.get('object_sha256', origin.get('original_sha256'))
                if native.get('bundle') and native.get('path_id') and digest:
                    providers.setdefault((native['bundle'], str(native['path_id']), digest), []).append(
                        dict(row=row, receipt=path, pointer='/outputs/' + str(index)))
    targets = [r for r in guide if len(r['matches']) == 1
               and all(d['providers'] for d in r['matches'][0]['dependencies'])]
    if not targets:
        raise ValueError('No recovered graph has all current animation dependencies')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for target in targets:
            path = target['path']
            if path not in tracked or path + '.meta' not in tracked or path + '.meta' in dirty:
                raise ValueError('Controller must be an existing clean tracked asset')
            before, meta = read(path), read(path + '.meta')
            docs = documents(before.decode('utf-8-sig').replace('\r\n', '\n'))
            root, = [key for key, value in docs.items() if 'AnimatorController' in value]
            origin = target['matches'][0]['source']
            obj, = [o for o in apk.objects(origin['bundle']) if str(o.path_id) == origin['path_id']]
            if apk.provenance(obj) != origin or obj.type.name != 'AnimatorController':
                raise ValueError('Recovered native controller source changed')
            binding = SimpleNamespace(recovery=SimpleNamespace(
                fields=lambda value: value.read_typetree(check_read=True)), objects={})
            subassets = verify_controller(binding, obj, docs, root)
            aliases, dependencies = {}, []
            for old_guid, clip in binding.objects.items():
                native, digest = apk.provenance(clip), sha(clip.get_raw_data())
                choices = []
                for provider in providers.get((native['bundle'], str(clip.path_id), digest), []):
                    row = provider['row']
                    name = row['path']
                    if name in dirty or name + '.meta' in dirty or name not in tracked:
                        continue
                    raw, metadata = read(name), read(name + '.meta')
                    if sha(raw) != row['sha256'] or sha(metadata) != row.get('meta_sha256'):
                        continue
                    parsed = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
                    roots = [(key, v['AnimationClip']) for key, v in parsed.items() if 'AnimationClip' in v]
                    if len(parsed) != 1 or len(roots) != 1:
                        continue
                    clip_id, fields = roots[0]
                    if fields['m_Name'] != clip.read().m_Name or fields['m_Legacy'] != 0:
                        continue
                    guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode()
                    choices.append((guid != old_guid, name, guid, clip_id, provider))
                if not choices:
                    raise ValueError('Bind existing current clip: ' + clip.read().m_Name)
                _, name, guid, clip_id, provider = min(choices, key=lambda c: c[:2])
                aliases[old_guid] = dict(fileID=clip_id, guid=guid, type=2)
                dependencies.append(dict(path=name, sha256=provider['row']['sha256'],
                                         meta_sha256=provider['row']['meta_sha256'],
                                         receipt=provider['receipt'], pointer=provider['pointer'],
                                         source=native, object_sha256=digest, previous_guid=old_guid,
                                         current_pointer=aliases[old_guid]))
            refs = {identity(pointer(p, obj)) for p in pointers(obj.read_typetree(check_read=True))}
            if refs != {identity(clip) for clip in binding.objects.values()}:
                raise ValueError('Additional controller dependency requires migration')
            expected = deepcopy(docs)
            for document in expected.values():
                state = document.get('AnimatorState', {})
                if state.get('m_Motion', {}).get('guid'):
                    state['m_Motion'] = aliases[state['m_Motion']['guid']]

            def replace(match):
                p = aliases[match[1].decode()]
                return ('m_Motion: {fileID: ' + str(p['fileID']) + ', guid: ' + p['guid'] + ', type: 2}').encode()

            payload = re.sub(rb'm_Motion: \{fileID: -?\d+, guid: ([a-f0-9]{32}), type: \d+\}', replace, before)
            if documents(payload.decode('utf-8-sig').replace('\r\n', '\n')) != expected:
                raise ValueError('Controller projection contains additional changes')
            if serialization_format(before) != serialization_format(payload):
                raise ValueError('Changed controller format requires validation')
            staged = work / 'staged' / path
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            inputs.pop(path)
            outputs.append(dict(path=path, sha256=sha(payload), previous_sha256=sha(before),
                                meta_sha256=sha(meta), source=apk.provenance(obj),
                                object_sha256=sha(obj.get_raw_data()), native_subassets=subassets,
                                motion_bindings=dependencies, format_change=False))
    for name in ('scripts/refresh_current_recovered_ui_controllers.py',
                 'scripts/home_bottom_bar_animator_binding.py', 'scripts/current_native_apk.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/replace_current_native_images.py'):
        read(name)
    for name, digest in inputs.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Controller preparation input changed')
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
                 inputs=inputs, outputs=outputs,
                 operation='Recover complete current native flat UI graphs; retain all states, parameters, ordered transitions, conditions and local object IDs. Bind actual native motions to authenticated already installed current clips. Preserve controller formats, GUIDs and importer bytes. No additional animation conversion or same-format runtime validation.')
    (work / 'recovered-controller-plan.json').write_bytes(encode(proof))
    print('Staged recovered current UI controllers:', len(outputs), flush=True)


def install(work):
    proof = json.loads((work / 'recovered-controller-plan.json').read_bytes())
    source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Staged controller source differs')
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for path, digest in proof['inputs'].items():
        if path in dirty or sha((ROOT / path).read_bytes()) != digest:
            raise ValueError('Controller input changed before installation: ' + path)
    for row in proof['outputs']:
        path = row['path']
        if path in dirty or path + '.meta' in dirty:
            raise ValueError('Concurrent controller edit')
        if sha((ROOT / path).read_bytes()) != row['previous_sha256'] or sha(
                (ROOT / (path + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Installed controller changed')
        if sha((work / 'staged' / path).read_bytes()) != row['sha256']:
            raise ValueError('Staged controller changed')
    for row in proof['outputs']:
        (ROOT / row['path']).write_bytes((work / 'staged' / row['path']).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed recovered current UI controllers:', len(proof['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    work = args.work.resolve()
    if work.parent != ROOT / 'output/validation' or Path(json.loads(
            (work / '.zjcs-validation.json').read_bytes())['repository']).resolve() != ROOT:
        raise ValueError('Use an owned isolated validation directory')
    if (ROOT / RECEIPT).exists():
        raise FileExistsError(RECEIPT)
    (install if args.install else stage)(work)
