"""Install the current complete detail-window candidate after actual native Unity validation."""
import argparse
import json
from pathlib import Path
import subprocess

import yaml

from inventory_resource_source_versions import sha
from official_source import ROOT, OfficialSource
from stage_current_partner_detail_window_prefab import RECEIPT, TARGETS


def install(work, visual_reviewed):
    assert work.parent == ROOT / 'output/validation' and visual_reviewed
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    source = OfficialSource()
    plan_raw = (work / 'partner-detail-window-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert plan['format_changed'] and not plan['installed'] and not (ROOT / RECEIPT).exists()
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    validation = json.loads((work / 'partner-detail-window-validation-inputs.json').read_bytes())
    assert validation['plan_sha256'] == sha(plan_raw) and Path(validation['project']).resolve() == project
    exit_record = json.loads((work / 'partner-detail-window-unity-exit.json').read_text('utf-8-sig'))
    assert exit_record['exit_code'] == 0 and Path(exit_record['project']).resolve() == project
    log = (work / 'partner-detail-window-unity.log').read_bytes()
    assert b'PARTNER_COMPLETE_DETAIL_WINDOW_OK' in log
    output, = plan['outputs']
    target, = TARGETS
    assert output['path'] == target
    candidate = (ROOT / output['staged']).read_bytes()
    assert sha(candidate) == output['sha256']
    assert sha((ROOT / target).read_bytes()) == output['previous_sha256']
    assert sha((ROOT / (target + '.meta')).read_bytes()) == output['meta_sha256']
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
        if path == target:
            assert actual == candidate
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
    for name in ('complete-detail-default.png', 'complete-detail-Gift.png', 'complete-detail-Profile.png', 'complete-detail-Achievement.png', 'complete-detail-Detail.png', 'complete-detail-gift-committed.png', 'complete-detail-profile-committed.png', 'complete-detail-achievement-committed.png', 'complete-detail-fullview.png'):
        raw = (work / name).read_bytes()
        assert raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw) > 1000
        screenshots.append(dict(name=name, sha256=sha(raw)))
    tools = {path: sha((ROOT / path).read_bytes()) for path in (
        'scripts/stage_current_partner_detail_window_prefab.py',
        'scripts/prepare_current_partner_detail_window_validation.py',
        'scripts/test_current_partner_detail_window_unity.ps1',
        'scripts/install_current_partner_detail_window_prefab.py',
        'scripts/fixtures/partner_detail_window_validation.cs',
        'scripts/run_on_validation_desktop.py', 'scripts/unity_internal_display.ps1')}
    decompilation_path = source.prepared_path / 'client-decompilation-manifest.json'
    decompilation = json.loads(decompilation_path.read_bytes())
    assert decompilation['manifest'] == source.version and decompilation['apk_sha256'] == source.apk_sha256
    code = json.loads((source.prepared_path / 'code-manifest.json').read_bytes())
    official_controls = []
    for name in ('StateGameObjectConfig.cs', 'StateUIColorConfig.cs', 'NpcTreasureIcon.cs'):
        project_source, row = next((project_source, row) for project_source in decompilation['projects']
                                  for row in project_source['files'] if row['path'].endswith('/' + name))
        raw = (ROOT / row['path']).read_bytes()
        assert sha(raw) == row['sha256'] and len(raw) == row['bytes']
        assembly = project_source['assembly']
        assert decompilation['assemblies'][assembly]['decoded_sha256'] == code['assemblies'][assembly]['decoded_sha256']
        if name == 'NpcTreasureIcon.cs':
            assert b'ItemIconTreasureQualityEffect' not in raw
        else:
            assert b'throw new Exception' in raw
        official_controls.append(dict(path=row['path'], sha256=sha(raw), assembly=assembly,
                                      assembly_sha256=code['assemblies'][assembly]['decoded_sha256']))
    plan['validation'] = dict(mode='Isolated native Unity Play Mode', visual_inspected=True,
        scope='Exact complete current prefab, no missing managed references or removed child; added quality component preserves its official null-target diagnostics and subsequent state assignment. Four native pointer tabs, actual actor/High texture loading, gift/profile/achievement durable rewards, full-view input, close/reopen and texture cleanup.',
        limits='The isolated window uses production local providers. External secondary popups, roster entry and Windows Player flows remain outside this fixture.',
        input_receipt_sha256=sha((work / 'partner-detail-window-validation-inputs.json').read_bytes()),
        project_inputs=validation['copied'], default_metadata_imports=metadata_imports,
        official_control_sources=official_controls,
        decompilation_manifest_sha256=sha(decompilation_path.read_bytes()),
        tools=tools, screenshots=screenshots, log_sha256=sha(log))
    (ROOT / target).write_bytes(candidate)
    plan['installed'] = True
    (ROOT / RECEIPT).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Installed validated complete current partner detail window.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--visual-reviewed', action='store_true')
    args = parser.parse_args()
    install(args.work.resolve(), args.visual_reviewed)
