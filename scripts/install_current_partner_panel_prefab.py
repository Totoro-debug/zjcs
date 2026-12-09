"""Install the current panel-panel candidate after actual native Unity validation."""
import argparse
import json
from pathlib import Path
import subprocess

import yaml

from inventory_resource_source_versions import sha
from official_source import ROOT, OfficialSource
from stage_current_partner_panel_prefab import RECEIPT, TARGETS


def install(work, visual_reviewed):
    assert work.parent == ROOT / 'output/validation' and visual_reviewed
    assert Path(json.loads((work / '.zjcs-validation.json').read_bytes())['repository']).resolve() == ROOT
    source = OfficialSource()
    plan_raw = (work / 'partner-panel-plan.json').read_bytes()
    plan = json.loads(plan_raw)
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert plan['format_changed'] and not plan['installed'] and not (ROOT / RECEIPT).exists()
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    project = work / 'focused-unity'
    assert not (project / 'Temp/UnityLockfile').exists()
    validation = json.loads((work / 'partner-panel-validation-inputs.json').read_bytes())
    assert validation['plan_sha256'] == sha(plan_raw) and Path(validation['project']).resolve() == project
    exit_record = json.loads((work / 'partner-panel-unity-exit.json').read_text('utf-8-sig'))
    assert exit_record['exit_code'] == 0 and Path(exit_record['project']).resolve() == project
    log = (work / 'partner-panel-unity.log').read_bytes()
    assert b'CURRENT_PARTNER_PANEL_PASSED:' in log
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
    for name in ('panel-host-roster.png', 'panel-host-dialogue-empty.png', 'panel-host-star-god.png', 'panel-host-reopened.png', 'panel-host-function-limits.png'):
        raw = (work / name).read_bytes()
        assert raw.startswith(b'\x89PNG\r\n\x1a\n') and len(raw) > 1000
        screenshots.append(dict(name=name, sha256=sha(raw)))
    tools = {path: sha((ROOT / path).read_bytes()) for path in (
        'scripts/stage_current_partner_panel_prefab.py',
        'scripts/prepare_current_partner_panel_validation.py',
        'scripts/test_current_partner_panel_unity.ps1',
        'scripts/install_current_partner_panel_prefab.py',
        'scripts/fixtures/partner_panel_host_validation.cs',
        'scripts/fixtures/current_partner_panel_localization.cs',
        'scripts/run_on_validation_desktop.py', 'scripts/unity_internal_display.ps1')}
    plan['validation'] = dict(mode='Isolated native Unity Play Mode', visual_inspected=True,
        scope='Current bloom-group absence and exact complete panel loading; native roster, empty-dialogue and star-god pages; simulated tab clicks, actual window clips and event PCM bindings, real isolated character/automatic meeting state, function-limit fallback, tip graphs and active indicators, close/reopen, destruction observation, scoped callback/sound/skin cleanup.',
        limits='This panel fixture uses a new-profile empty dialogue endpoint and deferred player-avatar prototypes. Populated conversation playback, active player-avatar animation and built Player entry flows remain independently validated.',
        input_receipt_sha256=sha((work / 'partner-panel-validation-inputs.json').read_bytes()),
        project_inputs=validation['copied'], default_metadata_imports=metadata_imports,
        tools=tools, screenshots=screenshots, log_sha256=sha(log))
    (ROOT / target).write_bytes(candidate)
    plan['installed'] = True
    (ROOT / RECEIPT).write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', 'utf-8')
    print('Installed validated current partner panel panel.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--visual-reviewed', action='store_true')
    args = parser.parse_args()
    install(args.work.resolve(), args.visual_reviewed)
