"""Stage current native shadows for the already installed monster/partner roles."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

import yaml

from official_source import OfficialSource, ROOT
import prepare_battle_character_shadows as shadows


GROUPS = (
    ('monsters', 'assets/reference/battle-animation/monster-additional-shadows-source-manifest.json',
     'unity/Assets/Official/Combat/NativeMonsters/Resources/Combat/NativeMonsters',
     'shadow-bindings.json', 'Shadows', 'Combat/NativeMonsters/Shadows'),
    ('partners', 'assets/reference/partner-native-shadows-source-manifest.json',
     'unity/Assets/Official/Combat/NativePartnerAssets/Resources/Combat/NativePartnerAssets',
     'partner-shadow-bindings.json', 'RoleShadows', 'Combat/NativePartnerAssets/RoleShadows'),
    ('characters', 'assets/reference/battle-scenes/character-shadow-source-manifest.json',
     'unity/Assets/Official/Combat/CharacterShadows/Resources/Combat/CharacterShadows',
     'unity/Assets/Game/Resources/Combat/character-shadow-bindings.json', '.', 'Combat/CharacterShadows'),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(work, groups=None):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation'
    assert (work / '.zjcs-validation.json').is_file()
    stage = work / 'staged'
    stage.mkdir(exist_ok=True)
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    inputs = {}

    def remember(path):
        inputs[path.relative_to(ROOT).as_posix()] = digest(path)

    remember(ROOT / 'assets/reference/current-existing-sprites-source-manifest.json')

    def staging_meta(path, folder=False):
        logical = ROOT / path.relative_to(stage)
        sidecar = Path(str(path) + '.meta')
        original = Path(str(logical) + '.meta')
        if original.exists():
            remember(original)
            raw = original.read_bytes()
        else:
            guid = uuid.uuid5(uuid.NAMESPACE_URL,
                'zjcs/profession/character-resource/' + logical.relative_to(ROOT).as_posix()).hex
            raw = ('fileFormatVersion: 2\nguid: ' + guid + '\n' +
                ('folderAsset: yes\n' if folder else '') +
                'DefaultImporter:\n  externalObjects: {}\n').encode()
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        sidecar.write_bytes(raw)

    old_meta = shadows.meta
    shadows.meta = staging_meta
    os.environ['ZJCS_VALIDATION_DIR'] = str(work)
    selections = []
    try:
        for group, history_name, base, data_name, folder, resource_root in GROUPS:
            if groups is not None and group not in groups:
                continue
            history = ROOT / history_name
            data = ROOT / data_name if data_name.startswith('unity/') else ROOT / base / data_name
            destination = ROOT / base / folder
            remember(history)
            remember(data)
            old = json.loads(history.read_bytes())
            catalog = json.loads(data.read_bytes())
            native = [item['path'].split('/ExportedProject/Assets/', 1)[1]
                for item in old['native_inputs'] if item['path'].endswith('.prefab')]
            roles = []
            for row in catalog['roles']:
                candidates = [name for name in native if Path(name).stem == row['prefab']]
                assert len(candidates) == 1, (group, row['prefab'], candidates)
                roles.append(dict(prefab=row['prefab'], parts=['/ShadowBoneFollower'],
                    sourcePrefab=candidates[0]))
            for path in destination.rglob('*'):
                if path.is_file():
                    remember(path)
            staged_destination = stage / destination.relative_to(ROOT)
            shutil.copytree(destination, staged_destination, dirs_exist_ok=True)
            staged_data = stage / data.relative_to(ROOT)
            staged_data.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(data, staged_data)
            selection = dict(group=group, history=history_name, data=data.relative_to(ROOT).as_posix(),
                root=destination.relative_to(ROOT).as_posix(), resource_root=resource_root, roles=roles)
            selections.append(selection)
            (work / 'selection.json').write_text(json.dumps(selections, indent=2) + '\n')
            shadows.main(destination=staged_destination, data=staged_data,
                receipt=work / (group + '-source-manifest.json'), role_catalog=dict(roles=roles),
                catalog_source=data, resource_root=resource_root, generator=Path(__file__),
                conversion_cache=cache, texture_cache=cache / 'all-assets/windows-textures')
    finally:
        shadows.meta = old_meta
    (work / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n')
    finalize(work)


def schema(value):
    if isinstance(value, dict):
        return {key: schema(item) for key, item in value.items()}
    if isinstance(value, list):
        return sorted({json.dumps(schema(item), sort_keys=True) for item in value})
    return 'number' if isinstance(value, (int, float)) else type(value).__name__


def guid(path):
    return re.search(r'(?m)^guid: ([a-f0-9]{32})', Path(str(path) + '.meta').read_text(encoding='utf-8'))[1]


def finalize(work):
    """Retain installed identities; compare layouts before selecting validation."""
    stage = work / 'staged'
    plans = []
    for selection in json.loads((work / 'selection.json').read_bytes()):
        destination = ROOT / selection['root']
        staged = stage / selection['root']
        generated = json.loads((work / (selection['group'] + '-source-manifest.json')).read_bytes())
        historical = json.loads((ROOT / selection['history']).read_bytes())
        previous_object, = historical['originals']
        current_object, = generated['originals']
        identical_sprite = previous_object['sprite_sha256'] == current_object['sprite_sha256']
        historical_outputs = {row['path']: row['sha256'] for row in historical['outputs']}
        sprite_proof_path = ROOT / 'assets/reference/current-existing-sprites-source-manifest.json'
        sprite_proof = json.loads(sprite_proof_path.read_bytes())
        assert sprite_proof['manifest'] == OfficialSource().version
        replacements = {}
        fresh = []
        for folder in ('Textures', 'Sprites'):
            original, = (destination / folder).glob('*.asset')
            generated, = [p for p in (staged / folder).glob('*.asset') if not (destination / folder / p.name).exists()]
            fresh.append(generated)
            raw = generated.read_text(encoding='utf-8')
            for previous, current in replacements.items():
                raw = raw.replace(previous, current)
            if folder == 'Textures':
                assert generated.read_bytes() == original.read_bytes(), 'Review changed shadow texture'
            if folder == 'Sprites' and identical_sprite:
                assert previous_object['texture_sha256'] == current_object['texture_sha256']
                name = original.relative_to(ROOT).as_posix()
                if digest(original) != historical_outputs[name]:
                    installed, = [r for r in sprite_proof['sprites'] if r['path'] == name]
                    assert installed['sha256'] == digest(original)
                    assert installed['meta_sha256'] == digest(Path(str(original) + '.meta'))
                    assert installed['object_sha256'] == current_object['sprite_sha256']
                    assert installed['source'] == current_object['sprite']
                shutil.copy2(original, stage / original.relative_to(ROOT))
            else:
                (stage / original.relative_to(ROOT)).write_text(raw, encoding='utf-8', newline='\n')
            replacements[guid(generated)] = guid(original)
        for path in (staged / 'Prefabs').glob('*.prefab'):
            original = destination / path.relative_to(staged)
            old = original.read_text(encoding='utf-8')
            current = path.read_text(encoding='utf-8')
            before = re.findall(r'(?m)^--- !u!(\d+) &(-?\d+)', old)
            after = re.findall(r'(?m)^--- !u!(\d+) &(-?\d+)', current)
            assert [r[0] for r in before] == [r[0] for r in after], path
            ids = {new[1]: prior[1] for prior, new in zip(before, after)}
            current = re.sub(r'(?m)(^--- !u!\d+ &)(-?\d+)', lambda m: m[1] + ids[m[2]], current)
            current = re.sub(r'(fileID: )(-?\d+)', lambda m: m[1] + ids.get(m[2], m[2]), current)
            for previous, replacement in replacements.items():
                current = current.replace(previous, replacement)
            path.write_text(current, encoding='utf-8', newline='\n')
        for path in fresh:
            path.unlink()
            Path(str(path) + '.meta').unlink()
        output_paths = sorted(p for p in destination.rglob('*') if p.is_file())
        output_paths += [ROOT / selection['data'], ROOT / (selection['data'] + '.meta')]
        outputs = []
        for original in output_paths:
            name = original.relative_to(ROOT).as_posix()
            target = stage / name
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(original, target)
            changed_format = False
            if original.suffix in ('.asset', '.prefab'):
                def load(path):
                    raw = re.sub(r'(?m)^--- !u!\d+ &-?\d+', '---', path.read_text(encoding='utf-8'))
                    raw = '\n'.join(line for line in raw.splitlines() if not line.startswith('%'))
                    return list(yaml.safe_load_all(raw))
                changed_format = schema(load(original)) != schema(load(target))
            outputs.append(dict(path=name, previous_sha256=digest(original), sha256=digest(target),
                format_changed=changed_format))
        generated = json.loads((work / (selection['group'] + '-source-manifest.json')).read_bytes())
        receipt = dict(manifest=OfficialSource().version, apk_sha256=OfficialSource().apk_sha256,
            generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=digest(Path(__file__))),
            previous_source=dict(path=selection['history'], sha256=digest(ROOT / selection['history'])),
            original_export=generated['original_export'], texture_conversion=generated['texture_conversion'],
            native_inputs=generated['native_inputs'], originals=generated['originals'], converted=generated['converted'],
            outputs=outputs,
            sprite_conversion_reused=identical_sprite,
            sprite_conversion=dict(path=sprite_proof_path.relative_to(ROOT).as_posix(), sha256=digest(sprite_proof_path)),
            operation='Replace only installed role shadow subtrees using the current native export. Preserve installed GUIDs, local component identities and resource paths. The original current Sprite and texture objects are byte-identical to their historical source; retain the hash-verified installed Sprite conversion and full-mip native texture. Compare all subtree field layouts; validate only changed formats.')
        plans.append(dict(group=selection['group'], receipt=receipt))
    (work / 'shadow-plan.json').write_text(json.dumps(plans, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Layouts requiring Unity validation:', [r['path'] for p in plans for r in p['receipt']['outputs'] if r['format_changed']])


def install(work):
    plans = json.loads((work / 'shadow-plan.json').read_bytes())
    for name, expected in json.loads((work / 'inputs.json').read_bytes()).items():
        assert digest(ROOT / name) == expected, ('Concurrent shadow input change', name)
    for plan in plans:
        receipt = plan['receipt']
        assert not any(row['format_changed'] for row in receipt['outputs']), 'Validate changed layouts before installation'
        for item in [receipt[k] for k in ('generator', 'original_export', 'texture_conversion', 'sprite_conversion')] + receipt['native_inputs']:
            assert digest(ROOT / item['path']) == item['sha256'], item['path']
        for row in receipt['outputs']:
            assert digest(ROOT / row['path']) == row['previous_sha256'], row['path']
            assert digest(work / 'staged' / row['path']) == row['sha256'], row['path']
        target = ROOT / ('assets/reference/battle-animation/current-' + plan['group'] + '-shadows-source-manifest.json')
        assert not target.exists(), target
    for plan in plans:
        for row in plan['receipt']['outputs']:
            if row['previous_sha256'] != row['sha256']:
                shutil.copy2(work / 'staged' / row['path'], ROOT / row['path'])
        filename = dict(partners='OfficialBattlePartnerNativeModelView.cs',
            monsters='OfficialBattleLiveMonsterModelView.cs', characters='OfficialBattleShadowView.cs')[plan['group']]
        consumer = ROOT / 'unity/Assets/Game/Runtime/Presentation/Combat' / filename
        resource = ('Combat/NativePartnerAssets/partner-shadow-bindings' if plan['group'] == 'partners'
            else 'Combat/NativeMonsters/shadow-bindings')
        raw = consumer.read_text(encoding='utf-8')
        previous, current = '"' + resource + '")', '"' + resource + '", "' + OfficialSource().version + '")'
        if plan['group'] == 'characters':
            previous = 'string expectedManifest = "884_156692")'
            current = 'string expectedManifest = "' + OfficialSource().version + '")'
        assert raw.count(previous) + raw.count(current) == 1, consumer
        if previous in raw:
            consumer.write_text(raw.replace(previous, current), encoding='utf-8', newline='\n')
        plan['receipt']['consumer_bindings'] = [dict(installed_path=consumer.relative_to(ROOT).as_posix(),
            installed_sha256=digest(consumer), binding='Existing role-shadow catalog expected manifest only; other model resources retain their individual sources.')]
        target = ROOT / ('assets/reference/battle-animation/current-' + plan['group'] + '-shadows-source-manifest.json')
        target.write_text(json.dumps(plan['receipt'], ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--finalize-staged', action='store_true')
    parser.add_argument('--install', action='store_true')
    parser.add_argument('--group', action='append', choices=[row[0] for row in GROUPS])
    args = parser.parse_args()
    assert not (args.finalize_staged and args.install)
    if args.install:
        install(args.work.resolve())
    elif args.finalize_staged:
        finalize(args.work.resolve())
    else:
        main(args.work.resolve(), args.group)
