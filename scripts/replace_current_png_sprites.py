"""Replace only existing PNG extracts using their recorded official image identities."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from PIL import Image
from validation_workspace import validation_root


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def output_records(value):
    if isinstance(value, dict):
        if isinstance(value.get('path'), str) and value['path'].startswith('unity/Assets/') and value['path'].endswith('.png') and 'sha256' in value:
            yield value['path'], value['sha256']
        for key, child in value.items():
            if key.startswith('unity/Assets/') and key.endswith('.png') and isinstance(child, str) and len(child) == 64:
                yield key, child
            elif isinstance(child, (dict, list)):
                yield from output_records(child)
    elif isinstance(value, list):
        for child in value:
            yield from output_records(child)


def sprite_records(value, label=''):
    if isinstance(value, dict):
        if (value.get('bundle') and 'path_id' in value and value.get('unity_path', '').endswith('.png')
                and value.get('path', '').startswith('Assets/Image/')):
            # Early profession catalogs store the output beside the asset GUID
            # and original address, rather than nesting a source/output pair.
            yield value['unity_path'], dict(source=value, name=Path(value['path']).stem,
                sha256=value['png_sha256'], original_geometry=dict(ppu=value['pixels_per_unit'],
                    pivot=value['pivot'], border=value['border']))
        if value.get('bundle') and 'path_id' in value and label.endswith('.png'):
            yield label, dict(source=value, sha256=value.get('sha256'))
        source = value.get('source', {})
        if isinstance(source, dict) and source.get('bundle') and 'path_id' in source:
            output = value.get('output', value.get('path', label))
            if isinstance(output, dict):
                output = output.get('path', '')
            if isinstance(output, str) and output.endswith('.png'):
                yield output, value
            elif isinstance(value.get('iconId'), int):
                # The portrait generator records the official icon identity
                # separately from its G_<IconId>.png installed output.
                name = 'G_' + str(value['iconId'])
                yield name + '.png', dict(value, name=name)
        for key, child in value.items():
            if isinstance(child, (dict, list)):
                yield from sprite_records(child, key)
    elif isinstance(value, list):
        for child in value:
            yield from sprite_records(child, label)


def replace(work, destination, selected, *, accept_committed_inputs=False, current_union=False, receipt_paths=None):
    work = work.resolve()
    if work == validation_root() or not work.is_relative_to(validation_root()):
        raise ValueError('Use an isolated validation directory')
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    names = subprocess.check_output(['rg', '--files', 'assets/reference', 'unity/Assets/Official', '-g', '*source-manifest.json'], cwd=ROOT).decode('utf8').splitlines()
    if receipt_paths is not None:
        allowed = {p.resolve().relative_to(ROOT).as_posix() for p in receipt_paths}
        names = [name for name in names if Path(name).as_posix() in allowed]
        if {Path(name).as_posix() for name in names} != allowed:
            raise ValueError('Selected source receipt is absent')
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode('utf8').split('\0'))
    documents, known = {}, {}
    for name in names:
        path = ROOT / name
        if path.relative_to(ROOT).as_posix() in dirty:
            continue
        raw = path.read_bytes()
        try:
            document = json.loads(raw)
        except (ValueError, UnicodeDecodeError):
            continue
        if document.get('manifest') in (None, source.version):
            continue
        documents[path.relative_to(ROOT).as_posix()] = (sha(raw), document)
        for target, digest in output_records(document.get('outputs', {})):
            if target in selected:
                known.setdefault(target, set()).add(digest)
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z', '--', 'unity/Assets'], cwd=ROOT).decode('utf8').split('\0')) if accept_committed_inputs else set()
    plans, inputs, pending, bundles, images = {}, {}, [], {}, {}
    if current_union:
        from current_native_apk import CurrentNativeApk
        reader = CurrentNativeApk(source.prepared_path / 'native-conversion', source.version)
    else:
        reader = Apk.current()
    with reader as apk:
        if current_union:
            identity = apk.native_union_identity
            inputs[identity['path']] = identity['sha256']
        for receipt, (digest, document) in documents.items():
            local = dict(output_records(document.get('outputs', {})))
            for suffix, row in sprite_records(document):
                suffix = suffix.replace('\\', '/').removeprefix('res://')
                if suffix.startswith('unity/Assets/'):
                    matches = [suffix] if suffix in selected else []
                else:
                    leaf = Path(suffix).name
                    matches = [name for name in local if name in selected and name.endswith('/' + leaf)]
                    if not matches:
                        matches = [name for name in known if name.endswith('/' + suffix)]
                    if not matches and receipt.startswith('unity/Assets/'):
                        # Early map tables retain the Godot URI while placing
                        # the extracted PNG in their own Unity Sprites folder.
                        local_target = (Path(receipt).parent / 'Sprites' / leaf).as_posix()
                        if local_target in selected:
                            matches = [local_target]
                if len(matches) != 1:
                    continue
                name = matches[0]
                if name in plans or name in dirty or name + '.meta' in dirty:
                    continue
                path = ROOT / name
                if not path.is_file() or not Path(str(path) + '.meta').is_file():
                    continue
                old = path.read_bytes()
                expected = local.get(name, row.get('output_sha256', row.get('sha256')))
                if not expected and len(known.get(name, [])) == 1:
                    expected = next(iter(known[name]))
                if sha(old) != expected and not (accept_committed_inputs and name in tracked):
                    pending.append(dict(path=name, reason='Installed PNG differs from its historical sprite receipt'))
                    continue
                original = row['source']
                bundle, number = original['bundle'], str(original['path_id'])
                if bundle not in apk.index:
                    pending.append(dict(path=name, reason='Current image bundle identity requires recovery'))
                    continue
                if bundle not in bundles:
                    bundles[bundle] = {str(obj.path_id): obj for obj in apk.objects(bundle)}
                obj = bundles[bundle].get(number)
                if obj is None or obj.type.name not in ('Sprite', 'Texture2D'):
                    pending.append(dict(path=name, reason='Current original image identity requires recovery'))
                    continue
                value = obj.read()
                if row.get('name') and row['name'] != value.m_Name:
                    pending.append(dict(path=name, reason='Current Sprite name differs from its historical identity'))
                    continue
                if row.get('original_geometry'):
                    if obj.type.name != 'Sprite':
                        pending.append(dict(path=name, reason='The original Sprite identity requires recovery'))
                        continue
                    geometry = dict(ppu=value.m_PixelsToUnits,
                        pivot={k: getattr(value.m_Pivot, k) for k in ('x', 'y')},
                        border={k: getattr(value.m_Border, k) for k in ('x', 'y', 'z', 'w')})
                    if geometry != row['original_geometry']:
                        pending.append(dict(path=name, reason='Sprite geometry requires its existing module bindings to be updated',
                            previous_geometry=row['original_geometry'], current_geometry=geometry))
                        continue
                with Image.open(io.BytesIO(old)) as previous:
                    size, mode = previous.size, previous.mode
                    old_pixels = previous.tobytes()
                key = (bundle, number, mode)
                if key not in images:
                    image = value.image
                    if mode not in ('RGB', 'RGBA') or (mode == 'RGB' and image.convert('RGBA').getchannel('A').getextrema() != (255, 255)):
                        images[key] = None
                    else:
                        image = image.convert(mode)
                        stream = io.BytesIO()
                        image.save(stream, format='PNG')
                        images[key] = (image.size, image.tobytes(), stream.getvalue())
                converted = images[key]
                if converted is None or converted[0] != size:
                    pending.append(dict(path=name, reason='PNG dimensions or channel layout require module adaptation'))
                    continue
                payload = old if converted[1] == old_pixels else converted[2]
                staged = work / 'staged' / name
                staged.parent.mkdir(parents=True, exist_ok=True)
                staged.write_bytes(payload)
                plans[name] = dict(path=name, previous_sha256=sha(old), sha256=sha(payload),
                    historical_output_sha256=expected,
                    meta_sha256=sha(Path(str(path) + '.meta').read_bytes()),
                    source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                    type=obj.type.name, name=value.m_Name, width=size[0], height=size[1], mode=mode,
                    pixels_sha256=sha(converted[1]), historical_receipt=receipt)
                inputs[receipt] = digest
                if len(plans) % 64 == 0:
                    print('Staged existing PNG sprites:', len(plans), flush=True)
    for name, digest in inputs.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Historical sprite receipt changed during staging: ' + name)
    for name, row in plans.items():
        path = ROOT / name
        if (sha(path.read_bytes()) != row['previous_sha256']
                or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']
                or sha((work / 'staged' / name).read_bytes()) != row['sha256']):
            raise ValueError('PNG sprite changed during staging: ' + name)
    for name, row in plans.items():
        if row['previous_sha256'] != row['sha256']:
            path = ROOT / name
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes((work / 'staged' / name).read_bytes())
            temporary.replace(path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
        replacement_policy='Existing official Sprite or Texture2D PNG extracts only. Preserve dimensions, channel format, GUIDs, importers and paths; identical pixels retain the installed PNG bytes. Same-format replacement without runtime validation.',
        outputs=list(plans.values()), pending=pending)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed:', len(plans), 'changed:', sum(r['previous_sha256'] != r['sha256'] for r in plans.values()), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--activate', type=Path, required=True)
    parser.add_argument('--only-paths', type=Path, required=True)
    parser.add_argument('--accept-committed-inputs', action='store_true',
                        help='Use unchanged committed PNGs as explicit input snapshots when retired output hashes differ')
    parser.add_argument('--current-union', action='store_true', help='Include retained bundles from the selected latest APK')
    parser.add_argument('--receipt', type=Path, action='append', help='Restrict historical identity discovery to these receipts')
    args = parser.parse_args()
    selected = json.loads(args.only_paths.read_bytes())
    if not isinstance(selected, list) or not all(isinstance(path, str) for path in selected):
        parser.error('--only-paths must contain a JSON array of paths')
    replace(args.work, args.activate, set(selected), accept_committed_inputs=args.accept_committed_inputs,
            current_union=args.current_union, receipt_paths=args.receipt)
