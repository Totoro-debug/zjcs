"""Install Map15 templates only after the isolated Unity Play Mode check passes."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import ROOT

LOADER = 'unity/Assets/Game/Runtime/Presentation/World/OfficialMap15GroupDataCatalog.cs'
FIXTURE = 'scripts/fixtures/current_map15_group_template_validation.cs'
RECEIPT = 'assets/reference/official-map/current-map15-group-templates-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == (ROOT / 'output/validation').resolve()
    marker = json.loads((work / '.zjcs-validation.json').read_text('utf-8-sig'))
    assert marker['format'] == 1 and Path(marker['repository']).resolve() == ROOT
    assert not (ROOT / RECEIPT).exists()
    plan_raw = (work / 'map15-template-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    overlay = json.loads((work / 'map15-template-overlay.json').read_bytes())
    exit_record = json.loads((work / 'map15-template-unity-exit.json').read_text('utf-8-sig'))
    focused = json.loads((work / 'map15-focused-overlay.json').read_bytes())
    focused_exit = json.loads((work / 'focused-result/exit.json').read_text('utf-8-sig'))
    assert overlay['plan_sha256'] == sha(plan_raw) and plan['validation_required'] and not plan['installed']
    assert focused['plan_sha256'] == sha(plan_raw) and focused['snapshot_commit'] == overlay['snapshot_commit']
    assert focused_exit['exit_code'] == 0 and Path(focused_exit['project']).resolve() == (work / 'focused-unity').resolve()
    assert (work / 'focused-result/map15-template-passed.txt').read_text('utf8').strip() == plan['output']['sha256']
    assert focused['loader_sha256'] == overlay['loader']['sha256'] and focused['fixture_sha256'] == overlay['fixture']['sha256']
    assert exit_record['exit_code'] == 0 and Path(exit_record['project']).resolve() == (work / 'source/unity').resolve()
    assert (work / 'map15-template-passed.txt').read_text('utf8').strip() == plan['output']['sha256']
    assert sha((ROOT / FIXTURE).read_bytes()) == overlay['fixture']['sha256']
    assert sha((work / 'source' / LOADER).read_bytes()) == overlay['loader']['sha256']
    assert sha((work / 'source' / plan['output']['path']).read_bytes()) == plan['output']['sha256']
    assert sha((work / 'source/unity/Assets/Game/Editor/Map15/CurrentMap15GroupTemplateValidation.cs').read_bytes()) == overlay['fixture']['sha256']
    for path, digest in overlay.get('shared_compilation_overlays', {}).items():
        assert sha((ROOT / path).read_bytes()) == digest, ('Shared compilation input changed', path)
        assert sha((work / 'source' / path).read_bytes()) == digest, ('Validated compilation input changed', path)
    assert sha((ROOT / plan['output']['path']).read_bytes()) == plan['output']['previous_sha256']
    assert sha((ROOT / (plan['output']['path'] + '.meta')).read_bytes()) == plan['output']['meta_sha256']
    for path, digest in {**plan['inputs'], **plan['formatter_inputs']}.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    assert sha((ROOT / plan['native_input_union']['path']).read_bytes()) == plan['native_input_union']['sha256']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert LOADER not in dirty and plan['output']['path'] not in dirty and plan['output']['path'] + '.meta' not in dirty
    raw_loader = (ROOT / LOADER).read_bytes()
    original_snapshot = (work / 'source' / LOADER).read_bytes()
    before = raw_loader.decode('utf8').replace('\r\n', '\n')
    after = before.encode('utf8')
    assert after == original_snapshot.replace(b'\r\n', b'\n')
    if b'\r\n' in raw_loader:
        after = after.replace(b'\n', b'\r\n')
    payload = (ROOT / plan['staged']['path']).read_bytes()
    assert sha(payload) == plan['output']['sha256']
    tool_names = ('scripts/stage_current_map15_group_templates.py', 'scripts/prepare_current_map15_template_validation.py',
        'scripts/test_current_map15_group_templates.ps1', 'scripts/repair_current_map15_validation_snapshot.py',
        'scripts/prepare_current_map15_focused_validation.py',
        'scripts/test_current_map15_focused_validation.ps1', FIXTURE, 'scripts/install_current_map15_group_templates.py',
        'scripts/official_ec_codec.py', 'scripts/official_map_codec.py')
    receipt = dict(format=1, manifest=plan['manifest'], apk_sha256=plan['apk_sha256'],
        inputs=plan['inputs'], native_input_union=plan['native_input_union'], sources=plan['sources'],
        formatter_inputs=plan['formatter_inputs'], tools={path: sha((ROOT / path).read_bytes()) for path in tool_names},
        outputs=[plan['output']], loader=dict(path=LOADER, previous_sha256=sha(raw_loader), sha256=sha(after)),
        changes=plan['changes'], validation=dict(required=True, completed=True, mode='Unity Play Mode',
            snapshot_commit=overlay['snapshot_commit'], payload_sha256=plan['output']['sha256'],
            fixture_sha256=overlay['fixture']['sha256'], map_closures=60, changed_templates=len(plan['changes']),
            focused_mode='Separate Unity Play Mode check of the staged loader and 60 map resources',
            shared_compilation_overlays=overlay.get('shared_compilation_overlays', {})),
        operation='Replace the 82 already installed group templates with current official EC component data, keeping paths, component projection, metadata and the existing group map selection. Ten templates have changed field layouts and were checked in an isolated Unity project; historical map files and geometry retain their own source identities.')
    (ROOT / plan['output']['path']).write_bytes(payload)
    (ROOT / LOADER).write_bytes(after)
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed validated current Map15 group templates:', len(plan['changes']), 'changed', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    install(parser.parse_args().work)
