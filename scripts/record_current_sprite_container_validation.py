"""Record successful GPU and native round UI checks before installing Sprite containers."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(work, staged):
    work, staged = work.resolve(), staged.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert staged.is_relative_to((ROOT / 'output/validation').resolve())
    path = staged / 'sprite-plan.json'
    raw = path.read_bytes()
    plan = json.loads(raw)
    assert plan['validation'] == dict(required=True, status='pending')
    inputs = json.loads((work / 'sprite-container-inputs.json').read_bytes())
    assert inputs['plan_sha256'] == sha(raw)
    assert sha((ROOT / inputs['template']['path']).read_bytes()) == inputs['template']['sha256']
    result_raw = (work / 'round-ui-result.json').read_bytes()
    result = json.loads(result_raw)
    assert result['passed'] and not result.get('error'), result
    log_raw = (work / 'unity.log').read_bytes()
    assert b'Current NPC image GPU validation passed:' in log_raw
    assert b'complete textures, original geometry/UV/physics and exact GPU mip bytes' in log_raw
    assert b'Current round UI passed:' in log_raw
    assert b'Scripts have compiler errors.' not in log_raw and b'InvalidOperationException:' not in log_raw
    for name, digest in {**plan['inputs'], **plan['tools']}.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    project = work / 'movement-effects-unity'
    for row in plan['outputs']:
        assert sha((staged / 'staged' / row['path']).read_bytes()) == row['sha256'], row['path']
        assert sha((project / row['path'].removeprefix('unity/')).read_bytes()) == row['sha256'], row['path']
    screenshots = {}
    for name in ('current-sprite-containers.png', 'round-current-initial.png', 'round-current-restored.png', 'round-current-ugui.png'):
        screenshots[name] = sha((work / name).read_bytes())
    fixture = json.loads((work / 'sprite-containers-fixture.json').read_bytes())
    preparer = 'scripts/prepare_current_sprite_container_validation.py'
    recorder = 'scripts/record_current_sprite_container_validation.py'
    plan['validation'] = dict(required=True, status='passed', scope=inputs['scope'],
        sprites=len(fixture['sprites']), textures=len(fixture['textures']), mip_levels=sum(len(t['mips']) for t in fixture['textures']),
        result=result, result_sha256=sha(result_raw), log_sha256=sha(log_raw), screenshots=screenshots,
        template=inputs['template'], preparer=dict(path=preparer, sha256=sha((ROOT / preparer).read_bytes())),
        recorder=dict(path=recorder, sha256=sha((ROOT / recorder).read_bytes())),
        mode='D3D11 Unity PlayMode, hidden on internal display, muted, separate application identity and no user profile')
    shutdown = work / 'editor-shutdown.json'
    if shutdown.exists():
        plan['validation']['editor_shutdown'] = json.loads(shutdown.read_bytes())
    assert path.read_bytes() == raw
    path.write_bytes((json.dumps(plan, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Recorded successful Sprite container validation:', plan['validation']['sprites'], 'Sprites,', plan['validation']['mip_levels'], 'mips', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--staged', required=True, type=Path)
    args = parser.parse_args()
    record(args.work, args.staged)
