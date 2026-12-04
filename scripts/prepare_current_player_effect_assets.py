"""Stage current native resources for the 32 already installed player effects."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

from battle_native_script_bindings import shared_bindings
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from finalize_current_grid_entity_assets import finalize, layout
from official_manifest import read_asset_manifest
from official_source import ROOT, OfficialSource
from prepare_battle_status_orbit_assets import build


DESTINATION = 'unity/Assets/Official/Combat/PlayerEffects/Resources/Combat/PlayerEffects'
CATALOG = 'unity/Assets/Game/Resources/Combat/PlayerEffects/native-prefabs.json'
ASSET_CATALOG = DESTINATION + '/catalog.asset'
SOURCES = 'unity/Assets/Official/Combat/PlayerEffects/Sources'
HISTORY = 'assets/reference/battle-animation/player-effect-assets-source-manifest.json'
SOURCE_HISTORY = 'assets/reference/battle-animation/player-effects-source-manifest.json'
TABLE = 'unity/Assets/Official/Combat/SceneCharacterAppearance/Resources/Combat/SceneAppearance/appearance-tables.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source_layout(document):
    identities = {node['game_object']['source']['path_id']: index for index, node in enumerate(document['nodes'])}
    return [(identities.get(node['parent'], -1), layout(node['game_object']['fields']),
        [(component['type'], layout(component['fields'])) for component in node['components']]) for node in document['nodes']]


def prepare(work, reuse_index_from=None):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    stage = work / 'staged'
    history = json.loads((ROOT / HISTORY).read_bytes())
    source_history = json.loads((ROOT / SOURCE_HISTORY).read_bytes())
    catalog = json.loads((ROOT / CATALOG).read_bytes())
    inputs = {HISTORY: sha(ROOT / HISTORY), SOURCE_HISTORY: sha(ROOT / SOURCE_HISTORY), CATALOG: sha(ROOT / CATALOG)}
    for path in (ROOT / DESTINATION).rglob('*'):
        if path.is_file():
            inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    source_files = {row['path'] for row in source_history['outputs'] if row['path'].startswith(SOURCES + '/')}
    assert len([name for name in source_files if name.endswith('.json')]) == 32
    for name in source_files:
        inputs[name] = sha(ROOT / name)
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / name, target)
    shutil.copytree(ROOT / DESTINATION, stage / DESTINATION, dirs_exist_ok=True)
    (stage / CATALOG).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / CATALOG, stage / CATALOG)

    def metadata(path, folder=False):
        logical = ROOT / path.relative_to(stage)
        previous = Path(str(logical) + '.meta')
        target = Path(str(path) + '.meta')
        target.parent.mkdir(parents=True, exist_ok=True)
        if previous.is_file():
            inputs[previous.relative_to(ROOT).as_posix()] = sha(previous)
            shutil.copy2(previous, target)
        else:
            identity = uuid.uuid5(uuid.NAMESPACE_URL,
                'zjcs/profession/character-resource/' + logical.relative_to(ROOT).as_posix()).hex
            target.write_text('fileFormatVersion: 2\nguid: ' + identity + '\n' +
                ('folderAsset: yes\n' if folder else '') + 'DefaultImporter:\n  externalObjects: {}\n', encoding='utf-8')

    if reuse_index_from:
        previous_work = reuse_index_from.resolve()
        assert previous_work.parent == ROOT / 'output/validation' and (previous_work / '.zjcs-validation.json').is_file()
        previous = json.loads((previous_work / 'current-native-conversion.json').read_bytes())
        exported = previous['native_export_receipt']
        assert previous['manifest'] == source.version and sha(ROOT / exported['path']) == exported['sha256']
        for path in previous_work.glob('status-orbit-guid-index-*.json'):
            shutil.copy2(path, work / path.name)
    bindings = shared_bindings()
    scripts = {key: dict(runtime='unity/Assets/Game/Runtime/Official/' + folder + '/' + name + '.cs')
        for key, (folder, name) in bindings['MAPPED'].items()}
    for category in ('source_scripts', 'external_scripts', 'reference_scripts'):
        scripts.update({key: dict(runtime=row['runtime']) for key, row in bindings[category].items()})
    scripts.update({row['file_id']: dict(runtime=row['migrated']['path']) for row in history['application']})
    separator_source = source.prepared_path / 'official-code/client-source/AppearanceSystem.Runtime/SeparatorSlotData.cs'
    separator_inputs = source.verify_code_files([separator_source])
    scripts[-989273911] = dict(runtime='unity/Assets/Game/Runtime/Official/ProfessionUI/SeparatorSlotData.cs')
    roots = {row['id']: row['resource'].removeprefix('Combat/PlayerEffects/') + '.prefab' for row in catalog['graphs']}
    assert len(roots) == 32 and all((ROOT / DESTINATION / name).is_file() for name in roots.values())
    os.environ['ZJCS_VALIDATION_DIR'] = str(work)
    build(DEST=ROOT / DESTINATION, DATA=ROOT / CATALOG,
        RECEIPT=work / 'current-native-conversion.json', ROOTS={}, graph_roots=roots,
        MAPPED={}, native_script_bindings=scripts, family='PlayerEffects', shader_prefix='PlayerEffect_',
        generator=Path(__file__), native_manifest=source.version, native_cache=cache, native_export_name='native-export',
        staging_root=stage, metadata_writer=metadata,
        operation='Replace only the 32 installed standalone player effect prefabs and their actual dependencies. Preserve every native object, component, transform, particle, follower and attachment backer; retain existing paths, GUIDs and selection. Keep runtime source provenance separate.')
    conversion = json.loads((work / 'current-native-conversion.json').read_bytes())
    originals = {row['id']: row for row in conversion['originals']}
    schemas = CurrentSchemas(cache / 'inputs/Managed')
    formats, cases, current_addresses = {}, [], {}
    tables = json.loads((ROOT / TABLE).read_bytes())
    skins = {row['SkinName']: row for row in tables['Spines']}
    inputs[TABLE] = sha(ROOT / TABLE)
    with CurrentNativeApk(cache, source.version) as apk:
        assets = {row['path']: row for row in read_asset_manifest(source.manifest_bytes('DefaultPackage'))}
        for name, relative in roots.items():
            address = assets['Assets/' + relative]
            root = apk.asset(address['bundle'], address['path'])
            nodes, seen = [], set()

            def record(obj):
                return dict(source=apk.provenance(obj), payload_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())

            def visit(obj, parent):
                identity = (obj.assets_file.name, obj.path_id)
                assert identity not in seen
                seen.add(identity)
                value = obj.read(check_read=False)
                components, children = [], []
                for reference in value.m_Component:
                    component = reference.component.deref()
                    kind = component.type.name
                    if kind == 'MonoBehaviour':
                        script = component.read(check_read=False).m_Script.read()
                        kind = (script.m_Namespace + '.' if script.m_Namespace else '') + script.m_ClassName
                        fields = schemas.read(component)
                    else:
                        fields = component.read_typetree()
                    components.append(dict(type=kind, fields=fields, **record(component)))
                    if kind == 'Transform':
                        children.extend(component.read(check_read=False).m_Children)
                nodes.append(dict(name=value.m_Name, parent=parent,
                    game_object=dict(fields=obj.read_typetree(), **record(obj)), components=components))
                for child in children:
                    visit(child.deref().read(check_read=False).m_GameObject.deref(), str(obj.path_id))

            visit(root, None)
            assert record(root)['payload_sha256'] == originals[name]['original_game_object_sha256']
            original_json = SOURCES + '/' + name + '.json'
            assert original_json in source_files
            current = dict(path=address['path'], guid=address['guid'], nodes=nodes)
            formats[original_json] = source_layout(json.loads((ROOT / original_json).read_bytes())) != source_layout(current)
            (stage / original_json).write_text(json.dumps(current, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
            identities = {node['game_object']['source']['path_id']: index for index, node in enumerate(nodes)}
            kinds = [component['type'] for node in nodes for component in node['components']]
            cases.append(dict(name=name, skin_type=skins[name]['SkinType'],
                nodes=[dict(name=node['name'], parent=identities.get(node['parent'], -1),
                    active=bool(node['game_object']['fields']['m_IsActive']),
                    transform=next(component['fields'] for component in node['components'] if component['type'] == 'Transform')) for node in nodes],
                particles=kinds.count('ParticleSystem'), followers=kinds.count('SkeletonRendererFollower'),
                backers=kinds.count('AppearanceSystem.SpineExt.SkeletonRendererAttachmentBacker'),
                separatorSlots=[slot for node in nodes for component in node['components']
                    if component['type'] == 'AppearanceSystem.Runtime.SeparatorSlotData' for slot in component['fields']['SlotNames']]))
            current_addresses[name] = address['guid']
    catalog_text = (ROOT / ASSET_CATALOG).read_text(encoding='utf-8-sig')
    entry = re.compile(r'(?m)^(  - Path: Appearance/PlayerEffect/Renderer/([^\n]+)\n    AssetGuid: )([^\n]+)(\n    Asset: \{fileID: )(-?\d+)(, guid: ([a-f0-9]{32}), type: 3\})$')

    def replace_entry(match):
        name = match[2]
        assert name in roots
        prefab = stage / DESTINATION / roots[name]
        chunks = re.split(r'(?m)(?=^--- !u!)', prefab.read_text(encoding='utf-8-sig'))
        root, = [chunk for chunk in chunks if chunk.startswith('--- !u!1 &')
            and re.search(r'(?m)^  m_Name: ' + re.escape(name) + '$', chunk)]
        identity = re.search(r'^--- !u!1 &(-?\d+)$', root, re.M)[1]
        assert re.search(r'(?m)^guid: ([a-f0-9]{32})', Path(str(prefab) + '.meta').read_text())[1] == match[7]
        return match[1] + current_addresses[name] + match[4] + identity + match[6]

    catalog_text, count = entry.subn(replace_entry, catalog_text)
    assert count == 32
    (stage / ASSET_CATALOG).write_text(catalog_text, encoding='utf-8')
    original = (ROOT / CATALOG).read_bytes()
    assert original.count(catalog['manifest'].encode()) == 1
    (stage / CATALOG).write_bytes(original.replace(catalog['manifest'].encode(), source.version.encode()))
    outputs = {row['path']: row for row in conversion['outputs']}
    for name in source_files | {ASSET_CATALOG, ASSET_CATALOG + '.meta', CATALOG}:
        path = stage / name
        outputs[path.relative_to(ROOT).as_posix()] = dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path))
    conversion['outputs'] = list(outputs.values())
    (work / 'current-native-conversion.json').write_text(json.dumps(conversion, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'current-effect-source-trees.json').write_text(json.dumps(dict(schemas=schemas.records,
        source_formats=formats, addresses=current_addresses, separator_source_inputs=separator_inputs), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'player-effect-cases.json').write_text(json.dumps(dict(cases=cases), ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n', encoding='utf-8')
    finalize(work, destination=DESTINATION, catalog=CATALOG, family='player-effects')
    plan_path = work / 'player-effects-installation-plan.json'
    plan = json.loads(plan_path.read_bytes())
    for row in plan['outputs']:
        if row['path'] in formats:
            row['format_changed'] = formats[row['path']]
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print('Player effect source format changes:', sum(formats.values()), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--reuse-index-from', type=Path)
    args = parser.parse_args()
    prepare(args.work, args.reuse_index_from)
