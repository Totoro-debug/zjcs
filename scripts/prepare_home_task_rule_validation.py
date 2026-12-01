"""Stage the commission-rule fixture beside the shared native popup fixture."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT
from prepare_home_currency_windows_validation import stage_fixture


def stage(work, project):
    validation_root = (ROOT / 'output/validation').resolve()
    work, project = work.resolve(), project.resolve()
    if not work.is_relative_to(validation_root) or not project.is_relative_to(work):
        raise ValueError('Use an owned isolated validation project')
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    if Path(marker['repository']).resolve() != ROOT or marker['format'] != 1:
        raise ValueError('Unexpected validation workspace owner')
    receipt = json.loads((ROOT / 'assets/reference/home-task-rule-native-source-manifest.json').read_text('utf8'))
    for relative, expected in receipt['outputs'].items():
        path = project / Path(relative).relative_to('unity')
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError('Copy the verified native rule assets before staging: ' + relative)
    stage_fixture(work, project)
    folder = project / 'Assets/HomeCurrencyWindowsNativeValidation'
    shutil.copyfile(ROOT / 'scripts/fixtures/home_task_rule_native_validation.cs', folder / 'HomeTaskRuleNativeValidation.cs')
    path = folder / 'HomeCurrencyWindowsNativeValidation.asmdef'
    assembly = json.loads(path.read_text('utf8'))
    assembly['references'].append('Zjcs.Offline.HomeTaskUI')
    path.write_text(json.dumps(assembly, indent=2) + '\n', 'utf8', newline='\n')
    print('HOME_TASK_RULE_FIXTURE_STAGED')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-work', required=True, type=Path)
    parser.add_argument('--project', required=True, type=Path)
    args = parser.parse_args()
    stage(args.source_work, args.project)
