"""Bind existing region-label prefabs whose complete current source package is unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/official-map/current-identical-region-label-prefabs-source-manifest.json'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, bundles, pending, snapshots = {}, [], {}, [], {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def historical(path, expected):
        raw = read(path)
        if sha(raw) != expected:
            for revision in subprocess.check_output(['git', 'log', '--format=%H', '--', path]).decode().splitlines():
                candidate = subprocess.check_output(['git', 'show', revision + ':' + path])
                if sha(candidate) == expected:
                    raw = candidate
                    snapshots[path] = dict(revision=revision, sha256=expected)
                    break
        assert sha(raw) == expected, ('Exact historical source snapshot missing', path)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        locations = {row['path']: row for row in read_asset_manifest(source.manifest_bytes('DefaultPackage', apk.archive))}
        for map_id in (12, 13, 14):
            prefix = f'assets/reference/official-map/map{map_id}-native-region-labels'
            binding_path, source_path = prefix + '-binding-source-manifest.json', prefix + '-source-manifest.json'
            binding = json.loads(read(binding_path))
            old = json.loads(historical(source_path, binding['source_sha256']))
            native_path = old['original_input_manifest']['path']
            native_raw = historical(native_path, old['original_input_manifest']['sha256'])
            native_inputs = {row['name']: row for row in json.loads(native_raw)['inputs']}
            installed = {row['path']: row for row in binding['imported']}
            for index, root in enumerate(old['roots']):
                path, original_path = root['native_path'], root['path']
                assert path.endswith('.prefab') and path in installed
                location = locations.get(original_path)
                if location is not None:
                    name = location['bundle']
                else:
                    token = 'defaultpackage_' + original_path.replace('/', '_').lower()
                    matches = [name for name in native_inputs if name.endswith('.bundle') and token.startswith(name.removesuffix('.bundle') + '_')]
                    assert matches, original_path
                    name = max(matches, key=len)
                previous = native_inputs[name]
                if apk.index.get(name) != previous['raw_md5']:
                    pending.append(dict(path=path, original_path=original_path, reason='Complete source package changed; compare the used native label fields separately'))
                    continue
                if name not in bundles:
                    verified = apk.reader.read('DefaultPackage', name)
                    assert sha(verified.data) == previous['raw_sha256']
                    assert len(verified.data) == previous['raw_size']
                    assert hashlib.md5(verified.data).hexdigest() == previous['raw_md5']
                    bundles[name] = dict(bundle=name, hash=previous['raw_md5'], raw_sha256=sha(verified.data),
                        bytes=len(verified.data), source=dict(verified.provenance))
                else:
                    assert bundles[name]['raw_sha256'] == previous['raw_sha256']
                native = apk.asset(name, original_path)
                assert native.type.name == 'GameObject'
                raw, meta = read(path), read(path + '.meta')
                record = installed[path]
                assert record['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
                assert record['meta_sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
                outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                    map_class_id=map_id, source=apk.provenance(native), original_path=original_path,
                    object_sha256=sha(native.get_raw_data()), bundle_proof=name,
                    historical=dict(receipt=binding_path, source_receipt=source_path, root_pointer='/roots/' + str(index)),
                    format='Existing derived native label prefab, original component projection, local IDs, GUID and bytes retained'))
                inputs.pop(path)
            print('Compared existing label package inputs:', map_id, flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('scripts/bind_current_identical_region_label_prefabs.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/official_bundle_reader.py', 'scripts/official_manifest.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert outputs
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, pending=pending, bundles=bundles, historical_input_snapshots=snapshots,
        operation='Bind only existing native region-label prefab projections whose complete original current package, including every hierarchy object and reference table, equals the historically authenticated native conversion input. Verify original native container paths and installed prefab/metadata hashes. Retain the original native label projection, local IDs/GUIDs and bytes. Font/material/texture contents, changed source packages and runtime code remain separate scopes. Same inputs/content/format require no runtime validation; no unused label prefabs are converted.')))
    print('Bound existing current identical label prefabs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
