"""Install current movement effects with unchanged installed resource formats."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil

from finalize_current_grid_entity_assets import documents
from official_source import ROOT, OfficialSource
from prepare_current_movement_effect_assets import CATALOG, DESTINATION


RECEIPT = 'assets/reference/battle-animation/current-movement-effects-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    plan = json.loads((work / 'movement-effects-installation-plan.json').read_bytes())
    conversion = json.loads((work / 'current-native-conversion.json').read_bytes())
    assert sha(work / 'current-native-conversion.json') == plan['conversion_sha256']
    assert plan['manifest'] == OfficialSource().version
    assert not any(row['format_changed'] for row in plan['outputs']), 'Changed formats require Unity verification'
    for name, expected in plan['inputs'].items():
        assert sha(ROOT / name) == expected, ('Concurrent input change', name)
    for row in conversion['native_inputs'] + conversion['converted_inputs']:
        assert sha(ROOT / row['path']) == row['sha256'], row['path']
    for row in plan['outputs']:
        target = ROOT / row['path']
        assert row['path'].startswith('unity/Assets/')
        assert (sha(target) if target.is_file() else None) == row['previous_sha256'], row['path']
        assert sha(work / 'staged' / row['path']) == row['sha256']
    references = {}
    for row in plan['outputs']:
        if not row['required_dependency'] or row['path'].endswith('.meta'):
            continue
        name = row['path']
        assert name.startswith(DESTINATION + '/') and name.endswith('.texture.asset')
        staged = work / 'staged' / name
        body = next(iter(documents(staged).values()))[1]['Texture2D']
        assert body['m_TextureFormat'] == 4 and body['m_MipCount'] > 0
        key = re.search(rb'(?m)^guid: ([a-f0-9]{32})', Path(str(staged) + '.meta').read_bytes())[1]
        consumers = [r['path'] for r in plan['outputs'] if r['previous_sha256'] is not None
            and Path(r['path']).suffix in ('.mat', '.prefab')
            and b'guid: ' + key in (work / 'staged' / r['path']).read_bytes()]
        assert consumers, ('New texture is not required by an existing resource', name)
        references[name] = consumers
    receipt = {key: conversion[key] for key in (
        'manifest', 'originals', 'native_input_union', 'native_export_receipt', 'native_inputs',
        'texture_conversion_receipt', 'converted_inputs', 'textures', 'shaders', 'generator', 'graph_asset_adapter', 'projection_counts')}
    receipt.update(apk_sha256=plan['apk_sha256'], outputs=plan['outputs'],
        reused_dependencies=plan['reused_dependencies'], retained_current_sprites=plan['retained_current_sprites'],
        guid_aliases=plan['guid_aliases'], required_texture_consumers=references,
        operation='Replace the ten existing movement effect projections and their actual current dependencies. Preserve installed catalog entries, root paths, local GUIDs, original nested sequence/cue selection, full native renderer/particle fields and full texture mip payloads. Keep zero-valued Unity import defaults and existing empty-field serialization conventions. Add only an actual referenced texture needed by existing materials; reuse byte-identical dependencies. Actor animation, full skills, audio and runtime source remain independently maintained.',
        format_comparison='All existing resource schemas match. The required texture uses the existing RGBA32 Texture2D representation. Same-format resources need no runtime validation under the user instruction.')
    receipt['tools'] = [dict(path=name, sha256=sha(ROOT / name)) for name in (
        'scripts/prepare_current_movement_effect_assets.py', 'scripts/install_current_movement_effect_assets.py',
        'scripts/prepare_battle_movement_effects.py', 'scripts/finalize_current_grid_entity_assets.py')]
    changed = [r for r in plan['outputs'] if r['sha256'] != r['previous_sha256']]
    for row in changed:
        if row['previous_sha256'] is None:
            continue
        backup = work / 'installed-preimages' / row['path']
        assert not backup.exists()
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / row['path'], backup)
        assert sha(backup) == row['previous_sha256']
    backup_root = work / 'installed-preimages'
    backup_root.mkdir(exist_ok=True)
    (backup_root / 'completed.json').write_text(json.dumps(dict(outputs=changed), indent=2), encoding='utf-8')
    for row in changed:
        target = ROOT / row['path']
        assert (sha(target) if target.is_file() else None) == row['previous_sha256']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(work / 'staged' / row['path'], target)
        assert sha(target) == row['sha256']
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Installed current movement graph resources:', len(plan['outputs']), 'changed:', len(changed), 'required textures:', len(references), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
