"""Bind only the existing battle function-entry Animator and clip projections."""
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

SOURCE = 'assets/reference/battle-hud/function-entry-source-manifest.json'
NATIVE = 'assets/reference/battle-hud/function-entry-native-source-manifest.json'
CONFIG = 'unity/Assets/Game/Resources/Combat/battle-function-entry.json'
RECEIPT = 'assets/reference/battle-hud/current-function-entry-animations-source-manifest.json'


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

    history, native = json.loads(read(SOURCE)), json.loads(read(NATIVE))
    config_raw = read(CONFIG)
    assert sha(config_raw) == history['output_sha256'] == native['input_sha256']
    config = json.loads(config_raw)
    controller_names = {r['controllerName'] for r in config['entries']}
    clip_names = {c['name'] for r in config['entries'] for c in r['clips']}
    assert len(controller_names) == 1 and len(clip_names) == 3
    wanted = controller_names | clip_names
    objects = {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for old in history['inputs']:
            if old['bundle'] != 'defaultpackage_assets_animation_ui_functionentrysui.bundle':
                continue
            obj, = [o for o in apk.objects(old['bundle']) if str(o.path_id) == old['path_id']]
            assert obj.type.name in ('AnimationClip', 'AnimatorController')
            assert sha(obj.get_raw_data()) == old['object_sha256']
            name = obj.read().m_Name
            assert name in wanted and name not in objects
            objects[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                kind=obj.type.name, historical_source=old)
    assert objects.keys() == wanted
    outputs = []
    for old in native['outputs']:
        path = old['path']
        if not path.endswith(('.anim', '.controller')):
            continue
        name = Path(path).stem
        assert name in objects
        raw, meta = read(path), read(path + '.meta')
        assert old['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
        old_meta, = [r for r in native['outputs'] if r['path'] == path + '.meta']
        assert old_meta['sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
        outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), **objects[name],
            format='Identical complete original Animator/clip bytes and authenticated existing native projection; GUID, local IDs, native layout, curves, events and state transitions retained'))
    assert len(outputs) == len(wanted)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        configuration=dict(path=CONFIG, sha256=sha(config_raw), manifest=config['manifest'],
            scope='Existing animation/controller projection only; prefab fields, hierarchy and gameplay adapters retain independent historical provenance.'),
        operation='Bind the existing three clips and single Fold controller to the selected current complete original objects. Historical export configuration and installed files match their native conversion receipt; preserve identical payloads and metadata without conversion or runtime validation. The animation source configuration is maintained here independently of the other quick-chat entry fields; no unused assets or runtime version binding added.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound three existing function-entry clips and their Animator to current original bytes.')


if __name__ == '__main__':
    bind()
