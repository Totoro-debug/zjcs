"""Bind existing native Map13 region prefabs to identical complete current inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from bind_current_map14_environment_prefabs import hierarchy
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha


HISTORY = 'assets/reference/official-map/map13-native-minimap-regions-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-identical-map13-native-regions-source-manifest.json'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, outputs = {}, []

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history = json.loads(read(HISTORY))
    installed = {row['path']: row['sha256'] for row in history['outputs']}
    name = 'defaultpackage_assets_prefabs_map_map_13_minimap.bundle'
    original, = [row for row in history['inputs'] if row['name'] == name]
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert apk.index[name] == original['raw_md5']
        verified = apk.reader.read('DefaultPackage', name)
        assert sha(verified.data) == original['raw_sha256']
        assert len(verified.data) == original['raw_size']
        assert hashlib.md5(verified.data).hexdigest() == original['raw_md5']
        bundle = dict(bundle=name, bundle_hash=original['raw_md5'], raw_sha256=sha(verified.data),
            bytes=len(verified.data), source=dict(verified.provenance))
        for index, region in enumerate(history['regions']):
            path = region['path']
            prefix = 'unity/Assets/Official/World/Map/13/NativeMiniMapRegions/'
            assert path.startswith(prefix) and path.endswith('.prefab')
            original_path = 'Assets/' + path.removeprefix(prefix)
            native = apk.asset(name, original_path)
            assert native.type.name == 'GameObject' and native.peek_name() == 'RegionGround_' + str(region['region'])
            objects = hierarchy(native)
            assert len(objects) == 4 and {obj.type.name for obj in objects.values()} == {
                'GameObject', 'Transform', 'Tilemap', 'TilemapRenderer'}
            for obj in objects.values():
                obj.read_typetree(check_read=True)
            raw, meta = read(path), read(path + '.meta')
            assert installed[path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), path
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == region['guid']
            committed_meta = subprocess.check_output(['git', 'show', 'HEAD:' + path + '.meta'])
            assert meta.replace(b'\r\n', b'\n') == committed_meta.replace(b'\r\n', b'\n'), path
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                source=apk.provenance(native), object_sha256=sha(native.get_raw_data()), original_path=original_path,
                objects={pid: dict(type=obj.type.name, sha256=sha(obj.get_raw_data())) for pid, obj in objects.items()},
                historical=dict(receipt=HISTORY, region_pointer='/regions/' + str(index)),
                format='Existing native Tilemap prefab bytes, complete serialized input hierarchy, GUID and local IDs retained'))
            inputs.pop(path)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('scripts/bind_current_identical_map13_native_regions.py', 'scripts/bind_current_map14_environment_prefabs.py',
            'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/official_bundle_reader.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert len(outputs) == len(history['regions']) == 106
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, bundle=bundle,
        operation='Bind only the existing Map13 native region prefabs. Their complete current official input is identical to the historically authenticated conversion input, including all native objects/reference tables. Verify the exact current native container paths, complete builtin hierarchy decoding and installed prefab/meta hashes. Retain prefab bytes and local identities; tile, texture, material and helper-code contents remain under their own source records. Same contents/format require no runtime validation; no unused regions are converted.')))
    print('Bound existing current identical native Map13 regions:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
