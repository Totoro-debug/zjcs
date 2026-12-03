"""Install current original prefab component removals after actual validation."""
import argparse
import json
from pathlib import Path

from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha

RECEIPT = 'assets/reference/current-partner-detail-prefab-components-source-manifest.json'


def install(work, validation_path):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert validation_path.resolve().is_relative_to(work.resolve())
    assert not (ROOT / RECEIPT).exists()
    plan_raw = (work / 'current-partner-detail-prefab-format-change-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    validation = json.loads(validation_path.read_bytes())
    assert plan['validation_required'] and not plan['installed'] and plan['outputs']
    assert validation['completed'] and validation['plan_sha256'] == sha(plan_raw)
    assert validation['exit']['exit_code'] == 0 and validation['result']['completed']
    expected = {r['path'].removeprefix('unity/') for r in plan['outputs']}
    assert set(validation['result']['prefabs']) == expected
    review = validation['visual_review']
    assert review['completed']
    screenshots = {r['path']: r['sha256'] for r in validation['screenshots']}
    assert {r['path'] for r in review['reviewed_screenshots']} == set(screenshots)
    for row in review['reviewed_screenshots']:
        assert row['sha256'] == screenshots[row['path']]
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    inputs = dict(plan['inputs'])
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for path, digest in validation['overlay']['fixture_inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
        inputs[path] = digest
    previous = json.loads((ROOT / validation['overlay']['workspace'] / 'partner-packet-validation-overlay.json').read_bytes())
    for path, row in previous['runtime_inputs'].items():
        assert sha((ROOT / path).read_bytes()) == row['sha256']
        inputs[path] = row['sha256']
    payloads, outputs = {}, []
    for row in plan['outputs']:
        path = row['path']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        payload = (ROOT / row['staged']).read_bytes()
        assert sha(payload) == row['sha256']
        payloads[path] = payload
        output = dict(row)
        output.pop('staged')
        outputs.append(output)
    inputs['scripts/install_current_partner_detail_prefab_components.py'] = sha(Path(__file__).read_bytes())
    other_path = 'assets/reference/current-relocated-partner-prefab-materials-source-manifest.json'
    other_raw = (ROOT / other_path).read_bytes()
    other = json.loads(other_raw)
    assert other['manifest'] == plan['manifest'] and other['apk_sha256'] == plan['apk_sha256']
    assert {r['path'] for r in other['outputs']} == {r['path'] for r in plan['pending']}
    for row in other['outputs']:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    inputs[other_path] = sha(other_raw)
    result = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'], inputs=inputs,
        outputs=outputs, other_prefab_bindings=dict(receipt=other_path, sha256=sha(other_raw),
            paths=[r['path'] for r in other['outputs']]), schemas=plan['schemas'], validation_required=True,
        validation=validation,
        operation='Migrate only the existing partner detail prefab hierarchies whose complete current native inputs remove one obsolete Bloom component and no other native field or reference changes. Preserve local IDs, GUIDs, every other serialized document and explicit offline bootstrap. Actual original-loader rendering, animation, live click and texture release checked before installation; all actual captures visually reviewed. Other changed prefabs remain pending separately.')
    for path, payload in payloads.items():
        (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Installed validated current partner detail prefabs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--validation', required=True, type=Path)
    args = parser.parse_args()
    install(args.work.resolve(), args.validation.resolve())
