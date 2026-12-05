"""Install and record the complete tested native rebate take-page composition."""
import argparse
import hashlib
import json
import re
from pathlib import Path

from official_apk import ROOT, Apk
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_battle_hud import identity
from prepare_home_airship_rebate_confirmation import install

RECEIPT = ROOT / 'assets/reference/home-airship-rebate-takeflow-source-manifest.json'
SHARED = ('home-airship-rebate-take', 'home-airship-rebate-confirmation',
          'home-airship-rebate-introduction', 'home-award-appearance-navigation')


def check(rows):
    for path, digest in rows.items():
        if identity(ROOT / path)['sha256'] != digest:
            raise ValueError('Native rebate take flow changed: ' + path)


def award_item_use():
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    with Apk.current() as apk:
        obj = apk.asset('config_luban', '/item.g.bytes')
        raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        selected = {row['ClassId']: row['CanUse'] for row in constructors.table(raw, mapping['item'])
                    if row['ClassId'] in (16, 36000, 36100)}
        if set(selected) != {16, 36000, 36100} or any(selected.values()):
            raise ValueError('Bind the changed original rebate award use-button behavior')
        return dict(table=apk.provenance(obj), table_sha256=hashlib.sha256(raw).hexdigest(), can_use=selected,
            original_code=source.verify_code_files([code / 'common-source/Common/ItemInfo.cs', code / 'client-source/AwardPanel.cs']))


def record(work):
    result = json.loads((work / 'rebate-takeflow-result.json').read_bytes())
    if not result.get('passed'):
        raise ValueError('Complete the actual native take-page interaction first')
    tested = json.loads((work / 'rebate-takeflow-fixture-inputs.json').read_bytes())['inputs']
    outputs = json.loads((work / 'native-rebate-take/installed-outputs.json').read_bytes())
    check(tested); check(outputs)
    source = OfficialSource()
    tools = [identity(ROOT / path) for path in (
        'scripts/prepare_home_airship_rebate_takeflow.py',
        'scripts/prepare_rebate_takeflow_native_validation.py',
        'scripts/fixtures/rebate_takeflow_native_validation.cs',
        'scripts/test_rebate_confirmation_native.ps1')]
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        module_sources={**tested, **{row['path']: row['sha256'] for row in tools}}, installed_outputs=outputs,
        award_item_use=award_item_use(),
        shared_sources=[identity(ROOT / ('assets/reference/' + name + '-source-manifest.json')) for name in SHARED],
        scope='Complete original take page installed. Actual saved male/female profiles, native rule/formula/direct item children, confirmation countdown, failed save retry, committed awards and costume detail/try-on, incremental claims, stale-session closure and cold restoration verified in the full independent Unity project. Original confirmation-then-award-then-page closure and per-instance icon sound bindings retained. Airship entry/unlock and Windows Player remain pending.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_REBATE_TAKE_FLOW_RECORDED')


def verify():
    proof = json.loads(RECEIPT.read_bytes()); source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256):
        raise ValueError('Use the fixed original rebate take source')
    check(proof['module_sources']); check(proof['installed_outputs'])
    check(proof['award_item_use']['original_code'])
    for row in proof['shared_sources']:
        if identity(ROOT / row['path']) != row:
            raise ValueError('Shared native rebate source changed: ' + row['path'])
    print('CURRENT_REBATE_TAKE_FLOW_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify: verify()
    elif not args.work: parser.error('--work or --verify is required')
    elif args.install: install(args.work.resolve(), folder_name='native-rebate-take', result_name='rebate-takeflow-result.json')
    else: record(args.work.resolve())
