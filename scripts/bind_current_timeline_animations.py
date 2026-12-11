"""Bind installed battle timeline animations through complete original object equality."""
import json
from pathlib import Path
import subprocess

from bind_current_remaining_animation_inputs import historical_snapshot
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

SOURCE = 'assets/reference/battle-hud/timeline-source-manifest.json'
NATIVE = 'assets/reference/battle-hud/timeline-native-source-manifest.json'
CONFIG = 'unity/Assets/Official/Combat/Timeline/Resources/Combat/battle-timeline.json'
RECEIPT = 'assets/reference/battle-hud/current-timeline-animations-source-manifest.json'


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, ('Concurrent input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    history, native = json.loads(read(SOURCE)), json.loads(read(NATIVE))
    config_raw = read(CONFIG)
    before, revision = historical_snapshot(CONFIG, native['input_sha256'])
    assert before is not None and sha(before) == native['input_sha256']
    old_config, config = json.loads(before), json.loads(config_raw)
    old_controllers = {p['key']: p['controller'] for p in old_config['prefabs'] if p.get('hasController')}
    controllers = {p['key']: p['controller'] for p in config['prefabs'] if p.get('hasController')}
    assert old_controllers == controllers
    names = {c['name'] for c in controllers.values()}
    names.update(clip['name'] for c in controllers.values() for clip in c['clips'])
    assert len(names) == 5
    objects = {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for old in history['inputs']:
            if old['bundle'] != 'defaultpackage_assets_animation_game_round_scene.bundle':
                continue
            obj, = [o for o in apk.objects(old['bundle']) if str(o.path_id) == old['path_id']]
            assert obj.type.name in ('AnimationClip', 'AnimatorController')
            assert sha(obj.get_raw_data()) == old['object_sha256']
            name = obj.read().m_Name
            assert name in names and name not in objects
            objects[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                kind=obj.type.name, historical_source=old)
    assert objects.keys() == names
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
            format='Identical complete original Animator/clip bytes and authenticated installed projection; existing curves, events, transitions, GUIDs and object IDs retained'))
    assert len(outputs) == 5
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        historical_configuration=dict(path=CONFIG, revision=revision, sha256=sha(before)),
        configuration=dict(path=CONFIG, sha256=sha(config_raw), manifest=config['manifest'],
            scope='Controller and clip projection equals the authenticated native-import snapshot. Other configuration fields and dependencies retain independent provenance.'),
        operation='Bind only the four existing battle timeline clips and their controller to current complete original objects. Recover the exact committed import configuration and verify all retained controller/clip fields against it. Preserve same-format installed files and metadata without unused conversion or runtime validation; image, particle, material and prefab sources remain independent.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound four existing battle timeline clips and their controller to current original bytes.')


if __name__ == '__main__':
    bind()
