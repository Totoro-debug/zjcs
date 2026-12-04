"""Stage current native replacements for the installed reflection armor status graph."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import uuid

from battle_native_script_bindings import shared_bindings
from official_source import ROOT, OfficialSource
from prepare_battle_status_orbit_assets import build
from finalize_current_grid_entity_assets import finalize
from prepare_current_grid_entity_assets import GridViews


HISTORY = 'assets/reference/battle-animation/additional-status-assets-source-manifest.json'
DESTINATION = 'unity/Assets/Official/Combat/AdditionalStatuses/Resources/Combat/AdditionalStatuses'
CATALOG = 'unity/Assets/Game/Resources/Combat/additional-statuses.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    stage = work / 'staged'
    source = OfficialSource()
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
            identity = uuid.uuid5(uuid.NAMESPACE_URL,
                'zjcs/profession/character-resource/' + logical.relative_to(ROOT).as_posix()).hex
            target.write_text('fileFormatVersion: 2\nguid: ' + identity + '\n' +
                ('folderAsset: yes\n' if folder else '') + 'DefaultImporter:\n  externalObjects: {}\n', encoding='utf-8')

    bindings = shared_bindings()
    scripts = {key: dict(runtime='unity/Assets/Game/Runtime/Official/' + folder + '/' + name + '.cs')
        for key, (folder, name) in bindings['MAPPED'].items()}
    for category in ('source_scripts', 'external_scripts', 'reference_scripts'):
        scripts.update({key: dict(runtime=row['runtime']) for key, row in bindings[category].items()})
    scripts.update({row['file_id']: dict(runtime=row['migrated']['path']) for row in history['application']})
    roots = {row['id']: row['resource'].removeprefix('Combat/AdditionalStatuses/') + '.prefab' for row in catalog['graphs']}
    export = source.prepared_path / 'native-conversion/native-export/ExportedProject/Assets'
    for name in roots.values():
        assert (ROOT / DESTINATION / name).is_file()
    views = GridViews(export, list(roots.values()))
    (work / 'current-managed-views.json').write_text(json.dumps(dict(
        registrations=views.registrations, pointers=views.pointer_bindings, restored=views.restored,
        schema_inputs=views.schema_inputs, schema_tools=views.schema_tools), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.environ['ZJCS_VALIDATION_DIR'] = str(work)
    build(DEST=ROOT / DESTINATION, DATA=ROOT / CATALOG,
        RECEIPT=work / 'current-native-conversion.json', ROOTS={}, graph_roots=roots,
        MAPPED={}, native_script_bindings=scripts, native_preprocess=views.preprocess, family='AdditionalStatuses', shader_prefix='AdditionalStatus_',
        generator=Path(__file__), native_manifest=source.version,
        native_cache=source.prepared_path / 'native-conversion', native_export_name='native-export',
        staging_root=stage, metadata_writer=metadata,
        operation='Replace only the already installed reflection armor status graph and their actual dependencies. Preserve their complete native objects, references and runtime script bindings; keep runtime source migration separate.')
    raw = (ROOT / CATALOG).read_bytes()
    assert raw.count(catalog['manifest'].encode()) == 1
    (stage / CATALOG).write_bytes(raw.replace(catalog['manifest'].encode(), source.version.encode()))
    converted = json.loads((work / 'current-native-conversion.json').read_bytes())
    for row in converted['outputs']:
        if row['path'] == (stage / CATALOG).relative_to(ROOT).as_posix():
            row['sha256'] = sha(stage / CATALOG)
    (work / 'current-native-conversion.json').write_text(json.dumps(converted, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n', encoding='utf-8')
    finalize(work, destination=DESTINATION, catalog=CATALOG, family='additional-statuses')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
