"""Replace existing Animator assets with current native graphs and installed GUIDs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents
from current_conversion_state import verify_transition
from validation_workspace import validation_root

GUID = re.compile(rb'guid: ([a-f0-9]{32})')
BUILTINS = {b'0' * 32, b'0000000000000000e000000000000000', b'0000000000000000f000000000000000'}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def asset_records(document):
    if 'assets' not in document and 'source_extraction' in document:
        extraction = document['source_extraction']
        for relative, native in extraction['nativeAnimatorSources'].items():
            target = 'unity/Assets/Official/Combat/NativeMonsters/animators/' + relative.removeprefix('ExportedProject/Assets/')
            if target not in document['outputs']:
                continue
            original = extraction['sources'][native['original']]
            yield dict(relative=relative, target=target, expected=document['outputs'][target],
                       meta_expected=document['outputs'].get(target + '.meta'), native_expected=native['sha256'],
                       original=dict(original['source'], sha256=original['payload_sha256']))
        return
    for row in document['assets']:
        native = row.get('native_source', row.get('native', {}))
        if isinstance(native, dict):
            native = native.get('path', '')
        if '/ExportedProject/Assets/' not in native:
            continue
        outputs = row.get('outputs', {})
        if isinstance(outputs, list):
            outputs = {r['path']: r['sha256'] for r in outputs}
        for name, digest in outputs.items():
            if name.startswith('unity/Assets/') and not name.endswith('.meta'):
                yield dict(row, relative='ExportedProject/Assets/' + native.split('/ExportedProject/Assets/', 1)[1],
                           target=name, expected=digest, meta_expected=outputs.get(name + '.meta'),
                           native_expected=row.get('native_sha256', row.get('native', {}).get('sha256') if isinstance(row.get('native'), dict) else None))


def layout(raw):
    result = {}
    def shape(value):
        if isinstance(value, dict):
            if 'fileID' in value and set(value) <= {'fileID', 'guid', 'type'}:
                return 'PPtr'
            return {key: child if key == 'serializedVersion' else shape(child) for key, child in value.items()}
        return 'array' if isinstance(value, list) else 'scalar'
    for value in documents(raw.decode('utf8').replace('\r\n', '\n')).values():
        kind, fields = next(iter(value.items()))
        current = shape(fields)
        result.setdefault(kind, set()).add(json.dumps(current, sort_keys=True))
    return result


def replace(receipt, caches, work, destination, *, include_clips=False):
    work = work.resolve()
    if work == validation_root() or not work.is_relative_to(validation_root()):
        raise ValueError('Use an isolated validation directory')
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    old_raw = receipt.read_bytes()
    assets = list(asset_records(json.loads(old_raw)))
    inputs = {receipt.relative_to(ROOT).as_posix(): sha(old_raw)}
    exports = []
    for cache in caches:
        cache = cache.resolve()
        if not cache.is_relative_to(source.prepared_path.resolve()):
            raise ValueError('Use a selected current native conversion cache')
        paths = [cache / n for n in ('source-manifest.json', 'native-export-source-manifest.json')]
        raw = [p.read_bytes() for p in paths]
        manifest, exported = [json.loads(r) for r in raw]
        if (manifest['manifest'] != source.version or manifest['apk_sha256'] != source.apk_sha256
                or exported['manifest'] != source.version or not exported['completed']
                or exported['input_manifest_sha256'] != sha(raw[0])):
            raise ValueError('Selected Animator export differs from the current source')
        inputs.update({p.relative_to(ROOT).as_posix(): sha(r) for p, r in zip(paths, raw)})
        checked = {r['path']: r['sha256'] for r in exported['outputs']}
        exports.append((cache / 'native-export', checked))
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode('utf8').split('\0'))
    mappings, snapshots = {}, {}
    for index, (export, checked) in enumerate(exports):
        mapping = {}
        for row in assets:
            path = ROOT / row['target']
            relative = row['relative']
            if not path.is_file() or relative not in checked or relative + '.meta' not in checked:
                continue
            if relative.startswith('ExportedProject/Assets/AnimationClip/') and checked[relative] != row.get('native_expected'):
                continue  # Generated collision suffixes are not stable source identities.
            meta = Path(str(path) + '.meta')
            original_meta = (export / (relative + '.meta')).read_bytes()
            installed_meta = meta.read_bytes()
            if sha(original_meta) != checked[relative + '.meta']:
                raise ValueError('Current exported metadata changed: ' + relative)
            if row['meta_expected'] and sha(installed_meta) != row['meta_expected']:
                raise ValueError('Installed Animator metadata changed: ' + str(meta))
            source_guid, = GUID.findall(original_meta)
            target_guid, = GUID.findall(installed_meta)
            if source_guid in mapping and mapping[source_guid] != target_guid:
                raise ValueError('Ambiguous installed GUID for current Animator dependency')
            mapping[source_guid] = target_guid
            snapshots[meta.relative_to(ROOT).as_posix()] = sha(installed_meta)
        mappings[index] = mapping
    plans, pending, original_bundles = [], [], {}
    with Apk.current() as apk:
        for row in assets:
            name = row['target']
            suffixes = ('.controller', '.overrideController', '.anim') if include_clips else ('.controller', '.overrideController')
            if not name.endswith(suffixes) or not (ROOT / name).is_file():
                continue
            if name in dirty or name + '.meta' in dirty:
                pending.append(dict(path=name, reason='Concurrent modifications'))
                continue
            path = ROOT / name
            old = path.read_bytes()
            if sha(old) != row['expected']:
                try:
                    verify_transition(name, row['expected'], sha(old))
                except ValueError:
                    pending.append(dict(path=name, reason='Installed controller requires source recovery'))
                    continue
            choices = [(i, export, checked) for i, (export, checked) in enumerate(exports) if row['relative'] in checked]
            if not choices:
                pending.append(dict(path=name, reason='Current native controller requires recovery'))
                continue
            index, export, checked = choices[0]
            native = export / row['relative']
            raw = native.read_bytes()
            if sha(raw) != checked[row['relative']]:
                raise ValueError('Current native controller payload changed: ' + row['relative'])
            if row['relative'].startswith('ExportedProject/Assets/AnimationClip/') and sha(raw) != row.get('native_expected'):
                pending.append(dict(path=name, reason='Generated clip path requires current identity mapping'))
                continue
            unresolved = set(GUID.findall(raw)) - BUILTINS - mappings[index].keys()
            if unresolved:
                pending.append(dict(path=name, reason='Current controller dependencies require binding',
                                    guids=sorted(g.decode() for g in unresolved)))
                continue
            payload = GUID.sub(lambda m: b'guid: ' + mappings[index].get(m[1], m[1]), raw)
            if layout(old) != layout(payload):
                pending.append(dict(path=name, reason='Controller serialization layout changed; module validation required'))
                continue
            kind = 'AnimationClip' if name.endswith('.anim') else 'AnimatorOverrideController' if name.endswith('.overrideController') else 'AnimatorController'
            old_docs = documents(old.decode('utf8').replace('\r\n', '\n'))
            current_docs = documents(payload.decode('utf8').replace('\r\n', '\n'))
            old_root, = [i for i, d in old_docs.items() if kind in d]
            current_root, = [i for i, d in current_docs.items() if kind in d]
            fields = current_docs[current_root][kind]
            if kind == 'AnimationClip' and fields['m_Legacy'] != old_docs[old_root][kind]['m_Legacy']:
                pending.append(dict(path=name, reason='Animation consumer mode requires adaptation'))
                continue
            if old_root != current_root or fields['m_Name'] != old_docs[old_root][kind]['m_Name']:
                pending.append(dict(path=name, reason='Controller root identity requires adaptation'))
                continue
            original = row['original']
            bundle = original['bundle']
            if bundle not in original_bundles:
                original_bundles[bundle] = [o for o in apk.objects(bundle) if o.type.name in ('AnimatorController', 'AnimatorOverrideController', 'AnimationClip')]
            matches = [o for o in original_bundles[bundle] if str(o.path_id) == str(original['path_id']) and o.type.name == kind]
            if len(matches) != 1:
                pending.append(dict(path=name, reason='Current official controller identity requires recovery'))
                continue
            obj = matches[0]
            if obj.read().m_Name != fields['m_Name']:
                raise ValueError('Current official controller name differs from its native graph')
            if b'\r\n' in old:
                payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            staged = work / 'staged' / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            plans.append(dict(path=name, previous_sha256=sha(old), sha256=sha(payload),
                meta_sha256=sha(Path(str(path) + '.meta').read_bytes()),
                native=dict(path=native.relative_to(ROOT).as_posix(), sha256=checked[row['relative']]),
                source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                mapped_guids={g.decode(): mappings[index][g].decode() for g in GUID.findall(raw) if g not in BUILTINS}))
    for name, digest in dict(inputs, **snapshots).items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Animator input or installed dependency changed: ' + name)
    for row in plans:
        path = ROOT / row['path']
        if sha(path.read_bytes()) != row['previous_sha256'] or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']:
            raise ValueError('Controller changed during staging: ' + row['path'])
    for row in plans:
        if row['previous_sha256'] != row['sha256']:
            path = ROOT / row['path']
            raw = (work / 'staged' / row['path']).read_bytes()
            if sha(raw) != row['sha256']:
                raise ValueError('Staged controller changed')
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes(raw)
            temporary.replace(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, dependency_metadata=snapshots,
        outputs=plans, pending=pending,
        replacement_policy='Existing AnimatorController/AnimatorOverrideController and explicitly selected companion AnimationClip assets only. Preserve installed GUIDs, root IDs, serialized class layouts, versions and clip consumer modes; remap complete current dependency references to existing installed assets. Same-format direct replacement without runtime validation.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed current controllers:', len(plans), 'changed:', sum(r['previous_sha256'] != r['sha256'] for r in plans), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, required=True)
    parser.add_argument('--cache', type=Path, action='append', required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--activate', type=Path, required=True)
    parser.add_argument('--include-clips', action='store_true', help='Also replace the receipt\'s existing companion clips')
    args = parser.parse_args()
    replace(args.receipt.resolve(), args.cache, args.work, args.activate, include_clips=args.include_clips)
