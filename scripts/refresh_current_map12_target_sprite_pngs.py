"""Replace installed Map12 target PNGs with pixels from their current native Sprites."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import subprocess

from PIL import Image

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource


BASE_RECEIPT = 'assets/reference/official-map/current-map12-target-sprite-carriers-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map12-target-sprite-pngs-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(selection, work):
    selection = json.loads(selection.read_bytes())
    work = work.resolve()
    if not work.is_relative_to((ROOT / 'output/validation').resolve()) or not work.is_dir():
        raise ValueError('Use an owned validation workspace')
    target_receipt = ROOT / RECEIPT
    if target_receipt.exists():
        raise FileExistsError(target_receipt)
    source = OfficialSource()
    dirty = set(subprocess.check_output(
        ['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))

    def read(path):
        name = path.relative_to(ROOT).as_posix()
        if name in dirty:
            raise ValueError('Concurrent resource or receipt edit: ' + name)
        return path.read_bytes()

    base_path = ROOT / BASE_RECEIPT
    base_raw = read(base_path)
    base = json.loads(base_raw)
    if base.get('manifest') != source.version or base.get('apk_sha256') != source.apk_sha256:
        raise ValueError('Map12 target Sprite evidence differs from the configured source')
    selected = {row['path']: row for row in selection['remaining']
        if Path(row['path']).suffix.lower() == '.png'
        and any(origin['manifest'] in ('871_156598', '881_156673', '884_156692')
            for origin in row.get('historical', []))}
    sources = {row['texture']['path']: row for row in base['original_objects']}
    wanted = sorted(path for path in selected if path in sources)
    if not wanted:
        raise ValueError('No selected existing Map12 target PNGs are covered by current Sprite evidence')

    inputs = {BASE_RECEIPT: sha(base_raw)}
    outputs, payloads = [], {}
    cache = source.prepared_path / 'native-conversion'
    with CurrentNativeApk(cache, source.version) as apk:
        union = apk.native_union_identity
        union_path = ROOT / union['path']
        if sha(read(union_path)) != union['sha256']:
            raise ValueError('Current Unity asset union changed')
        inputs[union['path']] = union['sha256']
        for path in wanted:
            row = sources[path]
            native = row['source']
            bundle, path_id = native['bundle'], str(native['path_id'])
            matches = [obj for obj in apk.objects(bundle)
                if str(obj.path_id) == path_id and obj.type.name == 'Sprite']
            obj, = matches
            raw_object = obj.get_raw_data()
            object_sha = sha(raw_object)
            if object_sha != row['object_sha256']:
                raise ValueError('Current Sprite object differs from the reviewed carrier receipt: ' + path)
            image = obj.read().image.convert('RGBA')
            if (image.size != (row['texture']['width'], row['texture']['height'])
                    or sha(image.tobytes()) != row['texture']['pixels_sha256']):
                raise ValueError('Current Sprite pixels differ from the reviewed carrier receipt: ' + path)
            target = ROOT / path
            meta = target.with_name(target.name + '.meta')
            previous, meta_raw = read(target), read(meta)
            with Image.open(io.BytesIO(previous)) as old:
                if old.format != 'PNG' or old.mode != 'RGBA' or old.size != image.size or old.tobytes() != image.tobytes():
                    raise ValueError('Installed PNG format or pixels differ from the current Sprite: ' + path)
            buffer = io.BytesIO()
            image.save(buffer, format='PNG', compress_level=9)
            payload = buffer.getvalue()
            with Image.open(io.BytesIO(payload)) as check:
                if check.format != 'PNG' or check.mode != 'RGBA' or check.size != image.size or check.tobytes() != image.tobytes():
                    raise ValueError('Re-encoded current PNG failed its pixel round trip: ' + path)
            inputs[path] = sha(previous)
            inputs[path + '.meta'] = sha(meta_raw)
            outputs.append(dict(path=path, previous_sha256=sha(previous), sha256=sha(payload),
                meta_sha256=sha(meta_raw), source=apk.provenance(obj), object_sha256=object_sha,
                pixels_sha256=sha(image.tobytes()), width=image.width, height=image.height,
                format='RGBA PNG, unchanged dimensions, decoded pixels and TextureImporter metadata/GUID'))
            payloads[target] = payload

    for name, digest in inputs.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Input changed before replacement: ' + name)
    for row in outputs:
        path = ROOT / row['path']
        if sha(path.read_bytes()) != row['previous_sha256']:
            raise ValueError('PNG changed before replacement: ' + row['path'])
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs,
        operation='Replace only selected existing Map12 target PNGs. Resolve each current native Sprite by its authenticated bundle and object identity; retain the exact logical RGBA pixels, dimensions, path, metadata, GUID and importer settings. PNG encoding remains PNG with the same decoded pixels, so no runtime format validation is required.')
    for path, payload in payloads.items():
        path.write_bytes(payload)
    target_receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Replaced existing Map12 target PNGs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    refresh(args.selection, args.work)
