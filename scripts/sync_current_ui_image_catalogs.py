"""Synchronize existing runtime copies of partially updated UI image catalogs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_source import OfficialSource, ROOT
from refresh_current_streaming_ui_sprites import same_layout


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sync(work, bindings, destination):
    work = work.resolve()
    assert work.is_relative_to((ROOT / 'output/validation').resolve())
    destination = destination.resolve()
    assert destination.is_relative_to(ROOT / 'assets/reference') and not destination.exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, writes, outputs = {}, {}, []

    def read(path):
        raw = path.read_bytes()
        inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
        return raw

    for binding in bindings:
        receipt_name, name = binding.split('=', 1)
        receipt_path, target = (ROOT / receipt_name).resolve(), (ROOT / name).resolve()
        assert receipt_path.is_relative_to(ROOT / 'assets/reference')
        assert target.is_relative_to(ROOT / 'unity/Assets') and target.suffix == '.json'
        assert name not in dirty and name + '.meta' not in dirty and name not in writes
        proof = json.loads(read(receipt_path))
        assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
        assert not proof['pending'], 'Finish the selected image replacement before copying its catalog'
        installation = proof['component_installation']
        original = ROOT / installation['installed_path']
        payload = read(original)
        assert sha(payload) == installation['installed_sha256']
        assert sha(read(Path(str(original) + '.meta'))) == installation['meta_sha256']
        for row in proof['outputs']:
            assert sha(read(ROOT / row['path'])) == row['sha256']
            assert sha(read(ROOT / (row['path'] + '.meta'))) == row['meta_sha256']
        previous, metadata = read(target), read(Path(str(target) + '.meta'))
        assert sha(previous) == installation['previous_sha256'], 'Runtime catalog is not the exact original UI copy'
        same_layout(json.loads(previous), json.loads(payload))
        snapshot = work / 'preimages' / name
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        snapshot.write_bytes(previous)
        assert snapshot.read_bytes() == previous
        writes[name] = payload
        outputs.append(dict(installed_path=name, previous_sha256=sha(previous), installed_sha256=sha(payload),
            meta_sha256=sha(metadata), source_receipt=receipt_name, source_installation=installation['installed_path'],
            scope='Only the image catalog updates proven by the source receipt; all unrelated UI fields retain their independent provenance'))
    assert writes
    (work / 'preimages/completed.json').write_text(json.dumps(outputs, indent=2) + '\n', encoding='utf-8')
    for name, expected in inputs.items():
        assert sha((ROOT / name).read_bytes()) == expected, ('Concurrent catalog input change', name)
    for name, payload in writes.items():
        (ROOT / name).write_bytes(payload)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        tools={name: sha((ROOT / name).read_bytes()) for name in ('scripts/sync_current_ui_image_catalogs.py',
            'scripts/refresh_current_streaming_ui_sprites.py')}, inputs=inputs, component_installations=outputs,
        operation='Synchronize only existing byte-identical runtime copies of the original UI catalogs. Preserve each copy resource GUID, metadata and JSON layout; carry the exact installed image hashes, geometry and sampler-related records. Do not certify unrelated fields as current.')
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Synchronized existing runtime image catalogs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--binding', required=True, action='append', help='Image source receipt=existing runtime catalog')
    parser.add_argument('--activate', required=True, type=Path)
    args = parser.parse_args()
    sync(args.work, args.binding, args.activate)
