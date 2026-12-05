"""Extract the original rebate entry records and confirmed permanent local gates."""
import argparse
import hashlib
import json
import re
import uuid
from pathlib import Path

from official_apk import ROOT, Apk
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_battle_hud import identity

DATA = 'unity/Assets/Game/Resources/HomeAirship/Rebate/rebate-entry-config.json'
RECEIPT = ROOT / 'assets/reference/home-rebate-entry-state-source-manifest.json'


def extract():
    source = OfficialSource(); code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    mapping = {name.rsplit('/', 1)[-1]: kind for kind, name in re.findall(
        r'new (Tb\w+)\(loader\("([^"]+)"\)\)', constructors.source('Tables'))}
    rows, tables = {}, {}
    with Apk.current() as apk:
        for name in ('function_limit', 'conditions', 'activity_entry', 'activity_recommend', 'activity_airship_banner'):
            obj = apk.asset('config_luban', '/' + name + '.g.bytes')
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            rows[name] = constructors.table(raw, mapping[name])
            tables[name] = dict(source=apk.provenance(obj), sha256=hashlib.sha256(raw).hexdigest(), constructor=mapping[name])
    conditions = {row['ClassId']: row['Condition'] for row in rows['conditions']}
    selected = {}
    def kind(key, visiting=()):
        if key in visiting: raise ValueError('Cyclic original entry condition')
        node = conditions[key]; selected[key] = node
        if node['_type'] in ('RegionCodeCondition', 'ReleaseTypeCondition'): return 'environment'
        if node['_type'] in ('MapUnlockCondition', 'LevelCondition'): return 'personal'
        if node['_type'] == 'CompositeAndCondition':
            kinds = {kind(child, visiting + (key,)) for child in node['Ids']}
            if len(kinds) == 1: return kinds.pop()
        raise ValueError('Review the changed original rebate entry gate: ' + str(key))
    entries = []
    for entry_type, function in ((7, 74), (17, 103)):
        entry, = [row for row in rows['activity_entry'] if (row['ActivityType'], row['Id']) == (entry_type, 0)]
        limit, = [row for row in rows['function_limit'] if (row['Type'], row['Key0'], row['Key1']) == (function, 0, 0)]
        if limit['Condition']['_type'] != 'CompositeAndCondition': raise ValueError('Review the original rebate gate order')
        personal, environment = [], []
        for key in limit['Condition']['Ids']:
            (personal if kind(key) == 'personal' else environment).append(key)
        if entry_type == 17 and environment: raise ValueError('Review the changed original take environment')
        entries.append(dict(**entry, FunctionType=function, PersonalConditionIds=personal,
            OriginalFunctionLimit=limit, EnvironmentConditionIds=environment,
            HasBanner=any((row['EntryType'], row['Id']) == (entry_type, 0) for row in rows['activity_airship_banner'])))
    data = dict(manifest=source.version, Entries=entries,
        Conditions=[dict(ClassId=key, Condition=value) for key, value in selected.items()],
        Recommendations=[row for row in rows['activity_recommend'] if row['ActivityEntryType'] in (7, 17)])
    originals = source.verify_code_files([code / 'client-source' / (name + '.cs') for name in (
        'ActivityEntryTopUpRebateHandler', 'ActivityEntryTopUpRebateClicker', 'ActivityEntryTopUpRebateItem',
        'ActivityEntryPayRebateHandler', 'ActivityEntryPayRebateClicker', 'ActivityEntryPayRebateRedDotAgent')]
        + [code / 'common-source/Common' / (name + '.cs') for name in ('ReleaseTypeCondition', 'ReleaseType')])
    return data, dict(manifest=source.version, apk_sha256=source.apk_sha256, tables=tables, original_code=originals,
        adaptations=['Keep the original personal condition IDs, entry order/category, native paths and banner membership.',
            'The confirmed permanent local introduction replaces its former regional/AdvanceTest distribution filter and region deadlines. Preserve the complete original gate in the payload; leave the shared global condition catalog unchanged.',
            'Take availability and its original always-on red dot follow actual unclaimed voucher or appearance differences; both entries have no server end date.'])


def build(work):
    data, proof = extract(); folder = work / 'rebate-entry-state'; folder.mkdir(exist_ok=True)
    raw = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()
    (folder / 'rebate-entry-config.json').write_bytes(raw)
    target = ROOT / DATA; target.write_bytes(raw)
    metadata = 'fileFormatVersion: 2\nguid: ' + uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs:' + DATA).hex + '\nTextScriptImporter:\n  externalObjects: {}\n'
    Path(str(target) + '.meta').write_text(metadata, 'utf8', newline='\n')
    proof['configuration'] = [identity(target), identity(Path(str(target) + '.meta'))]
    (folder / 'source-manifest.json').write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_REBATE_ENTRY_STATE_DATA_PREPARED')


def record(work):
    proof = json.loads((work / 'rebate-entry-state/source-manifest.json').read_bytes())
    result = json.loads((work / 'rebate-entrystate-result.json').read_bytes())
    if not result.get('passed'): raise ValueError('Verify the actual saved-profile rebate entry state first')
    inputs = json.loads((work / 'rebate-entrystate-fixture-inputs.json').read_bytes())['inputs']
    for path, digest in inputs.items():
        if identity(ROOT / path)['sha256'] != digest: raise ValueError('The tested entry input changed: ' + path)
    for row in proof['configuration']:
        if identity(ROOT / row['path']) != row: raise ValueError('The selected entry configuration changed')
    tools = [identity(ROOT / path) for path in ('scripts/prepare_home_rebate_entry_state.py',
        'scripts/prepare_rebate_entrystate_native_validation.py', 'scripts/fixtures/rebate_entrystate_native_validation.cs')]
    proof['module_sources'] = {**inputs, **{row['path']: row['sha256'] for row in tools}}
    proof['scope'] = 'Original rebate entry configuration and shared live personal/pending state verified against actual isolated profiles and cash transactions. Native entry/panel assets, production menu/billboard wiring and Windows Player remain pending.'
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('CURRENT_REBATE_ENTRY_STATE_RECORDED')


def verify():
    proof = json.loads(RECEIPT.read_bytes()); source = OfficialSource()
    if (proof['manifest'], proof['apk_sha256']) != (source.version, source.apk_sha256): raise ValueError('Use the fixed rebate entry source')
    for field in ('module_sources', 'original_code'):
        for path, digest in proof[field].items():
            if identity(ROOT / path)['sha256'] != digest: raise ValueError('Rebate entry source changed: ' + path)
    for row in proof['configuration']:
        if identity(ROOT / row['path']) != row: raise ValueError('Rebate entry configuration changed')
    print('CURRENT_REBATE_ENTRY_STATE_VERIFIED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify: verify()
    elif not args.work: parser.error('--work or --verify is required')
    elif args.record: record(args.work.resolve())
    else: build(args.work.resolve())
