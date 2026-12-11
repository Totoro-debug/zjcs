"""Refresh existing timeline PNG extracts from their recorded native objects."""
import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess

from PIL import Image
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def catalog_payload(outputs):
    path = ROOT / 'unity/Assets/Official/Combat/Timeline/Resources/Combat/battle-timeline.json'
    assert not subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '--', str(path)], cwd=ROOT)
    raw = path.read_bytes()
    catalog = json.loads(raw)
    payload = raw
    for row in outputs:
        entries = [entry for entry in catalog['textures'] if 'unity/' + entry['path'] == row['path']]
        entry, = entries
        assert entry['sha256'] == row['previous_sha256']
        if row['sha256'] != row['previous_sha256']:
            assert payload.count(row['previous_sha256'].encode()) == 1
            payload = payload.replace(row['previous_sha256'].encode(), row['sha256'].encode())
    return path, payload, dict(path=path.relative_to(ROOT).as_posix(), previous_sha256=sha(raw), sha256=sha(payload),
                              operation='Update only installed texture content digests; preserve loading keys and all other fields')


def refresh(work, selection_path):
    work = work.resolve()
    assert work.is_relative_to(ROOT / 'output/validation')
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    selection_raw = selection_path.read_bytes()
    selection = json.loads(selection_raw)
    assert selection['manifest'] == source.version
    selected = {row['path']: row['sha256'] for row in selection['remaining']}
    historical = ROOT / 'assets/reference/battle-hud/timeline-source-manifest.json'
    raw_receipt = historical.read_bytes()
    previous = json.loads(raw_receipt)
    receipt = ROOT / 'assets/reference/battle-hud/current-timeline-pngs-source-manifest.json'
    assert not receipt.exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert historical.relative_to(ROOT).as_posix() not in dirty
    pending, plans, bundles = [], [], {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for row in previous['textures']:
            path = ROOT / 'unity' / row['path']
            if not path.exists():
                continue
            name = path.relative_to(ROOT).as_posix()
            if name not in selected:
                continue
            assert name not in dirty and name + '.meta' not in dirty, name
            old, meta = path.read_bytes(), Path(str(path) + '.meta').read_bytes()
            assert sha(old) == row['sha256'] == selected[name], name
            number = row['key'].split(':')[1]
            origin, = [item for item in previous['inputs'] if item['path_id'] == number]
            assert path.stem.endswith('-' + origin['object_sha256'][:12])
            expected_name = path.stem[:-13]
            try:
                bundle = origin['bundle']
                if bundle not in bundles:
                    bundles[bundle] = apk.objects(bundle)
                kind = 'Sprite' if row['key'].endswith(':unpacked') else 'Texture2D'
                candidates = [obj for obj in bundles[bundle] if obj.type.name == kind
                              and obj.read().m_Name == expected_name]
                obj, = candidates
                value = obj.read()
                converted = value.image
                with Image.open(BytesIO(old)) as installed:
                    assert installed.size == converted.size == (row['width'], row['height'])
                    assert installed.mode == converted.mode
                    identical = installed.tobytes() == converted.tobytes()
                stream = BytesIO()
                converted.save(stream, format='PNG')
                payload = old if identical else stream.getvalue()
                plans.append((path, payload, dict(path=name, previous_sha256=sha(old), sha256=sha(payload),
                    meta_sha256=sha(meta), source=apk.provenance(obj), type=kind, name=value.m_Name,
                    object_sha256=sha(obj.get_raw_data()), pixels_sha256=sha(converted.tobytes()),
                    size=list(converted.size), mode=converted.mode)))
                print('Resolved existing timeline PNG:', path.name, flush=True)
            except (FileNotFoundError, KeyError, ValueError, AssertionError) as error:
                pending.append(dict(path=name, reason=str(error) or 'Image format requires separate validation'))
        union = apk.native_union_identity
    assert historical.read_bytes() == raw_receipt
    assert selection_path.read_bytes() == selection_raw
    catalog_path, catalog, catalog_output = catalog_payload([row for _, _, row in plans])
    for path, payload, row in plans:
        assert sha(path.read_bytes()) == row['previous_sha256']
        assert sha(Path(str(path) + '.meta').read_bytes()) == row['meta_sha256']
    for path, payload, row in plans:
        if row['previous_sha256'] != row['sha256']:
            path.write_bytes(payload)
    assert sha(catalog_path.read_bytes()) == catalog_output['previous_sha256']
    catalog_path.write_bytes(catalog)
    (work / 'pending.json').write_text(json.dumps(pending, ensure_ascii=False, indent=2) + '\n', 'utf8')
    if plans:
        proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
            historical_receipt=dict(path=historical.relative_to(ROOT).as_posix(), sha256=sha(raw_receipt)),
            native_union=union, generator_sha256=sha(Path(__file__).read_bytes()),
            outputs=[row for _, _, row in plans],
            catalog_outputs=[catalog_output],
            operation='Replace existing timeline PNG extracts only, resolving each recorded bundle and unique native object name/type. Preserve PNG dimensions, channel mode, importer bytes, GUID and local path. Identical pixels retain installed PNG bytes. Other timeline assets have separate provenance.')
        receipt.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8')
    print('Installed:', len(plans), 'changed:', sum(r['sha256'] != r['previous_sha256'] for _, _, r in plans),
          'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    args = parser.parse_args()
    refresh(args.work, args.selection)
