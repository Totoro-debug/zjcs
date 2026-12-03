"""Retain existing Windows sprite bundles with byte-identical complete current inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/official-map/current-identical-map-sprite-bundles-source-manifest.json'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs, pending, bundles = {}, [], [], {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for map_id in (13, 14):
            history_path = f'assets/reference/official-map/map{map_id}-native-entity-sprites-source-manifest.json'
            history = json.loads(read(history_path))
            installed = {row['path']: row['sha256'] for row in history['outputs']}
            for ordinal, package in enumerate(history['packages']):
                path = package['output']['path']
                assert path.startswith(f'unity/Assets/Official/World/Map/{map_id}/NativeEntitySprites/')
                assert path.endswith('.windows.bundle.bytes')
                name, prior = package['bundle'], package['source']
                if apk.index.get(name) != prior['bundle_hash']:
                    pending.append(dict(path=path, bundle=name, reason='Complete current source bundle differs; migrate its existing image closure separately'))
                    continue
                if name not in bundles:
                    verified = apk.reader.read('DefaultPackage', name)
                    raw = verified.data
                    assert len(raw) == prior.get('bundle_size', prior.get('raw_size')), name
                    assert sha(raw) == prior.get('bundle_sha256', prior.get('raw_sha256')), name
                    assert hashlib.md5(raw).hexdigest() == prior['bundle_hash'], name
                    bundles[name] = dict(bundle=name, bundle_hash=prior['bundle_hash'], bytes=len(raw),
                        raw_sha256=sha(raw), source=dict(verified.provenance))
                else:
                    assert bundles[name]['raw_sha256'] == prior.get('bundle_sha256', prior.get('raw_sha256'))
                assert package['target_platform'] == 19 and package['explicit_type_tree']
                assert package['native_objects'] and package['textures']
                payload, meta = read(path), read(path + '.meta')
                assert sha(payload) == package['output']['sha256'] == installed[path], path
                assert installed[path + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
                outputs.append(dict(path=path, previous_sha256=sha(payload), sha256=sha(payload), meta_sha256=sha(meta),
                    map_class_id=map_id, bundle=name, current=bundles[name],
                    historical=dict(receipt=history_path, package_pointer='/packages/' + str(ordinal)),
                    format='Existing Windows platform-19 image-only AssetBundle, embedded type trees, object identities, texture mips, aliases and local GUID retained'))
                inputs.pop(path)
                if len(outputs) % 20 == 0:
                    print('Authenticated existing unchanged sprite bundles:', len(outputs), flush=True)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('scripts/bind_current_identical_map_sprite_bundles.py', 'scripts/current_native_apk.py',
            'scripts/official_apk.py', 'scripts/official_bundle_reader.py'):
        read(path)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=outputs, pending=pending,
        operation='Bind only already installed Windows image bundles whose entire original current APK/CDN input, including all serialized objects and texture stream bytes, has the exact historical MD5, SHA256 and size. Authenticate current reads against the pinned current catalog and historical generated output hashes. Retain the existing Windows conversion, metadata, object IDs and resource names without rebuilding or runtime verification because complete contents and format are unchanged. Changed source packages, catalog fields, consumer graphs and other resources remain separate migration scopes. No new or unused image resources are converted.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Bound complete current identical Windows sprite bundles:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
