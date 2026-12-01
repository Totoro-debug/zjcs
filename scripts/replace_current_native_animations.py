"""Replace existing, self-contained AnimationClips from the selected native export."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from replace_current_native_images import serialization_format
from validation_workspace import validation_root


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def candidates(value):
    if isinstance(value, dict):
        native = value.get('native', {})
        if not native:
            native = value.get('native_source', value.get('native_path', {}))
        if isinstance(native, str):
            native = dict(path=native)
        if isinstance(native, dict) and native.get('path', '').endswith('.anim'):
            outputs = value.get('outputs', [])
            if isinstance(outputs, dict):
                outputs = [dict(path=path, sha256=digest) for path, digest in outputs.items()]
            for output in outputs:
                if isinstance(output, dict) and output.get('path', '').endswith('.anim'):
                    yield dict(value, native=native), output
        for child in value.values():
            if isinstance(child, (dict, list)):
                yield from candidates(child)
    elif isinstance(value, list):
        for child in value:
            yield from candidates(child)


def replace(receipts, work, destination, cache, *, only_paths=None):
    work = work.resolve()
    if work == validation_root() or not work.is_relative_to(validation_root()):
        raise ValueError('Use an isolated validation directory')
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    cache = cache.resolve()
    if not cache.is_relative_to(source.prepared_path.resolve()):
        raise ValueError('Use a selected current native export cache')
    input_path = cache / 'source-manifest.json'
    export_path = cache / 'native-export-source-manifest.json'
    input_raw, export_raw = input_path.read_bytes(), export_path.read_bytes()
    inputs, exported = json.loads(input_raw), json.loads(export_raw)
    if (inputs['manifest'] != source.version or inputs['apk_sha256'] != source.apk_sha256
            or exported['manifest'] != source.version or not exported['completed']
            or exported['input_manifest_sha256'] != sha(input_raw)):
        raise ValueError('Native export differs from the selected source')
    checked = {r['path']: r['sha256'] for r in exported['outputs']}
    export = cache / 'native-export'
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode('utf8').split('\0'))
    proof_inputs = {input_path.relative_to(ROOT).as_posix(): sha(input_raw),
                    export_path.relative_to(ROOT).as_posix(): sha(export_raw)}
    plans, pending, bundles = {}, [], {}
    with Apk.current() as apk:
        for receipt in receipts:
            raw = receipt.read_bytes()
            proof_inputs[receipt.relative_to(ROOT).as_posix()] = sha(raw)
            for previous, output in candidates(json.loads(raw)):
                name = output['path']
                if only_paths is not None and name not in only_paths:
                    continue
                path = ROOT / name
                if not name.startswith('unity/Assets/') or not path.is_file():
                    continue
                if name in plans:
                    continue
                reason = None
                if name in dirty or name + '.meta' in dirty:
                    reason = 'Concurrent modifications'
                old = path.read_bytes()
                if sha(old) != output['sha256']:
                    reason = 'Installed animation differs from its historical receipt'
                relative = 'ExportedProject/Assets/' + previous['native']['path'].split('/ExportedProject/Assets/', 1)[1]
                current = export / relative
                if relative not in checked or not current.is_file():
                    reason = 'Current native animation requires recovery'
                if reason:
                    pending.append(dict(path=name, reason=reason))
                    continue
                payload = current.read_bytes()
                if sha(payload) != checked[relative]:
                    raise ValueError('Native animation cache changed: ' + relative)
                old_docs, new_docs = documents(old.decode('utf8').replace('\r\n', '\n')), documents(payload.decode('utf8').replace('\r\n', '\n'))
                if len(old_docs) != 1 or len(new_docs) != 1:
                    raise ValueError('Expected one AnimationClip: ' + name)
                old_id, old_doc = next(iter(old_docs.items()))
                new_id, new_doc = next(iter(new_docs.items()))
                before, after = old_doc['AnimationClip'], new_doc['AnimationClip']
                if before['m_Name'] != after['m_Name']:
                    reason = 'Current animation name differs'
                elif before['m_Legacy'] != after['m_Legacy']:
                    reason = 'Legacy consumer binding requires module adaptation'
                elif before['serializedVersion'] != after['serializedVersion']:
                    reason = 'Serialization version changed; module validation required'
                elif set(re.findall(rb'guid: ([a-f0-9]{32})', payload)) - {b'0' * 32}:
                    reason = 'External animation references require module binding'
                payload = payload.replace(b'--- !u!74 &' + str(new_id).encode(), b'--- !u!74 &' + str(old_id).encode(), 1)
                if serialization_format(old) != serialization_format(payload):
                    reason = 'Serialization layout changed; module validation required'
                if reason:
                    pending.append(dict(path=name, reason=reason))
                    continue
                original = previous.get('original', previous.get('source', {}))
                bundle = original.get('bundle')
                if not bundle:
                    pending.append(dict(path=name, reason='Original animation bundle requires recovery'))
                    continue
                if bundle not in bundles:
                    by_name = {}
                    seen = set()
                    def add_clip(clip):
                        key = (clip.assets_file.name, clip.path_id)
                        if key not in seen:
                            seen.add(key)
                            value = clip.read()
                            by_name.setdefault(value.m_Name, []).append((clip, value))
                    def add_controller(controller):
                        if controller.type.name == 'AnimatorOverrideController':
                            controller = controller.read().m_Controller.deref()
                        if controller.type.name == 'AnimatorController':
                            for pointer in controller.read().m_AnimationClips:
                                if pointer:
                                    add_clip(pointer.deref())
                    for obj in apk.objects(bundle):
                        if obj.type.name == 'AnimationClip':
                            add_clip(obj)
                        elif obj.type.name == 'AnimatorController':
                            add_controller(obj)
                        elif obj.type.name == 'Animator':
                            controller = obj.read().m_Controller
                            if controller:
                                add_controller(controller.deref())
                    bundles[bundle] = by_name
                matches = bundles[bundle].get(after['m_Name'], [])
                identified = [(obj, value) for obj, value in matches
                              if str(obj.path_id) == str(original.get('path_id'))]
                if len(identified) == 1:
                    matches = identified
                if len(matches) != 1:
                    pending.append(dict(path=name, reason='Current original animation identity is ambiguous or absent'))
                    continue
                obj, value = matches[0]
                settings = after['m_AnimationClipSettings']
                if (bool(after['m_Legacy']) != bool(value.m_Legacy)
                        or after['m_SampleRate'] != value.m_SampleRate
                        or abs(settings['m_StartTime'] - value.m_MuscleClip.m_StartTime) > 1e-6
                        or abs(settings['m_StopTime'] - value.m_MuscleClip.m_StopTime) > 1e-6
                        or bool(settings['m_LoopTime']) != bool(value.m_MuscleClip.m_LoopTime)):
                    raise ValueError('Native animation settings differ from the official object: ' + name)
                if b'\r\n' in old:
                    payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
                staged = work / 'staged' / name
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(payload)
                plans[name] = dict(path=name, previous_sha256=sha(old), sha256=sha(payload),
                    meta_sha256=sha(Path(str(path) + '.meta').read_bytes()),
                    native=dict(path=current.relative_to(ROOT).as_posix(), sha256=checked[relative]),
                    source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                    name=after['m_Name'], loop=bool(settings['m_LoopTime']),
                    duration=settings['m_StopTime'] - settings['m_StartTime'],
                    historical_receipt=receipt.relative_to(ROOT).as_posix())
                if len(plans) % 128 == 0:
                    print('Staged existing native animations:', len(plans), flush=True)
    for name, digest in proof_inputs.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Source receipt changed during staging: ' + name)
    for name, row in plans.items():
        path = ROOT / name
        if (sha(path.read_bytes()) != row['previous_sha256']
                or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']
                or sha((work / 'staged' / name).read_bytes()) != row['sha256']):
            raise ValueError('Animation changed during staging: ' + name)
    for name, row in plans.items():
        if row['previous_sha256'] != row['sha256']:
            path = ROOT / name
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes((work / 'staged' / name).read_bytes())
            temporary.replace(path)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256,
                  generator_sha256=sha(Path(__file__).read_bytes()), inputs=proof_inputs,
                  replacement_policy='Existing self-contained AnimationClips only; retain GUID, local object ID, serialization version, field layout and consumer mode. Same-format direct replacement without runtime validation.',
                  outputs=list(plans.values()), pending=pending)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed:', len(plans), 'changed:', sum(r['previous_sha256'] != r['sha256'] for r in plans.values()), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, action='append', required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--activate', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--only-paths', type=Path, help='JSON array of existing repository-relative paths')
    args = parser.parse_args()
    selected = None
    if args.only_paths:
        selected = json.loads(args.only_paths.read_bytes())
        if not isinstance(selected, list) or not all(isinstance(path, str) for path in selected):
            parser.error('--only-paths must contain a JSON array of paths')
        selected = set(selected)
    replace([p.resolve() for p in args.receipt], args.work, args.activate, args.cache, only_paths=selected)
