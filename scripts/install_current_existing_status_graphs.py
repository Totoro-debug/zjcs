"""Install a selected standalone status graph family with unchanged formats."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT, OfficialSource


from prepare_current_existing_status_graphs import PROFILES


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work, key):
    assert key in PROFILES
    RECEIPT = 'assets/reference/battle-animation/current-' + key + '-source-manifest.json'
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    plan = json.loads((work / (key + '-installation-plan.json')).read_bytes())
    conversion = json.loads((work / 'current-native-conversion.json').read_bytes())
    assert sha(work / 'current-native-conversion.json') == plan['conversion_sha256']
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not any(row['format_changed'] for row in plan['outputs']), 'Changed formats require their own validation'
    required = []
    if any(row['required_dependency'] for row in plan['outputs']):
        from current_graph_dependency_formats import review
        required = review(work, key, plan, PROFILES[key][1])
    for name, expected in plan['inputs'].items():
        assert sha(ROOT / name) == expected, ('Concurrent input change', name)
    for row in conversion['native_inputs'] + conversion['converted_inputs']:
        assert sha(ROOT / row['path']) == row['sha256'], row['path']
    for row in plan['outputs']:
        assert row['path'].startswith('unity/')
        if row['required_dependency']:
            assert row['previous_sha256'] is None and not (ROOT / row['path']).exists()
        else:
            assert sha(ROOT / row['path']) == row['previous_sha256']
        assert sha(work / 'staged' / row['path']) == row['sha256']
    receipt = {key: conversion[key] for key in (
        'manifest', 'originals', 'native_input_union', 'native_export_receipt', 'native_inputs',
        'texture_conversion_receipt', 'converted_inputs', 'textures', 'shaders', 'generator', 'graph_asset_adapter')}
    receipt.update(apk_sha256=plan['apk_sha256'], outputs=plan['outputs'],
        reused_dependencies=plan['reused_dependencies'], retained_current_sprites=plan['retained_current_sprites'],
        guid_aliases=plan['guid_aliases'], operation=plan['operation'],
        format_comparison='All installed formats match. No runtime validation required under the user instruction.',
        resource_scope='Only the existing standalone graphs in ' + key + ' and their installed dependencies. Runtime C# source provenance remains separate.')
    if conversion.get('retained_current_textures'):
        receipt['retained_current_textures'] = conversion['retained_current_textures']
    if required:
        receipt['required_dependency_formats'] = required
    receipt['tools'] = [dict(path=name, sha256=sha(ROOT / name)) for name in (
        'scripts/finalize_current_grid_entity_assets.py', 'scripts/install_current_existing_status_graphs.py')]
    if required:
        receipt['tools'].append(dict(path='scripts/current_graph_dependency_formats.py',
            sha256=sha(ROOT / 'scripts/current_graph_dependency_formats.py')))
    for row in plan['outputs']:
        if row['previous_sha256'] == row['sha256']:
            continue
        target = ROOT / row['path']
        if not row['required_dependency']:
            backup = work / 'installed-preimages' / row['path']
            assert not backup.exists()
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            assert sha(backup) == row['previous_sha256']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(work / 'staged' / row['path'], target)
        assert sha(ROOT / row['path']) == row['sha256']
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Current', key, 'outputs:', len(plan['outputs']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--family', choices=PROFILES, required=True)
    args = parser.parse_args()
    install(args.work, args.family)
