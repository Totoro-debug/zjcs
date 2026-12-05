"""Authenticate the completed dungeon Common Sprite import/GPU/render check."""
import argparse
import json
from pathlib import Path

from official_source import ROOT
from refresh_current_home_tip_source_objects import encode, sha


def record(work):
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').exists()
    path = work / 'sprite-plan.json'
    raw = path.read_bytes()
    plan = json.loads(raw)
    preparation = json.loads((work / 'common-sprite-validation-preparation.json').read_bytes())
    result = json.loads((work / 'common-sprite-unity-result.json').read_bytes())
    exit_info = json.loads((work / 'common-sprite-unity-exit.json').read_text(encoding='utf-8-sig'))
    review = json.loads((work / 'common-sprite-visual-review.json').read_bytes())
    assert plan['validation'] == dict(required=True, status='pending')
    assert preparation['plan_sha256'] == result['plan_sha256'] == sha(raw)
    assert result['passed'] and not result['error'] and exit_info['exit_code'] == 0
    assert Path(exit_info['project']).resolve() == (ROOT / preparation['project']).resolve()
    assert sha((work / 'common-sprites-fixture.json').read_bytes()) == preparation['fixture_sha256']
    assert len(plan['sprites']) == 12 and len(plan['textures']) == 2
    for name, digest in {**plan['inputs'], **plan['tools'], **preparation['inputs']}.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for name, digest in preparation['installed'].items():
        assert sha((ROOT / preparation['project'] / name).read_bytes()) == digest, name
    for row in plan['outputs']:
        assert sha((work / 'staged' / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
    log = (work / 'unity.log').read_bytes()
    assert b'CURRENT_DUNGEON_COMMON_SPRITES_PASSED' in log
    assert b'12 native Sprites, 2 complete textures' in log
    assert b'original geometry/UV/physics and exact GPU mip bytes' in log
    assert b'error CS' not in log and b'Scripts have compiler errors.' not in log
    screenshot = work / 'current-dungeon-common-sprites.png'
    assert review['completed'] and review['sha256'] == sha(screenshot.read_bytes())
    plan['validation'] = dict(required=True, status='passed', scope=preparation['scope'],
        sprites=12, textures=2, mip_levels=sum(len(row['mips']) for row in plan['textures']),
        result=result, exit=exit_info, log_sha256=sha(log),
        screenshot=dict(path=screenshot.relative_to(ROOT).as_posix(), sha256=sha(screenshot.read_bytes())),
        visual_review=review, inputs=preparation['inputs'],
        preparation_sha256=sha((work / 'common-sprite-validation-preparation.json').read_bytes()))
    helper = Path(__file__).relative_to(ROOT).as_posix()
    plan['tools'][helper] = sha(Path(__file__).read_bytes())
    assert path.read_bytes() == raw
    path.write_bytes(encode(plan))
    print('Authenticated twelve Sprite geometries and two complete GPU mip inputs', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    record(parser.parse_args().work.resolve())
