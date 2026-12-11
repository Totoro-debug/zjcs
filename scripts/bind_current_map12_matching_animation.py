"""Bind the installed matching animation to its current complete original clip."""
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

HISTORY = 'assets/reference/official-map/map12-matching-animation-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map12-matching-animation-source-manifest.json'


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

    history = json.loads(read(HISTORY))
    clip = history['binding']['clip']
    old, = [r for r in history['outputs'] if r['path'].endswith('.anim')]
    path = old['path']
    raw, meta = read(path), read(path + '.meta')
    assert old['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
    old_meta, = [r for r in history['outputs'] if r['path'] == path + '.meta']
    assert old_meta['sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        origin = clip['source']
        obj, = [o for o in apk.objects(origin['bundle']) if str(o.path_id) == origin['path_id']]
        assert obj.type.name == 'AnimationClip' and obj.read().m_Name == clip['name']
        assert sha(obj.get_raw_data()) == clip['object_raw_sha256']
        current = apk.provenance(obj)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Input changed', name)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
        outputs=[dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), source=current,
            object_sha256=clip['object_raw_sha256'], resource=clip['resource'],
            format='Complete original clip unchanged; historical native projection, absent-target adaptation, curves/events, legacy flag, GUID and local ID retained')],
        operation='Bind only the already installed matching animation using exact current original-object equality and historical installed output/importer hashes. Preserve same-format payloads without conversion or runtime validation. Window hierarchy, audio, script targets and matching rules retain independent provenance; no runtime version binding added.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound the installed Map12 matching animation to the current complete original clip.')


if __name__ == '__main__':
    bind()
