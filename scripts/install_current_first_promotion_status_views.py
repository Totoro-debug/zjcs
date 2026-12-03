"""Install staged current status hierarchies only after actual runtime and visual checks."""
import argparse
import json
from pathlib import Path

from official_apk import ROOT
from refresh_current_battle_bgm_assets import encode, sha

RECEIPT = 'assets/reference/battle-animation/current-first-promotion-status-view-hierarchies-source-manifest.json'


def install(work, validation_path, receipt_path=RECEIPT):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert validation_path.resolve().is_relative_to(work.resolve())
    assert Path(receipt_path).parent.as_posix() == 'assets/reference/battle-animation'
    assert Path(receipt_path).name.endswith('-source-manifest.json')
    assert not (ROOT / receipt_path).exists()
    plan_raw = (work / 'current-first-promotion-status-view-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    validation = json.loads(validation_path.read_bytes())
    assert plan['validation_required'] and not plan['installed'] and plan['outputs']
    assert validation['completed'] and validation['plan_sha256'] == sha(plan_raw)
    assert validation['exit']['exit_code'] == 0 and validation['result']['completed'] and validation['result']['errors'] == 0
    assert validation['result']['ids'] == [r['id'] for r in plan['outputs']]
    review = validation['visual_review']
    assert review['completed']
    screenshots = {r['path']: r['sha256'] for r in validation['screenshots']}
    assert {r['path'] for r in review['reviewed_screenshots']} == set(screenshots)
    for row in review['reviewed_screenshots']:
        assert row['sha256'] == screenshots[row['path']] and sha((ROOT / row['path']).read_bytes()) == row['sha256']
    inputs = dict(plan['inputs'])
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for path, digest in validation['overlay']['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
        inputs[path] = digest
    inputs['scripts/install_current_first_promotion_status_views.py'] = sha(Path(__file__).read_bytes())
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
    dependencies = []
    for row in plan.get('dependencies', []):
        path = row['path']
        assert row['previous_sha256'] is None and not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        for suffix, digest in (('', row['sha256']), ('.meta', row['meta_sha256'])):
            payload = (ROOT / (row['staged'] + suffix)).read_bytes()
            assert sha(payload) == digest
            assert validation['overlay']['dependency_overlays'][path + suffix] == digest
            payloads[path + suffix] = payload
        output = dict(row); output.pop('staged')
        dependencies.append(output)
    catalog_path = 'unity/Assets/Game/Resources/Combat/first-promotion-statuses.json'
    catalog_raw = (ROOT / catalog_path).read_bytes()
    assert sha(catalog_raw) == validation['overlay']['inputs'][catalog_path]
    catalog = json.loads(catalog_raw)
    migrated = {r['id'] for r in plan['outputs']}
    assert migrated <= {r['id'] for r in catalog['graphs']}
    for row in catalog['graphs']:
        if row['id'] in migrated:
            assert 'viewManifest' not in row
            row['viewManifest'] = plan['manifest']
    catalog_sources = []
    if all(row.get('viewManifest') == plan['manifest'] for row in catalog['graphs']):
        bound = {row['id']: row for row in outputs}
        for prior_path in (
                'assets/reference/battle-animation/current-first-promotion-status-view-hierarchies-source-manifest.json',
                'assets/reference/battle-animation/current-first-promotion-shield-status-views-source-manifest.json'):
            prior_raw = (ROOT / prior_path).read_bytes()
            prior = json.loads(prior_raw)
            assert prior['manifest'] == plan['manifest'] and prior['validation']['completed']
            assert prior['validation']['exit']['exit_code'] == 0
            inputs[prior_path] = sha(prior_raw)
            catalog_sources.append(dict(path=prior_path, sha256=sha(prior_raw)))
            for row in prior['outputs']:
                assert row['id'] not in bound and sha((ROOT / row['path']).read_bytes()) == row['sha256']
                bound[row['id']] = row
        assert set(bound) == {row['id'] for row in catalog['graphs']}
        for row in catalog['graphs']:
            assert bound[row['id']]['path'].split('/Resources/', 1)[1].removesuffix('.prefab') == row['resource']
        catalog['manifest'] = plan['manifest']
    catalog_payload = encode(catalog)
    # Provenance-only annotations leave every runtime lookup exactly intact.
    assert [(r['id'], r['resource']) for r in json.loads(catalog_raw)['graphs']] == [
        (r['id'], r['resource']) for r in json.loads(catalog_payload)['graphs']]
    payloads[catalog_path] = catalog_payload
    catalog_output = dict(path=catalog_path, previous_sha256=sha(catalog_raw), sha256=sha(catalog_payload),
        meta_sha256=sha((ROOT / (catalog_path + '.meta')).read_bytes()),
        operation='Record the current view manifest on migrated entries; update the catalog manifest after authenticating every existing status view. Preserve all runtime IDs/resource paths.')
    receipt = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'], inputs=inputs,
        outputs=outputs, pending=plan['pending'], schemas=plan['schemas'],
        historical_compatible_schemas=plan['historical_compatible_schemas'], validation_required=True,
        validation=validation, catalog=catalog_output, required_dependencies=dependencies,
        runtime_ports=[dict(path=p, sha256=digest) for p, digest in inputs.items()
            if p.startswith('unity/Assets/Game/Runtime/') and p.endswith('.cs')],
        completed_status_catalog=dict(path=catalog_path, sha256=sha(catalog_payload),
            ids=[r['id'] for r in catalog['graphs']], prior_sources=catalog_sources) if catalog_sources else None,
        operation='Replace only existing first-promotion status prefab hierarchies with the exact current original child view and complete managed registry. Preserve existing document IDs, GUIDs, legacy components and actual local dependency aliases, except officially removed empty fields. Require actual staged-prefab managed-reference deserialization, production view/native playable execution, forbid/restart, unload and native renderer captures before installation. Unsupported event types and changed dependency objects remain separate pending scopes; no unused asset converted.')
    for path, payload in payloads.items():
        (ROOT / path).write_bytes(payload)
    (ROOT / receipt_path).write_bytes(encode(receipt))
    print('Installed actual-validated current status hierarchies:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--validation', required=True, type=Path)
    parser.add_argument('--receipt', default=RECEIPT, help='New battle-animation source receipt; existing receipts are never overwritten.')
    args = parser.parse_args()
    install(args.work.resolve(), args.validation.resolve(), args.receipt)
