"""Install reviewed existing grid resources after changed-layout Unity validation."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT, OfficialSource


RECEIPT = 'assets/reference/battle-animation/current-grid-entity-assets-source-manifest.json'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    plan = json.loads((work / 'grid-installation-plan.json').read_bytes())
    conversion = json.loads((work / 'current-native-conversion.json').read_bytes())
    assert digest(work / 'current-native-conversion.json') == plan['conversion_sha256']
    assert plan['manifest'] == OfficialSource().version
    result = json.loads((work / 'current-grid-result.json').read_bytes())
    assert result['passed'] and result['statuses'] == 38 and result['lifecyclePasses'] == 76 and result['rasters'] == 76
    assert (work / 'unity-exit-code.txt').read_text(encoding='utf-8-sig').strip() == '0'
    project = work / 'movement-effects-unity'
    fixture = ROOT / 'scripts/fixtures/current_grid_entity_validation.cs'
    assert digest(fixture) == digest(project / 'Assets/Game/Editor/BattleStatusPlayables/CurrentGridEntityValidation.cs')
    for name, expected in plan['inputs'].items():
        assert digest(ROOT / name) == expected, ('Concurrent input change', name)
    for row in conversion['native_inputs'] + conversion['converted_inputs']:
        assert digest(ROOT / row['path']) == row['sha256'], ('Official input change', row['path'])
    for binding in conversion['external_assets']:
        for key in ('source', 'source_meta', 'target', 'target_meta'):
            row = binding[key]
            assert digest(ROOT / row['path']) == row['sha256'], ('External binding changed', row['path'])
    for row in plan['outputs']:
        name = row['path']
        target = ROOT / name
        assert name.startswith('unity/') and target.is_file(), ('Only existing assets may be installed', name)
        assert digest(target) == row['previous_sha256']
        assert digest(work / 'staged' / name) == row['sha256']
        assert digest(project / Path(name).relative_to('unity')) == row['sha256'], ('Validated output changed', name)
    receipt = {key: conversion[key] for key in (
        'manifest', 'originals', 'native_input_union', 'native_export_receipt',
        'native_inputs', 'texture_conversion_receipt', 'converted_inputs', 'textures',
        'shaders', 'generator', 'graph_asset_adapter')}
    receipt.update(apk_sha256=plan['apk_sha256'],
        managed_views=json.loads((work / 'current-managed-views.json').read_bytes()),
        attachment_fields=json.loads((work / 'current-attachment-fields.json').read_bytes()),
        external_resource_bindings=conversion['external_assets'],
        reused_dependencies=plan['reused_dependencies'],
        retained_current_sprites=plan['retained_current_sprites'], guid_aliases=plan['guid_aliases'],
        outputs=plan['outputs'], operation=plan['operation'],
        format_validation=dict(fixture=dict(path=fixture.relative_to(ROOT).as_posix(), sha256=digest(fixture)),
            changed_layouts=[row['path'] for row in plan['outputs'] if row['format_changed']],
            checks=['Unity import and managed reference deserialization',
                'Actual view driver, entity lifecycle, original playable manager and pools',
                'Fresh status and JsonUtility snapshot restoration',
                'Actual particle raster, stack, forbidden and invocation events, complete unsubscribe']),
        resource_scope='Existing grid assets and their required dependencies only. Runtime C# source provenance remains separate.')
    for name in ('scripts/finalize_current_grid_entity_assets.py', 'scripts/install_current_grid_entity_assets.py',
                 'scripts/prepare_current_grid_entity_validation.py'):
        receipt.setdefault('tools', []).append(dict(path=name, sha256=digest(ROOT / name)))
    backup = work / 'installed-preimages'
    for row in plan['outputs']:
        if row['previous_sha256'] == row['sha256']:
            continue
        target = ROOT / row['path']
        snapshot = backup / row['path']
        assert not snapshot.exists(), 'This installation already has a preimage snapshot'
        snapshot.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, snapshot)
        assert digest(snapshot) == row['previous_sha256']
        shutil.copy2(work / 'staged' / row['path'], target)
        assert digest(target) == row['sha256']
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Installed changed outputs:', sum(row['previous_sha256'] != row['sha256'] for row in plan['outputs']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    install(parser.parse_args().work)
