"""Bind the installed report dropdown animations from authenticated original objects."""
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

HISTORY = 'assets/reference/battle-hud/report-dropdown-source-manifest.json'
RECEIPT = 'assets/reference/battle-hud/current-report-dropdown-animations-source-manifest.json'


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
    records = {r['name']: r for r in history['animation_sources'].values()}
    assert len(records) == 4
    outputs = []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for row in history['reused_animations']:
            path = row['path']
            if Path(path).stem not in ('UIDropDown_Idle', 'UIDropDownController'):
                continue
            original = records[Path(path).stem]
            origin = original['source']
            obj, = [o for o in apk.objects(origin['bundle']) if str(o.path_id) == origin['path_id']]
            assert obj.type.name == original['kind'] and obj.read().m_Name == original['name']
            assert sha(obj.get_raw_data()) == original['object_sha256']
            raw, meta = read(path), read(path + '.meta')
            assert row['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
            assert row['meta_sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
            outputs.append(dict(path=path, sha256=sha(raw), meta_sha256=sha(meta),
                source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                historical_source=original,
                format='Identical complete official Animator/clip object and historical installed projection; native YAML, state transitions, curves, events, GUID and local IDs retained'))
    assert len(outputs) == 2
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Input changed', path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        operation='Bind only the existing report dropdown controller and idle clip using complete current original-object equality and exact historical installed payload/importer identities. Show/hide clips have already been migrated independently. Preserve same-format files without conversion or runtime validation. Dropdown prefab layout, item bindings and report logic retain independent provenance; no unused resource or runtime version binding added.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound the existing report dropdown idle clip and controller to current original bytes.')


if __name__ == '__main__':
    bind()
