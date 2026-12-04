"""Install reviewed current player effect assets after actual Unity validation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

from official_source import ROOT, OfficialSource


RECEIPT = 'assets/reference/battle-animation/current-player-effects-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def member(text, name):
    match = re.search(r'\b' + re.escape(name) + r'\s*\([^)]*\)\s*\{', text)
    assert match, name
    start = text.index('{', match.start())
    depth, end = 1, start + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def install(work, refresh_proof=False):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    plan = json.loads((work / 'player-effects-installation-plan.json').read_bytes())
    conversion = json.loads((work / 'current-native-conversion.json').read_bytes())
    assert sha(work / 'current-native-conversion.json') == plan['conversion_sha256']
    assert plan['manifest'] == source.version
    assert json.loads((work / 'current-player-effects-result.json').read_bytes()) == dict(passed=True, standaloneEffects=32, sexes=2)
    assert (work / 'unity-exit-code.txt').read_text(encoding='utf-8-sig').strip() == '0'
    project = Path((work / 'validation-project.txt').read_text())
    fixture = 'scripts/fixtures/current_player_effect_validation.cs'
    assert sha(ROOT / fixture) == sha(project / 'Assets/Game/Editor/Combat/AnimatorPlayback/CurrentPlayerEffectValidation.cs')
    validation = json.loads((work / 'validation-inputs.json').read_bytes())
    installed_outputs = {row['path']: row['sha256'] for row in plan['outputs']}
    for name, expected in validation['overrides'].items():
        assert sha(ROOT / name) == expected and sha(project / Path(name).relative_to('unity')) == expected
    for name, expected in plan['inputs'].items():
        if refresh_proof and name in installed_outputs:
            expected = installed_outputs[name]
        assert sha(ROOT / name) == expected, ('Concurrent input change', name)
    for row in conversion['native_inputs'] + conversion['converted_inputs']:
        assert sha(ROOT / row['path']) == row['sha256'], row['path']
    for row in plan['outputs']:
        target = ROOT / row['path']
        assert target.resolve().is_relative_to(ROOT / 'unity/Assets')
        assert (sha(target) if target.is_file() else None) == (row['sha256'] if refresh_proof else row['previous_sha256'])
        assert sha(work / 'staged' / row['path']) == row['sha256']
        assert sha(project / Path(row['path']).relative_to('unity')) == row['sha256'], ('Validated output changed', row['path'])
    references = json.loads((work / 'required-mesh-references.json').read_bytes())
    meshes = {row['path'] for row in plan['outputs'] if row['required_dependency'] and row['path'].endswith('.asset')}
    assert set(references) == meshes and all(references.values())
    adaptations, originals = [], []
    for native, installed, members in (
        ('AppearanceRendererPartHandler.cs', 'AppearanceRendererPartHandler.cs', ['LoadEffect', 'UpdateSeparatorSlots']),
        ('AppearanceSystem.Runtime/EffectPartEntry.cs', 'EffectPartEntry.cs', ['EffectPartEntry']),
        ('AppearanceSystem.Runtime/SeparatorSlotData.cs', 'SeparatorSlotData.cs', [])):
        original = source.prepared_path / 'official-code/client-source' / native
        originals.append(original)
        path = ROOT / 'unity/Assets/Game/Runtime/Official/ProfessionUI' / installed
        a, b = original.read_text(encoding='utf-8-sig'), path.read_text(encoding='utf-8-sig')
        if not members:
            body = r'\bclass\s+SeparatorSlotData[^\{]*\{([^}]+)\}'
            assert re.sub(r'\s+', '', re.search(body, a)[1]) == re.sub(r'\s+', '', re.search(body, b)[1])
        adaptations.append(dict(source=dict(path=original.relative_to(ROOT).as_posix(), sha256=sha(original)),
            installed_path=path.relative_to(ROOT).as_posix(), installed_sha256=sha(path), selected_members=members,
            source_members={name: hashlib.sha256(member(a, name).encode()).hexdigest() for name in members},
            installed_members={name: hashlib.sha256(member(b, name).encode()).hexdigest() for name in members}))
    code_inputs = source.verify_code_files(originals)
    receipt = {key: conversion[key] for key in (
        'manifest', 'originals', 'native_input_union', 'native_export_receipt', 'native_inputs',
        'texture_conversion_receipt', 'converted_inputs', 'textures', 'shaders', 'generator', 'graph_asset_adapter')}
    receipt.update(apk_sha256=plan['apk_sha256'], outputs=plan['outputs'],
        source_trees=json.loads((work / 'current-effect-source-trees.json').read_bytes()),
        runtime_adaptations=adaptations, code_inputs=code_inputs,
        runtime_adaptation_scope='Current effect separator metadata only: retain the original load/store/rebuild order through existing resource and renderer ports. Other members retain their separate source history.',
        required_mesh_references=references, reused_dependencies=plan['reused_dependencies'],
        retained_current_sprites=plan['retained_current_sprites'], guid_aliases=plan['guid_aliases'],
        operation=plan['operation'], format_validation=dict(
            changed_layouts=[row['path'] for row in plan['outputs'] if row['format_changed']],
            fixture=dict(path=fixture, sha256=sha(ROOT / fixture)),
            editor_fixture=dict(installed_path='unity/Assets/Game/Editor/Combat/AnimatorPlayback/OfficialBattlePlayerModelClipValidation.PlayerEffects.cs',
                installed_sha256=sha(ROOT / 'unity/Assets/Game/Editor/Combat/AnimatorPlayback/OfficialBattlePlayerModelClipValidation.PlayerEffects.cs')),
            checks=['Actual Unity import of every component and new mesh geometry',
                'Both sexes through the original actor, appearance handler and part pools',
                'Native separator membership and restoration on effect removal',
                'Original hierarchy, transforms, shader support, live stencil meshes and actual GPU ordering captures',
                'Unchanged isolated profiles and released owned instances']))
    receipt['tools'] = [dict(path=name, sha256=sha(ROOT / name)) for name in (
        'scripts/prepare_current_player_effect_validation.py', 'scripts/install_current_player_effect_assets.py',
        'scripts/finalize_current_grid_entity_assets.py')]
    for row in plan['outputs']:
        if refresh_proof:
            continue
        if row['previous_sha256'] == row['sha256']:
            continue
        target = ROOT / row['path']
        if target.is_file():
            backup = work / 'installed-preimages' / row['path']
            assert not backup.exists()
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            assert sha(backup) == row['previous_sha256']
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(work / 'staged' / row['path'], target)
        assert sha(target) == row['sha256']
    (ROOT / RECEIPT).write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Installed current player effect outputs:', len(plan['outputs']), 'changed:',
        sum(row['previous_sha256'] != row['sha256'] for row in plan['outputs']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--refresh-proof', action='store_true')
    args = parser.parse_args()
    install(args.work, args.refresh_proof)
