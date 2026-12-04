"""Install the existing status resource only after its changed structure runs in Unity."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT, OfficialSource

RECEIPT = 'assets/reference/battle-animation/current-dark-status-assets-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    plan_path = work / 'dark-status-installation-plan.json'
    plan = json.loads(plan_path.read_bytes())
    conversion_path = work / 'current-native-conversion.json'
    conversion = json.loads(conversion_path.read_bytes())
    validation_path = work / 'dark-status-validation-inputs.json'
    validation = json.loads(validation_path.read_bytes())
    result = json.loads((work / 'current-dark-status-result.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert sha(conversion_path) == plan['conversion_sha256']
    assert sha(plan_path) == validation['plan']['sha256']
    assert result == dict(passed=True, error='', statuses=1, lifecyclePasses=2)
    for name in ('dark-status-0.png', 'dark-status-1.png', 'dark-status-resumed-0.png', 'dark-status-resumed-1.png'):
        assert (work / name).read_bytes().startswith(b'\x89PNG\r\n\x1a\n')
    assert (work / 'unity-exit-code.txt').read_text('utf-8-sig').strip() == '0'
    project = work / 'movement-effects-unity'
    assert sha(ROOT / validation['fixture']['path']) == validation['fixture']['sha256']
    assert sha(project / 'Assets/Game/Editor/BattleStatusPlayables/CurrentDarkStatusValidation.cs') == validation['fixture']['sha256']
    assert sha(ROOT / validation['generator']['path']) == validation['generator']['sha256']
    assert sha(ROOT / validation['source_views']['path']) == validation['source_views']['sha256']
    for name, digest in validation['files'].items():
        assert sha(ROOT / name) == digest, ('Compiled validation input changed', name)
    for row in validation['runtime']:
        assert sha(ROOT / row['path']) == row['sha256'], ('Actual runtime source changed', row['path'])
        assert sha(ROOT / row['compiled']) == row['compiled_sha256'] == row['sha256']
    for name, digest in plan['inputs'].items():
        assert sha(ROOT / name) == digest, ('Concurrent input change', name)
    for row in conversion['native_inputs'] + conversion['converted_inputs']:
        assert sha(ROOT / row['path']) == row['sha256'], ('Official conversion input changed', row['path'])
    assert not conversion['external_assets'], 'Review additional external bindings separately'
    for row in plan['outputs']:
        assert row['path'].startswith('unity/') and not row['required_dependency']
        assert sha(ROOT / row['path']) == row['previous_sha256']
        assert sha(work / 'staged' / row['path']) == row['sha256']
        assert sha(project / Path(row['path']).relative_to('unity')) == row['sha256']
    receipt = {key: conversion[key] for key in (
        'manifest', 'originals', 'native_input_union', 'native_export_receipt', 'native_inputs',
        'texture_conversion_receipt', 'converted_inputs', 'textures', 'shaders', 'generator', 'graph_asset_adapter')}
    receipt.update(apk_sha256=source.apk_sha256, outputs=plan['outputs'],
        managed_views=json.loads((work / 'current-managed-views.json').read_bytes()),
        reused_dependencies=plan['reused_dependencies'], guid_aliases=plan['guid_aliases'],
        retained_current_sprites=plan['retained_current_sprites'], operation=plan['operation'],
        format_validation=dict(fixture=validation['fixture'], generator=validation['generator'],
            validation_inputs_sha256=sha(validation_path), runtime=validation['runtime'], result=result,
            changed_layouts=[row['path'] for row in plan['outputs'] if row['format_changed']],
            checks=['Unity import, compilation and complete managed-reference deserialization',
                'Real entity/view driver registration, stack/forbidden/invocation events and full unsubscribe',
                'Fresh state and real checkpoint serializer restoration from isolated on-disk JSON',
                'Actual native effect raster, supported material/shader, body-bone following and disable/resume',
                'Real round-start invocation consumption, counter update and complete status/pool cleanup']),
        resource_scope='Only the installed status 24222 and its existing catalog. Runtime C# source provenance remains separate.')
    receipt['tools'] = [dict(path=name, sha256=sha(ROOT / name)) for name in (
        'scripts/install_current_additional_status_assets.py', 'scripts/finalize_current_grid_entity_assets.py')]
    for row in plan['outputs']:
        if row['sha256'] == row['previous_sha256']:
            continue
        target = ROOT / row['path']
        backup = work / 'installed-preimages' / row['path']
        assert not backup.exists()
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
        assert sha(backup) == row['previous_sha256']
        shutil.copy2(work / 'staged' / row['path'], target)
        assert sha(target) == row['sha256']
    (ROOT / RECEIPT).write_bytes((json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode())
    print('Installed current status 24222 after two Unity lifecycle/save passes.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
