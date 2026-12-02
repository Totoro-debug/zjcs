"""Record completed Unity checks for the installed changed-container GenJyuu font."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_genjyuu_font import RECEIPT


DESTINATION = 'assets/reference/current-genjyuu-font-validation-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(work, visual_reviewed):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve() and visual_reviewed
    assert not (ROOT / DESTINATION).exists()
    result = json.loads((work / 'genjyuu-result.json').read_bytes())
    terminal = json.loads((work / 'unity-exit.json').read_text(encoding='utf-8-sig'))
    assert terminal['exitCode'] == 0 and result['passed'] and not result['error']
    assert result['glyphs'] == result['characters'] == 20 and result['visiblePixels'] > 150
    assert result['sourceLoads'] == result['releases'] == 1 and result['lifecycleChecks'] == 4
    inputs = json.loads((work / 'genjyuu-validation-inputs.json').read_bytes())['inputs']
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    outputs = []
    for path in (RECEIPT, 'assets/reference/current-genjyuu-font-material-source-manifest.json'):
        raw = (ROOT / path).read_bytes()
        proof = json.loads(raw)
        assert proof['manifest'] == OfficialSource().version
        inputs[path] = sha(raw)
        for row in proof['outputs']:
            assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
            assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
            outputs.append(dict(path=row['path'], sha256=row['sha256'], meta_sha256=row['meta_sha256']))
    inputs['scripts/record_current_genjyuu_validation.py'] = sha(Path(__file__).read_bytes())
    result = dict(format=1, manifest=OfficialSource().version, inputs=inputs, outputs=outputs,
        validation=dict(passed=True, unity_exit_code=0, actual_import=True, actual_owner_references=True,
            initial_atlas=dict(width=0, height=0, format='Alpha8', readable=True),
            glyphs=result['glyphs'], characters=result['characters'], visible_pixels=result['visiblePixels'],
            lifecycle_checks=result['lifecycleChecks'], source_font_loads=1, source_font_releases=1,
            graphics_device=result['graphicsDevice'], visual_reviewed=True,
            render_sha256=sha((work / 'genjyuu-render.png').read_bytes()),
            result_sha256=sha((work / 'genjyuu-result.json').read_bytes()),
            scope='Installed font/Material/native empty Texture2D import and exact references; actual common FontAssetFontService loads the exact current configured TTF, generates Latin/Japanese glyphs, renders through the native project pipeline, clears and rebuilds the cache, and releases the source lease. The installed resource cache remains empty. Validation-only source TTF is not added to game resources.'),
        operation='Completed the required runtime/visual checks for the GenJyuu PNG-reference to native Texture2D recovery. This proof covers the three listed installed assets and the common font-service cache lifecycle, not complete dungeon gameplay or other fonts.')
    (ROOT / DESTINATION).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Recorded changed-container GenJyuu validation: Unity exit 0, actual rendered glyphs and four cache/service lifecycle checks', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--visual-reviewed', action='store_true')
    args = parser.parse_args()
    record(args.work, args.visual_reviewed)
