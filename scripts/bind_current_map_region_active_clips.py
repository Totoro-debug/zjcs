"""Bind the three installed region activation clips through complete bundle identity."""
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

BUNDLE = 'defaultpackage_assets_animation_map.bundle'
RECEIPT = 'assets/reference/official-map/current-map-region-active-clips-source-manifest.json'


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs = {}, []

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        inventory = json.loads(read(apk.native_union_identity['path']))
        current, = [r for r in inventory['inputs'] if r.get('name') == BUNDLE]
        obj, = [o for o in apk.objects(BUNDLE) if o.type.name == 'AnimationClip'
                and o.read().m_Name == 'map_region_active_anim']
        origin = apk.provenance(obj)
        assert origin['raw_sha256'] == current['raw_sha256']
        for map_id in (12, 13, 14):
            native_path = f'assets/reference/official-map/map{map_id}-native-input-source-manifest.json'
            history_path = f'assets/reference/official-map/map{map_id}-native-environment-scene-source-manifest.json'
            native, history = json.loads(read(native_path)), json.loads(read(history_path))
            assert history['original_input_manifest']['path'] == native_path
            old, = [r for r in native['inputs'] if r.get('name') == BUNDLE]
            assert old['raw_md5'] == current['hash'] and old['raw_sha256'] == origin['raw_sha256']
            path = f'unity/Assets/Official/World/Map/{map_id}/NativeEnvironmentScene/Animation/Map/map_region_active_anim.anim'
            prior, = [r for r in history['outputs'] if r['path'] == path]
            raw, meta = read(path), read(path + '.meta')
            assert prior['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
            assert prior['meta_sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
            outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                source=origin, object_sha256=sha(obj.get_raw_data()),
                historical_bundle=old, historical_receipt=history_path,
                format='Identical complete original bundle and historical installed native projection; existing script aliases, curves, clip settings, GUID and object IDs retained'))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        operation='Bind only the three existing map region activation AnimationClips. Current complete official bundle MD5 and SHA256 equal each original native conversion input, and all installed payload/importer hashes equal their environment conversion receipts. Preserve identical-format files and existing script projection without unused conversion or runtime validation. Environment prefab hierarchy, lighting components and script implementation retain independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound three existing map region activation clips to identical current input.')


if __name__ == '__main__':
    bind()
