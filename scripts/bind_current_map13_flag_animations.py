"""Bind the installed native flag animation projections to unchanged current inputs."""
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from bind_current_remaining_animation_inputs import historical_snapshot
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

SOURCE = 'assets/reference/official-map/map13-native-flags-source-manifest.json'
NATIVE = 'assets/reference/official-map/map13-native-flags-binding-source-manifest.json'
CONFIG = 'unity/Assets/Official/World/Map/13/Source/native-flags.json'
RECEIPT = 'assets/reference/official-map/current-map13-flag-animations-source-manifest.json'


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    source_raw = read(SOURCE)
    native = json.loads(read(NATIVE))
    snapshot, revision = historical_snapshot(SOURCE, native['source_receipt_sha256'])
    assert snapshot is not None and native['source_receipt_sha256'] in {sha(snapshot), sha(snapshot.replace(b'\r\n', b'\n'))}
    history = json.loads(snapshot)
    config_raw = read(CONFIG)
    old, = [r for r in history['outputs'] if r['path'] == CONFIG]
    assert old['sha256'] in {sha(config_raw), sha(config_raw.replace(b'\r\n', b'\n'))}
    config = json.loads(config_raw)
    assert len(config['models']) == 3
    models = {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for model in config['models']:
            name = model['name']
            candidates = [r for r in history['inputs'] if 'source' in r and
                r['source']['bundle'] == 'defaultpackage_assets_appearanceassets_map_' + name.lower() + '.bundle']
            assert len(candidates) == 3
            objects, bundle_source = [], None
            for old in candidates:
                origin = old['source']
                obj, = [o for o in apk.objects(origin['bundle']) if str(o.path_id) == origin['path_id']]
                assert sha(obj.get_raw_data()) == old['object_sha256']
                current = apk.provenance(obj)
                assert current['bundle_hash'] == origin['bundle_hash']
                assert current.get('bundle_sha256', current.get('raw_sha256')) == origin.get('bundle_sha256', origin.get('raw_sha256'))
                objects.append(dict(type=obj.type.name, name=obj.read().m_Name, source=current, object_sha256=sha(obj.get_raw_data())))
                bundle_source = current
            assert len([r for r in objects if r['type'] == 'TextAsset' and r['name'].endswith('.skel')]) == 1
            assert len([r for r in objects if r['type'] == 'TextAsset' and r['name'].endswith('.atlas')]) == 1
            models[name] = dict(objects=objects, bundle=bundle_source['bundle'],
                bundle_hash=bundle_source['bundle_hash'], complete_bundle_sha256=bundle_source.get('bundle_sha256', bundle_source.get('raw_sha256')))
    outputs = []
    for old in native['outputs']:
        path = old['path']
        if not path.endswith(('.anim', '.controller')):
            continue
        model, = [name for name in models if Path(path).name.startswith(name)]
        raw, meta = read(path), read(path + '.meta')
        assert old['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
        assert old['meta_sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
        outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), model=model,
            format='Existing native skeletal-loop projection, original clock clip or derived controller; identical complete source bundle and decoded configuration, installed bytes, GUID and local IDs retained'))
    assert len(outputs) == 9
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, models=models, outputs=outputs,
        historical_projection=dict(receipt=SOURCE, revision=revision, sha256=sha(snapshot)),
        configuration=dict(path=CONFIG, sha256=sha(config_raw), manifest=config['manifest'],
            scope='Existing skeletal-loop and clock/controller projection inputs only; texture, shader, mesh and scene-instance sources remain independently maintained.'),
        operation='Associate only existing flag animation outputs with current complete bundle bytes and original skeleton/atlas/material object identities. Verify the decoded configuration against its historical output and the native binding receipt against that exact source receipt. Preserve complete same-format animations and metadata without converting unused resources or adding runtime source-version selection.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound existing flag loop/clock/controller outputs:', len(outputs))


if __name__ == '__main__':
    bind()
