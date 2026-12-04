"""Install same-format current partner HP resources and their version binding."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

from official_source import ROOT, OfficialSource


RECEIPT = 'assets/reference/battle-animation/current-partner-native-hp-bars-source-manifest.json'
CONSUMER = 'unity/Assets/Game/Runtime/Presentation/Combat/OfficialBattlePartnerHpEffects.cs'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    plan = json.loads((work / 'partner-hp-installation-plan.json').read_bytes())
    conversion = json.loads((work / 'current-native-conversion.json').read_bytes())
    assert sha(work / 'current-native-conversion.json') == plan['conversion_sha256']
    assert plan['manifest'] == source.version
    assert not any(row['format_changed'] or row['required_dependency'] for row in plan['outputs'])
    for name, expected in plan['inputs'].items():
        assert sha(ROOT / name) == expected, ('Concurrent input change', name)
    for row in conversion['native_inputs'] + conversion['converted_inputs']:
        assert sha(ROOT / row['path']) == row['sha256'], row['path']
    for row in plan['outputs']:
        assert row['path'].startswith('unity/')
        assert sha(ROOT / row['path']) == row['previous_sha256']
        assert sha(work / 'staged' / row['path']) == row['sha256']
    faction = json.loads((work / 'current-hp-bindings.json').read_bytes())
    for key in ('payload', 'enum'):
        row = faction[key]
        assert sha(ROOT / row['path']) == row['sha256']
    faction['code_inputs'] = source.verify_code_files([ROOT / faction['enum']['path']])
    consumer = ROOT / CONSUMER
    original = consumer.read_bytes()
    before = b'bindings?.manifest != "884_156692"'
    after = b'bindings?.manifest != "' + source.version.encode() + b'"'
    assert original.count(before) == 1
    receipt = {key: conversion[key] for key in (
        'manifest', 'originals', 'native_input_union', 'native_export_receipt', 'native_inputs',
        'texture_conversion_receipt', 'converted_inputs', 'textures', 'shaders', 'generator', 'graph_asset_adapter')}
    receipt.update(apk_sha256=plan['apk_sha256'], outputs=plan['outputs'], faction_rules=faction,
        reused_dependencies=plan['reused_dependencies'], retained_current_sprites=plan['retained_current_sprites'],
        guid_aliases=plan['guid_aliases'], operation=plan['operation'],
        format_comparison='All installed formats match. No runtime validation required under the user instruction.',
        resource_scope='Only existing partner HP subtrees and their installed dependency closure. Runtime C# source provenance remains separate.')
    receipt['tools'] = [dict(path=name, sha256=sha(ROOT / name)) for name in (
        'scripts/finalize_current_grid_entity_assets.py', 'scripts/install_current_partner_hp_assets.py')]
    for row in plan['outputs']:
        if row['previous_sha256'] == row['sha256']:
            continue
        backup = work / 'installed-preimages' / row['path']
        assert not backup.exists()
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / row['path'], backup)
        assert sha(backup) == row['previous_sha256']
        shutil.copy2(work / 'staged' / row['path'], ROOT / row['path'])
        assert sha(ROOT / row['path']) == row['sha256']
    assert consumer.read_bytes() == original, 'Concurrent consumer change'
    backup = work / 'installed-preimages' / CONSUMER
    backup.parent.mkdir(parents=True, exist_ok=True)
    backup.write_bytes(original)
    consumer.write_bytes(original.replace(before, after))
    assert consumer.read_bytes().replace(after, before) == original
    receipt['configuration_consumers'] = [dict(installed_path=CONSUMER, installed_sha256=sha(consumer),
        field='bindings.manifest', value=source.version)]
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Installed partner HP outputs:', len(plan['outputs']), 'changed:',
        sum(row['previous_sha256'] != row['sha256'] for row in plan['outputs']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    install(parser.parse_args().work)
