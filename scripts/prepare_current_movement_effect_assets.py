"""Stage current native resources for the ten installed movement effect projections."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

from battle_native_script_bindings import shared_bindings
from finalize_current_grid_entity_assets import documents, finalize
from official_source import ROOT, OfficialSource
from prepare_battle_movement_effects import project
from prepare_battle_status_orbit_assets import build


HISTORY = 'assets/reference/battle-animation/movement-effects-source-manifest.json'
DESTINATION = 'unity/Assets/Official/Combat/MovementEffects/Resources/Combat/MovementEffects'
CATALOG = 'unity/Assets/Game/Resources/Combat/movement-effects.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    stage = work / 'staged'
    history = json.loads((ROOT / HISTORY).read_bytes())
    catalog = json.loads((ROOT / CATALOG).read_bytes())
    inputs = {HISTORY: sha(ROOT / HISTORY), CATALOG: sha(ROOT / CATALOG)}
    for path in (ROOT / DESTINATION).rglob('*'):
        if path.is_file():
            inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    shutil.copytree(ROOT / DESTINATION, stage / DESTINATION, dirs_exist_ok=True)
    (stage / CATALOG).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / CATALOG, stage / CATALOG)

    def metadata(path, folder=False):
        logical = ROOT / path.relative_to(stage)
        previous = Path(str(logical) + '.meta')
        target = Path(str(path) + '.meta')
        target.parent.mkdir(parents=True, exist_ok=True)
        if previous.exists():
            inputs[previous.relative_to(ROOT).as_posix()] = sha(previous)
            shutil.copy2(previous, target)
        else:
            key = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/profession/character-resource/' + logical.relative_to(ROOT).as_posix()).hex
            target.write_text('fileFormatVersion: 2\nguid: ' + key + '\n' +
                ('folderAsset: yes\n' if folder else '') + 'DefaultImporter:\n  externalObjects: {}\n', encoding='utf-8')

    bindings = shared_bindings()
    scripts = {key: dict(runtime='unity/Assets/Game/Runtime/Official/' + folder + '/' + name + '.cs')
        for key, (folder, name) in bindings['MAPPED'].items()}
    for category in ('source_scripts', 'external_scripts', 'reference_scripts'):
        scripts.update({key: dict(runtime=row['runtime']) for key, row in bindings[category].items()})
    scripts.update({row['original_file_id']: dict(runtime=row['migrated']['path']) for row in history['application']})
    roots = {row['kind'] + ':' + str(row['id']): row['prefab'] for row in history['roots']}
    expected = {row['resource'].removeprefix('Combat/MovementEffects/') + '.prefab'
        for group in ('skills', 'actions') for row in catalog[group]}
    assert set(roots.values()) == expected and len(roots) == 10
    export = source.prepared_path / 'native-conversion/native-export/ExportedProject/Assets'
    source_counts = {}
    for key, name in roots.items():
        assert (ROOT / DESTINATION / name).is_file()
        projected, counts = project((export / name).read_text(encoding='utf-8-sig'))
        row, = [r for r in catalog[key.split(':')[0]] if r['id'] == int(key.split(':')[1])]
        assert counts['MyPlayableFollowBone'] == row['followNodes'], ('Review changed movement graph topology', name, counts)
        source_counts[name] = counts

    def preprocess(text, path):
        # Keep the existing exact effect-leaf projection. Actor animation,
        # full skill graphs and sounds have independent current source scopes.
        if path.relative_to(export).as_posix() in expected:
            return project(text, remap_scripts=False)[0]
        return text

    os.environ['ZJCS_VALIDATION_DIR'] = str(work)
    build(DEST=ROOT / DESTINATION, DATA=ROOT / CATALOG, RECEIPT=work / 'current-native-conversion.json',
        ROOTS={}, graph_roots=roots, MAPPED={}, native_script_bindings=scripts,
        native_preprocess=preprocess, family='MovementEffects', shader_prefix='MovementEffect_', generator=Path(__file__),
        native_manifest=source.version, native_cache=source.prepared_path / 'native-conversion', native_export_name='native-export',
        staging_root=stage, metadata_writer=metadata,
        operation='Replace only existing movement effect projections and actual dependencies using current official native hierarchy, particle/render fields and original nested effect sequence selection. Preserve separate actor/skill/sound adapters and runtime code provenance; no unused skill conversion.')
    raw = (ROOT / CATALOG).read_bytes()
    assert raw.count(catalog['manifest'].encode()) == 1
    (stage / CATALOG).write_bytes(raw.replace(catalog['manifest'].encode(), source.version.encode()))
    converted = json.loads((work / 'current-native-conversion.json').read_bytes())
    # The shared converter omits these zero-valued Unity import defaults.
    # Keep the installed Texture2D schema while replacing actual native data.
    for row in converted['outputs']:
        staged = ROOT / row['path']
        if staged.suffix != '.asset':
            continue
        text = staged.read_text(encoding='utf-8-sig')
        if '\nTexture2D:\n' not in text:
            continue
        logical = ROOT / staged.relative_to(stage)
        previous = documents(logical) if logical.is_file() else None
        defaults = {'m_ImageContentsHash': {'serializedVersion': 2, 'Hash': 0},
            'm_VTOnly': 0, 'm_AlphaIsTransparency': 0}
        if previous:
            body = next(iter(previous.values()))[1]['Texture2D']
            assert all(body.get(k) == v for k, v in defaults.items()), logical
        assert not any(re.search(r'(?m)^  ' + k + ':', text) for k in defaults)
        text = text.replace('\nTexture2D:\n', '\nTexture2D:\n  m_ImageContentsHash:\n    serializedVersion: 2\n    Hash: 00000000000000000000000000000000\n  m_VTOnly: 0\n  m_AlphaIsTransparency: 0\n', 1)
        if previous:
            current_body = next(iter(documents(staged).values()))[1]['Texture2D']
            for key in ('m_PlatformBlob', 'm_MipmapLimitGroupName'):
                if body.get(key) is None and current_body.get(key) == '':
                    text, count = re.subn(r'(?m)^(  ' + key + r':) (?:\'\'|"")$', r'\1', text)
                    assert count == 1
            if body['m_StreamData']['path'] is None and current_body['m_StreamData']['path'] == '':
                text, count = re.subn(r'(?m)^(  m_StreamData: \{[^\n]*path:) (?:\'\'|"")(\})$', r'\1 \2', text)
                assert count == 1
        staged.write_text(text, encoding='utf-8')
        row['sha256'] = sha(staged)
    for row in converted['outputs']:
        if row['path'] == (stage / CATALOG).relative_to(ROOT).as_posix():
            row['sha256'] = sha(stage / CATALOG)
    converted['projection_counts'] = source_counts
    (work / 'current-native-conversion.json').write_text(json.dumps(converted, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n', encoding='utf-8')
    finalize(work, destination=DESTINATION, catalog=CATALOG, family='movement-effects', catalog_sections=('skills', 'actions'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
