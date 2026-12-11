"""Bind the installed dungeon dropdown controller using its identical report graph."""
import json
from pathlib import Path
import re
import subprocess

from official_source import OfficialSource, ROOT
from refresh_current_battle_bgm_assets import sha, encode

REPORT = 'assets/reference/battle-hud/current-report-dropdown-animations-source-manifest.json'
MOTION = 'assets/reference/current-dropdown-motion-clips-source-manifest.json'
HISTORY = 'assets/reference/npc-assistance/team-ui-source-manifest.json'
RECEIPT = 'assets/reference/npc-assistance/current-team-dropdown-controller-source-manifest.json'
BASE = 'unity/Assets/Official/Dungeons/Animation/UI/'
CANONICAL = 'unity/Assets/Official/Combat/BattleReport/Animation/UI/'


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

    report, motion, history = [json.loads(read(p)) for p in (REPORT, MOTION, HISTORY)]
    for proof in (report, motion):
        assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256

    def current(path, receipt):
        row, = [r for r in receipt['outputs'] if r['path'] == path]
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == row['sha256'] and sha(meta) == row['meta_sha256']
        return raw, meta

    def historical(path):
        row, = [r for r in history['outputs'] if r['path'] == path]
        raw, meta = read(path), read(path + '.meta')
        assert row['sha256'] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
        assert row['meta_sha256'] in {sha(meta), sha(meta.replace(b'\r\n', b'\n'))}
        return raw, meta

    controller = 'UIDropDownController.controller'
    target, metadata = historical(BASE + controller)
    reference, _ = current(CANONICAL + controller, report)
    normalized, aliases, dependencies = target.decode().replace('\r\n', '\n'), {}, []
    outputs = []
    for name in ('UIDropDown_Hide.anim', 'UIDropDown_Show.anim', 'UIDropDown_Idle.anim'):
        proof = report if name == 'UIDropDown_Idle.anim' else motion
        reference_clip, reference_meta = current(CANONICAL + name, proof)
        if name == 'UIDropDown_Idle.anim':
            clip, meta = historical(BASE + name)
            assert clip.replace(b'\r\n', b'\n') == reference_clip.replace(b'\r\n', b'\n')
            outputs.append(dict(path=BASE + name, sha256=sha(clip), meta_sha256=sha(meta),
                current_projection=dict(receipt=REPORT, path=CANONICAL + name, sha256=sha(reference_clip))))
        else:
            clip, meta = current(BASE + name, motion)
            assert clip.replace(b'\r\n', b'\n') == reference_clip.replace(b'\r\n', b'\n')
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
        reference_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', reference_meta)[1].decode()
        assert guid not in aliases
        aliases[guid] = reference_guid
        dependencies.append(dict(path=BASE + name, sha256=sha(clip), meta_sha256=sha(meta), guid=guid,
            current_projection=dict(receipt=REPORT if name == 'UIDropDown_Idle.anim' else MOTION,
                                    path=CANONICAL + name, sha256=sha(reference_clip))))
        normalized = normalized.replace(guid, reference_guid)
    assert normalized == reference.decode().replace('\r\n', '\n')
    assert set(re.findall(r'guid: ([a-f0-9]{32})', target.decode())) == set(aliases)
    outputs.append(dict(path=BASE + controller, sha256=sha(target), meta_sha256=sha(metadata),
        current_projection=dict(receipt=REPORT, path=CANONICAL + controller, sha256=sha(reference)),
        motion_aliases=aliases, dependencies=dependencies))
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
        operation='Bind only the installed dungeon/team dropdown controller and idle clip. The complete controller YAML, states, parameters, ordered transitions and subassets equal the authenticated current report projection after exactly three external clip GUID aliases; every aliased installed clip has identical complete current payload. Retain original GUIDs, object IDs and metadata without conversion or same-format runtime validation. Team prefab layout and logic retain independent provenance.')
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Bound the existing dungeon/team dropdown controller and idle clip to current projections.')


if __name__ == '__main__':
    bind()
