"""Bind existing map UI projections whose complete official input is unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha

RECEIPT = 'assets/reference/official-map/current-identical-map-ui-prefabs-source-manifest.json'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, bundles, pending = {}, [], {}, []

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for map_id in (12, 13, 14):
            original_path = f'unity/Assets/Official/World/Map/{map_id}/Source/ui-prefabs-source-manifest.json'
            original = json.loads(read(original_path))
            binding_path = f'assets/reference/official-map/map{map_id}-ui-' + ('native' if map_id == 12 else 'binding') + '-source-manifest.json'
            binding = json.loads(read(binding_path))
            installed = {row['path']: row for row in binding['outputs']}
            for name, previous in original['prefabs'].items():
                path = f'unity/Assets/Game/Resources/Map{map_id}/UI/{name}.prefab'
                if path not in installed:
                    continue
                bundle = previous['bundle']
                if apk.index.get(bundle) != previous['bundle_hash']:
                    pending.append(dict(path=path, reason='Complete native input changed; compare actual used fields separately'))
                    continue
                if bundle not in bundles:
                    current = apk.reader.read('DefaultPackage', bundle)
                    assert sha(current.data) == previous['bundle_sha256']
                    assert len(current.data) == previous['bundle_size']
                    assert hashlib.md5(current.data).hexdigest() == previous['bundle_hash']
                    bundles[bundle] = dict(source=dict(current.provenance), sha256=sha(current.data), bytes=len(current.data))
                else:
                    assert bundles[bundle]['sha256'] == previous['bundle_sha256']
                native = apk.asset(bundle, previous['path'])
                assert str(native.path_id) == previous['path_id'] and native.type.name == 'GameObject'
                raw, meta = read(path), read(path + '.meta')
                assert installed[path]['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
                meta_digest = installed[path].get('meta_sha256') or installed[path + '.meta']['sha256']
                assert meta_digest in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
                outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), map_class_id=map_id,
                    source=apk.provenance(native), object_sha256=sha(native.get_raw_data()),
                    historical=dict(receipt=binding_path, native_receipt=original_path, native_pointer='/prefabs/' + name),
                    format='Identical complete current native input; original component projection, local identities and bytes retained'))
                inputs.pop(path)
        read(apk.native_union_identity['path'])
    for path in ('scripts/bind_current_identical_map_ui_prefabs.py', 'scripts/current_native_apk.py',
            'scripts/official_bundle_reader.py', 'scripts/official_apk.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert outputs
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, pending=pending, bundles=bundles,
        operation='Authenticate complete current official package bytes against the recorded original UI extraction inputs, exact native container paths/PIDs and original installed prefab/metadata hashes. Identical inputs preserve existing native projections, local IDs/GUIDs and output bytes without runtime verification. Changed UI inputs and font/material/texture dependencies are separate scopes; no unused prefab is converted.')))
    print('Bound unchanged existing map UI prefabs:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
