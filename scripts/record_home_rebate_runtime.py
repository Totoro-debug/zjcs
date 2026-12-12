"""Record only the actual full-source Home rebate inputs exercised by Unity."""
from official_source import current_version
import argparse
import hashlib
import json
from pathlib import Path
from official_apk import ROOT

RECEIPT = ROOT / 'assets/reference/home-rebate-runtime-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    proof = json.loads(RECEIPT.read_bytes())
    for field in ('tested_sources', 'shared_sources', 'tools'):
        for relative, digest in proof[field].items():
            if sha(ROOT / relative) != digest:
                raise ValueError('The actual Home rebate source changed: ' + relative)
    print('HOME_REBATE_RUNTIME_VERIFIED', flush=True)


def record(work, run):
    result = json.loads((run / 'airship-result.json').read_bytes())
    if not result.get('passed') or result.get('scope') != 'rebate':
        raise ValueError('Complete the actual Home rebate route first')
    if not json.loads((work / 'rebate-entries-result.json').read_bytes()).get('passed'):
        raise ValueError('Complete the native activity graph/list regression first')
    inputs = json.loads((work / 'rebate-entries-fixture-inputs.json').read_bytes())['inputs']
    project = work / 'source/unity'
    for relative, digest in inputs.items():
        if sha(ROOT / relative) != digest:
            raise ValueError('The tested source changed: ' + relative)
        if relative.startswith('unity/') and sha(project / Path(relative).relative_to('unity')) != digest:
            raise ValueError('The full source project input changed: ' + relative)
    for frame in ('rebate-01-home-introduction', 'rebate-02-menu-recommendation',
                  'rebate-03-native-award', 'rebate-04-airship-banner'):
        if not (run / (frame + '.png')).is_file():
            raise ValueError('Missing actual rendered frame: ' + frame)
    page = 'unity/Assets/Game/Runtime/Official/PayRebatePageUI/PayRebatePageContent.cs'
    for name in ('home-airship-rebate-takeflow', 'home-airship-rebate-take', 'home-airship-rebate-introduction'):
        path = ROOT / ('assets/reference/' + name + '-source-manifest.json')
        raw = path.read_bytes()
        previous = json.loads(raw)
        if page not in previous['module_sources'] or inputs.get(page) != sha(ROOT / page):
            raise ValueError('Require the actually exercised shared rebate page source')
        previous['module_sources'][page] = inputs[page]
        previous['native_home_integration'] = dict(source_manifest=RECEIPT.relative_to(ROOT).as_posix(),
            scope='The shared rule currency argument now resolves with the owning original popup catalog; actual Home introduction and take/claim routes exercised together.')
        text = json.dumps(previous, ensure_ascii=False, indent=2) + '\n'
        path.write_bytes(text.replace('\n', '\r\n').encode('utf8') if b'\r\n' in raw else text.encode('utf8'))
    shared = ['home-rebate-entry-state', 'home-rebate-entries-native', 'home-activity-entry-tip-graph',
              'home-airship-rebate-introduction', 'home-airship-rebate-takeflow', 'home-airship-banner-assets',
              'home-airship-activity-banner-native']
    shared_paths = ['assets/reference/' + name + '-source-manifest.json' for name in shared]
    tools = ['scripts/record_home_rebate_runtime.py', 'scripts/test_home_airship_runtime.ps1']
    proof = dict(manifest=current_version(), tested_sources=inputs,
        shared_sources={path: sha(ROOT / path) for path in shared_paths},
        tools={path: sha(ROOT / path) for path in tools},
        scope='Actual full-source Home scene, native right-side activity slot, live function-menu recommendation, original Activity graph, original overview/introduction/pay-detail/take/three-second-confirmation/award chain, durable cash and incremental claim with both costumes once, native Airship banner rotation/world click, cold reload and exit with an open native page. Windows Player and other Airship activities remain pending.')
    RECEIPT.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_REBATE_RUNTIME_RECORDED', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path)
    parser.add_argument('--run', type=Path)
    parser.add_argument('--verify', action='store_true')
    args = parser.parse_args()
    if args.verify:
        verify()
    elif args.work and args.run:
        record(args.work, args.run)
    else:
        parser.error('Supply --work and --run, or --verify')
