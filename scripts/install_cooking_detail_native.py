"""Install original cooking detail resources checked in an isolated Unity project."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from home_native_assets import install_staged_assets, verify_staged_asset_references
from verify_home_native_inputs import verify


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(native, project, validation):
    native, project, validation = (path.resolve() for path in (native, project, validation))
    for path in (native, project, validation):
        if not path.is_relative_to(ROOT / 'output/validation'):
            raise ValueError('Use the owned isolated cooking detail workspaces')
    for path in (native, validation):
        marker = json.loads((path / '.zjcs-validation.json').read_text('utf-8-sig'))
        if marker['format'] != 1 or Path(marker['repository']).resolve() != ROOT:
            raise ValueError('Cooking detail work belongs to another repository')
    if (project / 'Temp/UnityLockfile').exists():
        raise ValueError('Stop the tested project before installation')
    receipt = ROOT / 'assets/reference/cooking-detail-native-source-manifest.json'
    if receipt.exists():
        raise FileExistsError('Preserve the installed cooking detail module')
    record = json.loads((native / 'source-manifest.json').read_bytes())
    if record['manifest'] != OfficialSource().version:
        raise ValueError('Use the fixed current official cooking source')
    verify(record)
    result = json.loads((validation / 'result.json').read_text('utf-8-sig'))
    log = (validation / 'unity.log').read_text('utf-8-sig')
    if not result.get('success') or 'COOKING_DETAIL_CONTROLS_PASSED' not in log or 'Shader error in ' in log:
        raise ValueError('Complete the native detail import and controller checks first')
    tested = json.loads((validation / 'staged-source.json').read_text('utf-8-sig'))
    fixture = 'scripts/fixtures/cooking_detail_controls_validation.cs'
    if tested.get(fixture) != sha(ROOT / fixture):
        raise ValueError('The tested native detail fixture differs')
    for script in record['native_scripts'].values():
        for suffix, key in (('', 'sha256'), ('.meta', 'meta_sha256')):
            relative = script['path'] + suffix
            if tested.get(relative) != script[key] or sha(project / relative.removeprefix('unity/')) != script[key]:
                raise ValueError('The tested native detail controller differs: ' + relative)
    for relative, expected in record['staged_outputs'].items():
        if sha(project / 'Assets/Game/Resources/Cooking/NativeDetail' / relative) != expected:
            raise ValueError('The tested native detail resource differs: ' + relative)
    stage = ROOT / record['staged']
    verify_staged_asset_references(stage, record['staged_outputs'], record['native_scripts'])
    outputs = install_staged_assets(native, stage, record['staged_outputs'],
        ROOT / 'unity/Assets/Game/Resources/Cooking/NativeDetail', 'cooking-detail-native')
    record.pop('staged')
    record.pop('staged_outputs')
    record['outputs'] = outputs
    for path in (Path(__file__), ROOT / fixture, ROOT / 'scripts/test_cooking_detail_controls.ps1'):
        record['inputs'][path.relative_to(ROOT).as_posix()] = sha(path)
    record['scope'] = ('Original cooking-use, formula-use and efficiency detail resource closure and explicit-owner controllers; '
        'isolated Unity import and controller-state checks passed. Actual role detail/use services, scene entry, '
        'rendered interactive lifecycle and Windows Player acceptance remain pending.')
    receipt.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf8', newline='\n')
    print('Installed original cooking detail module:', len(outputs), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native-work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--validation-work', type=Path, required=True)
    args = parser.parse_args()
    install(args.native_work, args.project, args.validation_work)
