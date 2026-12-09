"""Install the verified original cooking resource module after isolated Unity checks."""
import argparse
import hashlib
import json
from pathlib import Path

from official_source import ROOT, OfficialSource
from home_native_assets import install_staged_assets, verify_staged_asset_references
from verify_home_native_inputs import verify


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def owned(path):
    path = path.resolve()
    root = (ROOT / 'output/validation').resolve()
    if not path.is_relative_to(root):
        raise ValueError('Use the owned isolated cooking validation inputs')
    return path


def install(native_work, project, validation_work):
    native_work, project, validation_work = map(owned, (native_work, project, validation_work))
    for work in (native_work, validation_work):
        marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
        if marker['format'] != 1 or Path(marker['repository']).resolve() != ROOT:
            raise ValueError('Cooking validation belongs to another repository')
    if (project / 'Temp/UnityLockfile').exists():
        raise ValueError('Stop the isolated cooking project before installation')
    receipt = ROOT / 'assets/reference/cooking-native-assets-source-manifest.json'
    if receipt.exists():
        raise FileExistsError('Preserve the installed cooking native resource module')
    record = json.loads((native_work / 'source-manifest.json').read_bytes())
    if record['manifest'] != OfficialSource().version:
        raise ValueError('Use the fixed current cooking source')
    verify(record)
    result = json.loads((validation_work / 'result.json').read_text('utf-8-sig'))
    log = (validation_work / 'unity.log').read_text('utf-8-sig')
    if not result.get('success') or 'COOKING_UI_CONTROLS_PASSED' not in log or 'Shader error in ' in log:
        raise ValueError('Complete the original cooking resource and data-service checks first')
    folder = ROOT / record['staged']
    for relative, expected in record['staged_outputs'].items():
        if sha(project / 'Assets/Game/Resources/Cooking/Native' / relative) != expected:
            raise ValueError('The tested cooking resource differs: ' + relative)
    verify_staged_asset_references(folder, record['staged_outputs'], record['native_scripts'])
    destination = ROOT / 'unity/Assets/Game/Resources/Cooking/Native'
    outputs = install_staged_assets(native_work, folder, record['staged_outputs'], destination, 'cooking-native')
    record.pop('staged')
    record.pop('staged_outputs')
    record['outputs'] = outputs
    record['inputs'][Path(__file__).relative_to(ROOT).as_posix()] = sha(Path(__file__))
    record['scope'] = ('Installed original cooking window, rows, item resources, state configurations and audio; '
                       'isolated Unity import and actual role data-service checks passed. '
                       'The native page entry, interactive lifecycle and complete furnace building remain pending.')
    receipt.write_text(json.dumps(record, ensure_ascii=False, indent=2) + '\n', 'utf-8', newline='\n')
    print('Installed original cooking native resource module:', len(outputs), 'files', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native-work', type=Path, required=True)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--validation-work', type=Path, required=True)
    args = parser.parse_args()
    install(args.native_work, args.project, args.validation_work)
