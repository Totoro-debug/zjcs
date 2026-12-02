"""Record successful complete-mip import, rendering and native particle replay."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT
from official_source import OfficialSource


TEXTURES = 'assets/reference/current-multi-mip-material-textures-source-manifest.json'
MATERIALS = 'assets/reference/current-multi-mip-materials-source-manifest.json'
RECEIPT = 'assets/reference/current-material-mip-validation-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def record(work, visual_inspected):
    source = OfficialSource()
    work = work.resolve()
    assert visual_inspected and work.parent == (ROOT / 'output/validation').resolve()
    assert (work / '.zjcs-validation.json').is_file() and not (ROOT / RECEIPT).exists()
    textures = json.loads((ROOT / TEXTURES).read_bytes())
    materials = json.loads((ROOT / MATERIALS).read_bytes())
    assert textures['manifest'] == materials['manifest'] == source.version
    assert textures['apk_sha256'] == materials['apk_sha256'] == source.apk_sha256
    assert textures['validation_required'] and len(textures['outputs']) == 6 and len(materials['outputs']) == 7 and not materials['pending']
    previous = {r['path']: r['previous_sha256'] for r in materials['outputs']}
    inputs = {}
    for proof in (textures, materials):
        for path, digest in proof['inputs'].items():
            raw = (ROOT / path).read_bytes()
            if sha(raw) != digest:
                assert previous.get(path) == digest, ('Source input changed', path)
                historical = subprocess.check_output(['git', 'show', 'HEAD:' + path], cwd=ROOT)
                lf = historical.replace(b'\r\n', b'\n')
                assert digest in (sha(historical), sha(lf), sha(lf.replace(b'\n', b'\r\n')))
            else:
                inputs[path] = digest
    preparation = json.loads((work / 'material-mip-validation-inputs.json').read_bytes())
    assert sha((ROOT / TEXTURES).read_bytes()) == preparation['texture_receipt_sha256']
    assert sha((ROOT / MATERIALS).read_bytes()) == preparation['material_receipt_sha256']
    assert sha((work / 'material-mip-fixture.json').read_bytes()) == preparation['fixture_sha256']
    for path, digest in preparation['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
        inputs[path] = digest
    fixture = json.loads((work / 'material-mip-fixture.json').read_bytes())
    assert len(fixture['textures']) == 6 and sum(len(r['mips']) for r in fixture['textures']) == 57
    assert len(preparation['particles']) == len(fixture['particles']) == 5
    for particle in preparation['particles']:
        assert sha((work / 'unity-project' / particle['path']).read_bytes()) == particle['sha256']
    result_raw = (work / 'material-mip-result.json').read_bytes()
    result = json.loads(result_raw)
    exit_result = json.loads((work / 'unity-exit.json').read_text(encoding='utf-8-sig'))
    assert exit_result['ExitCode'] == 0 and result['passed'] and not result['error']
    assert (result['textures'], result['mips'], result['materials'], result['particles'], result['lifecycleChecks']) == (6, 57, 7, 5, 10)
    assert result['visibleMaterialPixels'] > 28 and result['visibleParticlePixels'] > 20
    outputs = textures['outputs'] + materials['outputs']
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    renders = json.loads((work / 'selected-render-evidence.json').read_bytes())
    assert len(renders) == 12 and all(row['pixels'] > 4 for row in renders)
    images = [dict(kind=row['kind'], index=row['index'], sha256=sha(Path(row['path']).read_bytes()), visible_pixels=row['pixels']) for row in renders]
    for path in (TEXTURES, MATERIALS, 'scripts/record_current_material_mip_validation.py',
                 'scripts/prepare_current_material_mip_validation.py', 'scripts/prepare_current_hud_images_validation.py',
                 'scripts/fixtures/current_material_mip_validation.cs', 'scripts/unity_internal_display.ps1'):
        inputs[path] = sha((ROOT / path).read_bytes())
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=r['path'], sha256=r['sha256'], meta_sha256=r['meta_sha256']) for r in outputs],
        validation=dict(passed=True, unity_exit=exit_result, result_sha256=sha(result_raw), counts=result,
            fixture_sha256=preparation['fixture_sha256'], fixture_generator=preparation['generator'],
            native_particles=preparation['particles'], render_hashes=images,
            contact_sheet_sha256=sha((work / 'material-mip-contact.png').read_bytes()), visual_inspected=True,
            scope='Exact GPU bytes for all 57 mips and sampler/import properties; seven current Materials compile and render; five original native ParticleSystem nodes emit, clear and reactivate. Source delay/lifetime determine sample times, with simulation paused during capture. Actual rendered output visually inspected. No complete profession/dungeon panel or user-save scope.'),
        operation='Validate the PNG-to-native texture container changes used by the seven existing Materials. Preserve complete official mip chains and record the exact installed source receipts and payloads. The original particle components remain intact apart from the explicitly recorded parent-PPtr isolation. Run silently in an isolated project through the internal-display launcher; no real input, user profiles or system display changes.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Recorded passed Material container validation: 6 textures, 57 mips, 7 Materials, 5 native particle systems', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--visual-inspected', action='store_true')
    args = parser.parse_args()
    record(args.work, args.visual_inspected)
