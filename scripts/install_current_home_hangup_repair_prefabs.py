"""Install the current hang-up repair window candidates after actual native Unity validation."""
import argparse
import json
from pathlib import Path
import subprocess

import yaml

from inventory_resource_source_versions import sha
from official_source import ROOT, OfficialSource
from stage_current_home_hangup_repair_prefabs import RECEIPT, TARGETS


def install(work, visual_reviewed):
    assert work.parent == ROOT / 'output/validation' and visual_reviewed
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    source = OfficialSource()
    plan_raw = (work / 'home-hangup-repair-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert plan['format_changed'] and not plan['installed'] and not (ROOT / RECEIPT).exists()
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    validation = json.loads((work / 'home-hangup-repair-validation-inputs.json').read_bytes())
    assert validation['plan_sha256'] == sha(plan_raw) and Path(validation['project']).resolve() == project
    exit_record = json.loads((work / 'home-hangup-repair-unity-exit.json').read_text('utf-8-sig'))
    assert exit_record['exit_code'] == 0 and Path(exit_record['project']).resolve() == project
    log = (work / 'home-hangup-repair-unity.log').read_bytes()
    assert b'CURRENT_HOME_HANGUP_REPAIR_PASSED:' in log
    candidates = {}
    assert {row['path'] for row in plan['outputs']} == set(TARGETS)
    for output in plan['outputs']:
        target = output['path']
        candidate = (ROOT / output['staged']).read_bytes()
        assert sha(candidate) == output['sha256']
        assert sha((ROOT / target).read_bytes()) == output['previous_sha256']
        assert sha((ROOT / (target + '.meta')).read_bytes()) == output['meta_sha256']
        candidates[target] = candidate
    checked = 0
    metadata_imports = []
    for path, digest in validation['copied'].items():
        relative = path.removeprefix('fixture:') if path.startswith('fixture:') else str(Path(path).relative_to('unity'))
        actual = (project / relative).read_bytes()
        original = None
        if sha(actual) != digest:
            assert path.endswith(('.cs.meta', '.asmdef.meta')), ('Validation input changed', path)
            imported = yaml.safe_load(actual)
            # Interrupted initial imports leave two-line metadata placeholders.
            # Authenticate their exact original bytes before accepting Unity's
            # fully explicit default importer settings, including the same GUID.
            for newline in ('\n', '\r\n'):
                for trailing in ('', newline):
                    raw = ('fileFormatVersion: 2' + newline + 'guid: ' + imported['guid'] + trailing).encode()
                    if sha(raw) == digest:
                        original = raw
            assert original is not None, ('Not an authenticated minimal metadata placeholder', path)
            importer = 'MonoImporter' if path.endswith('.cs.meta') else 'AssemblyDefinitionImporter'
            defaults = dict(externalObjects={}, userData=None, assetBundleName=None, assetBundleVariant=None)
            if importer == 'MonoImporter':
                defaults.update(serializedVersion=2, defaultReferences=[], executionOrder=0, icon=dict(instanceID=0))
            assert imported == dict(fileFormatVersion=2, guid=yaml.safe_load(original)['guid'], **{importer: defaults})
            metadata_imports.append(dict(path=path, previous_sha256=digest, sha256=sha(actual),
                operation='Same script/assembly GUID; Unity expanded authenticated minimal metadata with explicit default importer settings only.'))
        if path in candidates:
            assert actual == candidates[path]
        elif not path.startswith('fixture:'):
            raw = (ROOT / path).read_bytes()
            if sha(raw) != digest:
                # Other chats' dirty files were deliberately replaced with the
                # committed production baseline in the isolated test project.
                raw = subprocess.check_output(['git', 'show', 'HEAD:' + path], cwd=ROOT)
            assert sha(raw) == digest, ('Production baseline changed; revalidate', path)
        checked += 1
    assert checked > 100
    screenshots = []
    for name in ('repair-bed.png', 'repair-notify-bed.png', 'repair-cart-build.png', 'repair-airship.png', 'repair-notify-bed-income.png'):
        raw = (work / name).read_bytes()
        assert raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw) > 1000
        screenshots.append(dict(name=name, sha256=sha(raw)))
    tools = {path: sha((ROOT / path).read_bytes()) for path in (
        'scripts/stage_current_home_hangup_repair_prefabs.py',
        'scripts/prepare_current_home_hangup_repair_validation.py',
        'scripts/test_current_home_hangup_repair_unity.ps1',
        'scripts/install_current_home_hangup_repair_prefabs.py',
        'scripts/fixtures/home_repair_native_validation.cs',
        'unity/Assets/Game/Runtime/Presentation/World/OfficialDungeonPopupMask.cs',
        'scripts/run_on_validation_desktop.py', 'scripts/unity_internal_display.ps1')}
    plan['validation'] = dict(mode='Isolated native Unity Play Mode', visual_inspected=True,
        scope='Exact two current prefab candidates, absent removed bloom groups, simulated native pointer/raycast, insufficient-cost branch, successful response ordering, repair notification, original localized furniture icons, animated airship mesh, income row, mask and popup show/hide clips, muted audio callbacks and disposal.',
        limits='Isolated original window fixture with a response-state double; production repair/save transactions, full home and built Player are outside this validation.',
        input_receipt_sha256=sha((work / 'home-hangup-repair-validation-inputs.json').read_bytes()),
        project_inputs=validation['copied'], default_metadata_imports=metadata_imports,
        tools=tools, screenshots=screenshots, log_sha256=sha(log))
    for target, candidate in candidates.items(): (ROOT / target).write_bytes(candidate)
    plan['installed'] = True
    (ROOT / RECEIPT).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Installed validated current hang-up repair windows.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--visual-reviewed', action='store_true')
    args = parser.parse_args()
    install(args.work.resolve(), args.visual_reviewed)
