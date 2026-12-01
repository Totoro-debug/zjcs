"""Retain the existing compact JSON spelling after native hierarchy replacement."""
import json
from pathlib import Path

from bind_current_materials import sha
from official_apk import ROOT
from replace_current_shader_supplements import encode


def retain():
    path = ROOT / 'assets/reference/current-weapon-prefabs-source-manifest.json'
    raw = path.read_bytes()
    proof = json.loads(raw)
    selected = [r for r in proof['outputs'] if '/WeaponPrefabs/Sources/' in r['path']]
    assert len(selected) == 390
    payloads = []
    for row in selected:
        target = ROOT / row['path']
        previous = target.read_bytes()
        assert sha(previous) == row['sha256'], row['path']
        data = json.loads(previous)
        payload = (json.dumps(data, ensure_ascii=False, separators=(',', ':')) + '\n').encode()
        if b'\r\n' in previous:
            payload = payload.replace(b'\n', b'\r\n')
        assert json.loads(payload) == data
        row['sha256'] = sha(payload)
        payloads.append((target, payload))
    assert path.read_bytes() == raw
    for target, payload in payloads:
        target.write_bytes(payload)
    proof['hierarchy_layout'] = dict(format='Existing compact UTF-8 JSON; parsed contents unchanged',
        generator=dict(path='scripts/retain_current_weapon_hierarchy_layout.py', sha256=sha(Path(__file__).read_bytes())))
    path.write_bytes(encode(proof))
    print('Retained compact hierarchy layout:', len(selected), flush=True)


if __name__ == '__main__':
    retain()
