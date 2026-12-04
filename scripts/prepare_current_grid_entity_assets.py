"""Stage current resources for the already installed battle grid entity graphs."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

import yaml

from battle_native_script_bindings import shared_bindings
from current_battle_entity_views import CurrentBattleEntityViews
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_source import OfficialSource, ROOT
import prepare_battle_status_orbit_assets as converter


HISTORY = 'assets/reference/battle-animation/grid-entity-assets-source-manifest.json'
DESTINATION = 'unity/Assets/Official/Combat/GridEntities/Resources/Combat/GridEntities'
CATALOG = 'unity/Assets/Game/Resources/Combat/grid-entities.json'


class FieldAliases(dict):
    def __missing__(self, key):
        return key


class GridViews(CurrentBattleEntityViews):
    TYPES = CurrentBattleEntityViews.TYPES | {'ECFightRoleCharacterView'}
    AUXILIARY_VIEWS = CurrentBattleEntityViews.AUXILIARY_VIEWS | {'ECFightRoleStatusDisplayView'}
    ALIASES = FieldAliases(CurrentBattleEntityViews.ALIASES)

    @staticmethod
    def namespace_for(name):
        if name in {'ECFightRoleCharacterView', 'ECFightRoleStatusDisplayView'}:
            return 'Zjcs.Official.BattleGridItemEntities'
        return CurrentBattleEntityViews.namespace_for(name)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    stage = work / 'staged'
    stage.mkdir(exist_ok=True)
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    exported = cache / 'native-export/ExportedProject/Assets'
    history = json.loads((ROOT / HISTORY).read_bytes())
    catalog = json.loads((ROOT / CATALOG).read_bytes())
    inputs = {HISTORY: sha((ROOT / HISTORY).read_bytes()), CATALOG: sha((ROOT / CATALOG).read_bytes())}
    for path in (ROOT / DESTINATION).rglob('*'):
        if path.is_file():
            inputs[path.relative_to(ROOT).as_posix()] = sha(path.read_bytes())
    shutil.copytree(ROOT / DESTINATION, stage / DESTINATION, dirs_exist_ok=True)
    staged_catalog = stage / CATALOG
    staged_catalog.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / CATALOG, staged_catalog)

    def metadata(path, folder=False):
        logical = ROOT / path.relative_to(stage)
        sidecar = Path(str(path) + '.meta')
        previous = Path(str(logical) + '.meta')
        sidecar.parent.mkdir(parents=True, exist_ok=True)
        if previous.exists():
            raw = previous.read_bytes()
            inputs[previous.relative_to(ROOT).as_posix()] = sha(raw)
            sidecar.write_bytes(raw)
        else:
            guid = uuid.uuid5(uuid.NAMESPACE_URL, 'zjcs/profession/character-resource/' + logical.relative_to(ROOT).as_posix()).hex
            sidecar.write_text('fileFormatVersion: 2\nguid: ' + guid + '\n' +
                ('folderAsset: yes\n' if folder else '') + 'DefaultImporter:\n  externalObjects: {}\n', encoding='utf-8')

    paths = {row['path'].split('/ExportedProject/Assets/', 1)[1]
        for row in history['native_inputs'] if row['path'].endswith('.prefab')}
    managed = {path for path in paths if 'm_Script: {fileID: 401787210,' in (exported / path).read_text(encoding='utf-8-sig')}
    print('Restoring current native view drivers:', len(managed), flush=True)
    review = work / 'current-managed-views.json'
    while True:
        views = GridViews.load_reviewed(exported, sorted(managed), review) if review.exists() else GridViews(exported, sorted(managed))
        extra = {(ROOT / row['native']['path']).relative_to(exported).as_posix() for row in views.pointer_bindings
            if 'm_Script: {fileID: 401787210,' in (ROOT / row['native']['path']).read_text(encoding='utf-8-sig')}
        if extra <= managed:
            break
        managed.update(extra)
    review.write_text(json.dumps(dict(registrations=views.registrations,
        pointers=views.pointer_bindings, restored=views.restored, schema_inputs=views.schema_inputs,
        schema_tools=views.schema_tools), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    bindings = shared_bindings()
    scripts = {}
    for file_id, (folder, name) in bindings['MAPPED'].items():
        scripts[file_id] = dict(runtime='unity/Assets/Game/Runtime/Official/' + folder + '/' + name + '.cs')
    for category in ('source_scripts', 'external_scripts', 'reference_scripts'):
        scripts.update({file_id: dict(runtime=row['runtime']) for file_id, row in bindings[category].items()})
    scripts.update({row['file_id']: dict(runtime=row['migrated']['path']) for row in history['application']})
    external = {}
    external_ids = {}
    for row in history['external_assets']:
        relative = row['source']['path'].split('/ExportedProject/Assets/', 1)[1]
        original = exported / relative
        source_guid = re.search(r'(?m)^guid: ([a-f0-9]{32})', Path(str(original) + '.meta').read_text(encoding='utf-8-sig'))[1]
        target = ROOT / row['target']['path']
        external[source_guid] = dict(source=relative, target=target.relative_to(ROOT).as_posix())
        source_id = re.search(r'(?m)^--- !u!1 &(-?\d+)', original.read_text(encoding='utf-8-sig'))[1]
        target_id = re.search(r'(?m)^--- !u!1 &(-?\d+)', target.read_text(encoding='utf-8-sig'))[1]
        external_ids[source_guid] = (source_id, target_id)

    bone_names, bone_sources = {}, []
    schemas = CurrentSchemas(cache / 'inputs/Managed')
    with CurrentNativeApk(cache, source.version) as apk:
        for key in (3050, 3051, 3054):
            bundle = 'defaultpackage_assets_prefabs_ecentity_fight_fightgriditem_' + str(key) + '.bundle'
            candidates = [obj for obj in apk.objects(bundle) if obj.type.name == 'MonoBehaviour'
                and obj.read(check_read=False).m_Script.read().m_ClassName == 'AttachAgent']
            attach, = candidates
            fields = schemas.read(attach)
            names = fields['myBoneNameList']
            assert all(isinstance(name, str) for name in names)
            bone_names[exported / ('Prefabs/EcEntity/Fight/FightGridItem/' + str(key) + '.prefab')] = names
            bone_sources.append(dict(entity=key, source=apk.provenance(attach),
                object_sha256=sha(attach.get_raw_data()), fields=fields))
    (work / 'current-attachment-fields.json').write_text(json.dumps(bone_sources, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')

    def preprocess(text, path):
        text = views.preprocess(text, path)
        # Original grid roots contain an empty bone name followed by a numeric
        # string. Preserve their string type in Unity YAML.
        if path in bone_names:
            blocks = re.split(r'(?m)(?=^--- !u!)', text)
            for index, block in enumerate(blocks):
                if 'm_Script: {fileID: -278038199,' in block:
                    blocks[index], count = re.subn(r'(?m)^  myBoneNameList:\n(?:  -[^\n]*\n)+',
                        '  myBoneNameList:\n' + ''.join('  ' + line + '\n'
                            for line in yaml.safe_dump(bone_names[path], allow_unicode=True).splitlines()), block)
                    assert count == 1
            text = ''.join(blocks)
        for guid, (before, after) in external_ids.items():
            text = text.replace('fileID: ' + before + ', guid: ' + guid,
                'fileID: ' + after + ', guid: ' + guid)
        return text

    roots = {row['id']: row['resource'].removeprefix('Combat/GridEntities/') + '.prefab' for row in catalog['graphs']}
    roots.update({'existing:' + path: path for path in sorted(paths)
        if path not in roots.values() and (ROOT / DESTINATION / path).is_file()})
    os.environ['ZJCS_VALIDATION_DIR'] = str(work)
    converter.build(DEST=ROOT / DESTINATION, DATA=ROOT / CATALOG,
        RECEIPT=work / 'current-native-conversion.json', ROOTS={}, graph_roots=roots, MAPPED={},
        native_script_bindings=scripts, external_assets=external, native_preprocess=preprocess,
        native_scripts=[row['script']['path'] for row in history['native_scripts']],
        family='GridEntities', shader_prefix='GridEntity_', generator=Path(__file__),
        native_manifest=source.version, native_cache=cache, native_export_name='native-export',
        staging_root=stage, metadata_writer=metadata,
        operation='Stage current native graphs only for already installed grid entities and their actual dependencies. Restore complete managed fields and references, preserve logical production identities, and keep runtime script provenance separate. Compare formats and validate changes before installation.')
    updated_catalog = copy.deepcopy(catalog)
    updated_catalog['manifest'] = source.version
    staged_catalog.write_text(json.dumps(updated_catalog, indent=2) + '\n', encoding='utf-8')
    converted = json.loads((work / 'current-native-conversion.json').read_bytes())
    for row in converted['outputs']:
        if row['path'] == staged_catalog.relative_to(ROOT).as_posix():
            row['sha256'] = sha(staged_catalog.read_bytes())
    (work / 'current-native-conversion.json').write_text(json.dumps(converted, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
