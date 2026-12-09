"""Install the existing current story masks after validating the changed mask."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import zipfile

from inventory_resource_source_versions import sha
from official_source import OfficialSource, ROOT
from stage_current_story_mask_prefabs import RECEIPT


def install(work):
    assert work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    plan = json.loads((work / 'story-mask-prefabs-plan.json').read_bytes())
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    validation = json.loads((work / 'story-mask-validation-inputs.json').read_bytes())
    assert json.loads((work / 'story-mask-unity-exit.json').read_text('utf-8-sig'))['exit_code'] == 0
    log = (work / 'story-mask-unity.log').read_bytes()
    assert b'CURRENT_STORY_MASK_PREFABS_PASSED' in log and not re.search(rb'error CS\d+|Exception:|AssertionException', log)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    for name, digest in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for name, digest in validation.items():
        candidate = next((r for r in plan['outputs'] if r['path'] == name), None)
        assert sha((ROOT / (candidate['staged'] if candidate else name)).read_bytes()) == digest, name
    project = work / 'focused-unity'
    for row in plan['outputs']:
        assert row['path'] not in dirty and row['path'] + '.meta' not in dirty
        assert sha((ROOT / row['path']).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((ROOT / row['staged']).read_bytes()) == row['sha256']
        assert sha((project / Path(row['path']).relative_to('unity')).read_bytes()) == row['sha256']
    renders = []
    for name in ('current-story-mask-hint.png', 'current-story-mask-reopened.png'):
        raw = (work / name).read_bytes()
        assert raw.startswith(b'\x89PNG\r\n\x1a\n')
        renders.append(dict(name=name, sha256=sha(raw)))
    backup = work / 'story-mask-installed-preimages.zip'
    with zipfile.ZipFile(backup, 'x', zipfile.ZIP_DEFLATED) as archive:
        for row in plan['outputs']:
            for name in (row['path'], row['path'] + '.meta'):
                archive.write(ROOT / name, name)
    with zipfile.ZipFile(backup) as archive:
        assert archive.testzip() is None
        for row in plan['outputs']:
            assert sha(archive.read(row['path'])) == row['previous_sha256']
    for row in plan['outputs']:
        (ROOT / row['path']).write_bytes((ROOT / row['staged']).read_bytes())
    plan['validation'] = dict(result='CURRENT_STORY_MASK_PREFABS_PASSED', log_sha256=sha(log),
        inputs_sha256=sha((work / 'story-mask-validation-inputs.json').read_bytes()), renders=renders,
        scope='Changed native Mask import, exact root component structure, full/color masks, rounded hole mesh, Chinese hint glyphs, target raycast filter and movement, injected target/click-call pointers, reset/reopen, disabled instance cleanup and host subscription release. Actual camera renders inspected before installation. Full chapter/window integration remains with its owning flow.')
    plan['tools'] = [dict(path=name, sha256=sha((ROOT / name).read_bytes())) for name in (
        Path(__file__).relative_to(ROOT).as_posix(), 'scripts/prepare_current_story_mask_validation.py',
        'scripts/test_current_story_mask_unity.ps1', 'scripts/fixtures/current_story_mask_validation.cs')]
    plan['installed'] = True
    (ROOT / RECEIPT).write_bytes((json.dumps(plan, ensure_ascii=False, indent=2) + '\n').encode())
    print('Installed the two existing current story masks.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    install(parser.parse_args().work.resolve())
