"""Bind an actual successful Unity dungeon-font probe and its viewed render to the plan."""
import argparse
import json
from pathlib import Path

from official_source import ROOT
from prepare_current_dungeon_sdf_font import FONT, PLAN
from refresh_current_home_tip_source_objects import sha, encode


def record(work):
    assert work.parent == ROOT / 'output/validation'
    raw = (work / PLAN).read_bytes()
    plan = json.loads(raw)
    preparation = json.loads((work / 'font-validation-preparation.json').read_bytes())
    assert preparation['plan_sha256'] == sha(raw)
    result = json.loads((work / 'font-unity-result.json').read_bytes())
    exit_record = json.loads((work / 'font-unity-exit.json').read_bytes())
    assert result['passed'] is True and not result['error'] and result['plan_sha256'] == sha(raw)
    assert exit_record['exit_code'] == 0 and exit_record['process_id'] > 0
    project = ROOT / preparation['project']
    assert Path(exit_record['project']).resolve() == project.resolve()
    log = (work / 'unity.log').read_text(encoding='utf-8', errors='replace')
    assert 'CURRENT_DUNGEON_FONT_PASSED' in log and log.count('CURRENT_DUNGEON_FONT_LABEL ') == 2
    assert 'error CS' not in log
    assert preparation['fixture_sha256'] == sha((work / 'font-fixture.json').read_bytes())
    visual = json.loads((work / 'font-visual-review.json').read_bytes())
    assert visual['passed'] is True and visual['image_sha256'] == sha((work / 'current-dungeon-font.png').read_bytes())
    for path, digest in {**plan['inputs'], **preparation['inputs'], **preparation['project_files']}.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    row, = plan['outputs']
    assert sha((ROOT / FONT).read_bytes()) == row['previous_sha256']
    assert sha((work / 'staged.asset').read_bytes()) == row['sha256']
    inputs = dict(preparation['inputs'])
    inputs.update(preparation['project_files'])
    for name in ('font-fixture.json', 'font-validation-preparation.json', 'font-unity-result.json',
                 'font-unity-exit.json', 'unity.log', 'current-dungeon-font.png', 'font-visual-review.json'):
        path = (work / name).relative_to(ROOT).as_posix()
        inputs[path] = sha((ROOT / path).read_bytes())
    path = Path(__file__).relative_to(ROOT).as_posix()
    inputs[path] = sha(Path(__file__).read_bytes())
    plan['validation'] = dict(status='passed', inputs=inputs, visual_review=visual,
        checks='Actual typed TMP_FontAsset import, current empty dynamic initial cache and 0x0 Alpha8 atlas, exact shared current Material/atlas instance; two original affected prefab TMP components, actual dungeon binary-language lookup, production WorldMultiLanguageText font replacement and repeat refresh, visible non-substituted glyph geometry and actual camera render; source font ownership/cache remain unchanged.')
    (work / PLAN).write_bytes(encode(plan))
    print('Recorded passed current dungeon font validation', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    record(args.work.resolve())
