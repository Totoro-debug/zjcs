"""Stage current native HP resources for the existing partner selection only."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import uuid

from battle_native_script_bindings import shared_bindings
from current_native_apk import CurrentNativeApk
from finalize_current_grid_entity_assets import finalize, layout
from official_manifest import read_asset_manifest
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from prepare_battle_performance_camera import documents
from prepare_battle_status_orbit_assets import build
from prepare_partner_native_hp_bars import extract_hp_subtree


DESTINATION = 'unity/Assets/Official/Combat/PartnerHpBars/Resources/Combat/PartnerHpBars'
CATALOG = DESTINATION + '/bindings.json'
BINDINGS = DESTINATION + '/partner-bindings.json'
HISTORY = 'assets/reference/battle-animation/partner-native-hp-bars-source-manifest.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    source = OfficialSource()
    stage = work / 'staged'
    cache = source.prepared_path / 'native-conversion'
    exported = cache / 'native-export/ExportedProject/Assets'
    history = json.loads((ROOT / HISTORY).read_bytes())
    catalog = json.loads((ROOT / CATALOG).read_bytes())
    original_bindings = json.loads((ROOT / BINDINGS).read_bytes())
    inputs = {HISTORY: sha(ROOT / HISTORY)}
    for path in (ROOT / DESTINATION).rglob('*'):
        if path.is_file():
            inputs[path.relative_to(ROOT).as_posix()] = sha(path)
    shutil.copytree(ROOT / DESTINATION, stage / DESTINATION, dirs_exist_ok=True)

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

    bindings = shared_bindings()
    scripts = {key: dict(runtime='unity/Assets/Game/Runtime/Official/' + folder + '/' + name + '.cs')
        for key, (folder, name) in bindings['MAPPED'].items()}
    for category in ('source_scripts', 'external_scripts', 'reference_scripts'):
        scripts.update({key: dict(runtime=row['runtime']) for key, row in bindings[category].items()})
    scripts.update({row['file_id']: dict(runtime=row['migrated']['path']) for row in history['application']})
    roots = {row['id']: row['resource'].removeprefix('Combat/PartnerHpBars/') + '.prefab' for row in catalog['graphs']}
    # The original configuration is a ScriptableObject, not a prefab.
    roots['config'] = 'ScriptableConfig/Modules/Fight/GamePlayManagerConfig.asset'
    assert all((ROOT / DESTINATION / name).is_file() for name in roots.values())
    os.environ['ZJCS_VALIDATION_DIR'] = str(work)
    build(DEST=ROOT / DESTINATION, DATA=ROOT / CATALOG,
        RECEIPT=work / 'current-native-conversion.json', ROOTS={}, graph_roots=roots,
        MAPPED={}, native_script_bindings=scripts, native_preprocess=extract_hp_subtree,
        family='PartnerHpBars', shader_prefix='PartnerHp_', generator=Path(__file__),
        native_manifest=source.version, native_cache=cache, native_export_name='native-export',
        staging_root=stage, metadata_writer=metadata,
        operation='Replace only installed complete HpBarGame subtrees, their faction configuration and actual dependencies. Preserve the existing partner selection, native local objects, UI bindings, paths and GUIDs. Runtime source provenance remains separate.')
    selected = []
    for row in original_bindings['partners']:
        key = str(row['entityId'])
        path = exported / roots[key]
        docs = documents(path)
        transforms = {identity: value['Transform'] for identity, value in docs.items() if 'Transform' in value}
        hp, = [value for value in transforms.values()
            if docs[value['m_GameObject']['fileID']]['GameObject']['m_Name'] == 'HpBarGame']
        ui = transforms[hp['m_Father']['fileID']]
        lockers = [docs[item['component']['fileID']]['MonoBehaviour']
            for item in docs[ui['m_GameObject']['fileID']]['GameObject']['m_Component']
            if 'MonoBehaviour' in docs[item['component']['fileID']]
            and docs[item['component']['fileID']]['MonoBehaviour']['m_Script']['fileID'] == -1546634475]
        locker, = lockers
        identity = locker['mParentTransform']['fileID'] or hp['m_Father']['fileID']
        names = []
        while identity:
            node = transforms[identity]
            names.insert(0, str(docs[node['m_GameObject']['fileID']]['GameObject']['m_Name']))
            identity = node['m_Father']['fileID']
        selected.append(dict(entityId=row['entityId'], lockParentPath='/'.join(names)))
    code = source.prepared_path / 'official-code'
    with CurrentNativeApk(cache, source.version) as apk:
        assets = read_asset_manifest(source.manifest_bytes('DefaultPackage'))
        asset, = [row for row in assets if row['path'].endswith('/game_settings.g.bytes')]
        obj = apk.asset(asset['bundle'], '/game_settings.g.bytes')
        raw = obj.read().m_Script
        if isinstance(raw, str):
            raw = raw.encode('utf-8', 'surrogateescape')
        payload = source.prepared_path / 'official-data/game_settings.g.bytes'
        assert bytes(raw) == payload.read_bytes()
        battle = Constructors(code).table(bytes(raw), 'TbGameSettings')['Battle']
        enum = code / 'common-source/Common/StageType.cs'
        colors = dict(legionStageType=int(re.search(r'LegionPlunder = (\d+)', enum.read_text(encoding='utf-8-sig'))[1]),
            onlyFactionStages=battle['SetHpColorOnlyOnFactionStageType'],
            multipleGroupStages=battle['MultipleGroupIncludeRealPlayerStage'])
        faction = dict(source=apk.provenance(obj), payload=dict(path=payload.relative_to(ROOT).as_posix(), sha256=sha(payload)),
            enum=dict(path=enum.relative_to(ROOT).as_posix(), sha256=sha(enum)), fields=colors)
    current_bindings = dict(manifest=source.version, partners=selected, colors=colors)
    assert layout(original_bindings) == layout(current_bindings), 'Review changed partner binding schema'
    (stage / BINDINGS).write_text(json.dumps(current_bindings, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    current_catalog = dict(catalog, manifest=source.version)
    (stage / CATALOG).write_text(json.dumps(current_catalog, indent=2) + '\n', encoding='utf-8')
    converted = json.loads((work / 'current-native-conversion.json').read_bytes())
    for row in converted['outputs']:
        if row['path'] == (stage / CATALOG).relative_to(ROOT).as_posix():
            row['sha256'] = sha(stage / CATALOG)
    converted['outputs'].extend(dict(path=path.relative_to(ROOT).as_posix(), sha256=sha(path))
        for path in (stage / BINDINGS, stage / (BINDINGS + '.meta')))
    (work / 'current-native-conversion.json').write_text(json.dumps(converted, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'current-hp-bindings.json').write_text(json.dumps(faction, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (work / 'inputs.json').write_text(json.dumps(inputs, indent=2) + '\n', encoding='utf-8')
    finalize(work, destination=DESTINATION, catalog=CATALOG, family='partner-hp')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
