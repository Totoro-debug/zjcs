"""Record the tested shared native award-to-appearance window bindings."""
import argparse
import json
from pathlib import Path

from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity

RECEIPT = ROOT / 'assets/reference/home-award-appearance-navigation-source-manifest.json'
SHARED = ('home-award-panel-current', 'home-appearance-item-native',
          'home-appearance-detail-native', 'appearance-preview-native')


def check_hashes(rows):
    for path, digest in rows.items():
        if identity(ROOT / path)['sha256'] != digest:
            raise ValueError('Native award navigation input changed: ' + path)


def record(work):
    result = json.loads((work / 'rebate-awardnavigation-result.json').read_bytes())
    if not result.get('passed') or result.get('checks', 0) < 67:
        raise ValueError('Complete the actual award navigation and active disposal first')
    tested = json.loads((work / 'rebate-awardnavigation-fixture-inputs.json').read_bytes())['inputs']
    check_hashes(tested)
    source = OfficialSource()
    shared = [identity(ROOT / ('assets/reference/' + name + '-source-manifest.json')) for name in SHARED]
    tools = [identity(ROOT / path) for path in (
        'scripts/prepare_home_award_navigation.py',
        'scripts/prepare_rebate_awardnavigation_native_validation.py',
        'scripts/fixtures/rebate_awardnavigation_native_validation.cs',
        'scripts/test_rebate_confirmation_native.ps1')]
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
                 module_sources={**tested, **{row['path']: row['sha256'] for row in tools}},
                 shared_sources=shared,
                 scope='Original award factory icons enter native costume details and preview with actual committed cash rebate rewards. Both saved body types, rejection, initialization callbacks, nested native windows, animation changes, active disposal and unchanged cold ownership verified in the full independent Unity project. Full take/confirmation, Airship entries and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_AWARD_APPEARANCE_NAVIGATION_RECORDED')


def verify():
    proof = json.loads(RECEIPT.read_bytes()); source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Use the fixed original award appearance sources')
    check_hashes(proof['module_sources'])
    for row in proof['shared_sources']:
        if identity(ROOT / row['path']) != row:
            raise ValueError('Shared native award source changed: ' + row['path'])
    print('CURRENT_AWARD_APPEARANCE_NAVIGATION_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify: verify()
    elif args.work: record(args.work.resolve())
    else: parser.error('--work or --verify is required')
