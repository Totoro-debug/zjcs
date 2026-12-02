"""Install staged partner packets only after authenticated runtime and visual checks."""
import argparse
import json
from pathlib import Path

from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha


RECEIPT = 'assets/reference/current-partner-detail-format-changes-source-manifest.json'


def install(work, validation_path):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert validation_path.resolve().is_relative_to(work.resolve())
    assert not (ROOT / RECEIPT).exists()
    plan_raw = (work / 'current-partner-detail-format-change-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    validation = json.loads(validation_path.read_bytes())
    assert plan['validation_required'] and not plan['installed'] and plan['outputs']
    assert validation['completed'] and validation['plan_sha256'] == sha(plan_raw)
    assert validation['exit']['exit_code'] == 0 and validation['result']['completed']
    expected = {r['wrapper_path'].removeprefix('unity/') for r in plan['outputs']}
    assert set(validation['result']['packets']) == expected
    review = validation['visual_review']
    assert review['completed'] and review['reviewed_screenshots']
    screenshots = {r['path']: r['sha256'] for r in validation['screenshots']}
    reviewed_models = set()
    for row in review['reviewed_screenshots']:
        assert row['path'] in screenshots and row['sha256'] == screenshots[row['path']]
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        reviewed_models.add(int(row['npc_id']))
    assert reviewed_models <= set(validation['result']['models'])
    visually_covered = {row['wrapper'] for row in validation['result']['observations']
        if row['npc_id'] in reviewed_models}
    assert visually_covered == expected, 'Review actual captures covering every changed packet'
    inputs = dict(plan['inputs'])
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    payloads = {}
    for row in plan['outputs']:
        path = row['path']
        assert sha((ROOT / path).read_bytes()) == row['previous_sha256']
        assert sha((ROOT / (path + '.meta')).read_bytes()) == row['meta_sha256']
        assert sha((ROOT / row['wrapper_path']).read_bytes()) == row['wrapper_sha256']
        payload = (ROOT / row['staged']).read_bytes()
        assert sha(payload) == row['sha256']
        payloads[path] = payload
    for path in ('scripts/install_current_partner_detail_format_changes.py',
            'scripts/prepare_current_partner_detail_format_validation.py',
            'scripts/fixtures/current_partner_detail_packet_format_evidence.cs'):
        inputs[path] = sha((ROOT / path).read_bytes())
    for path, record in validation['overlay'].get('runtime_inputs', {}).items():
        assert sha((ROOT / path).read_bytes()) == record['sha256'], path
        inputs[path] = record['sha256']
    outputs = []
    for row in plan['outputs']:
        output = dict(row)
        output.pop('staged')
        outputs.append(output)
    result = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'],
        inputs=inputs, outputs=outputs, sources=plan['sources'], schemas=plan['schemas'],
        validation_required=True, validation=validation,
        operation='Replace only the existing changed-layout partner-detail packets after original-prefab Play Mode validation and review of actual model captures. Consume the full current base skeleton/atlas and only already-used split inputs. Preserve original paths, packet identity/consumer compatibility labels, GUIDs and metadata. Newly unused split assets and atlas textures are not converted; the affected existing model selections must load, animate, render, close and release their actual texture dependencies.')
    for path, payload in payloads.items():
        (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Installed validated changed-layout partner packets:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--validation', type=Path, required=True)
    args = parser.parse_args()
    install(args.work.resolve(), args.validation.resolve())
