"""Reinstall an existing minimap catalog using authenticated current projections."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess

import yaml

from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper
from refresh_current_minimap_resource_configuration import layout


RECEIPT = 'assets/reference/official-map/current-minimap-resource-catalog-source-manifest.json'
CONFIG = 'assets/reference/official-map/current-minimap-resource-configuration-source-manifest.json'
PREFABS = 'assets/reference/official-map/current-minimap-native-prefabs-source-manifest.json'
MANAGER = 'assets/reference/official-map/current-minimap-resource-manager-source-manifest.json'
SPRITES = 'assets/reference/current-existing-sprites-source-manifest.json'
CATALOG = 'unity/Assets/Game/Resources/Map13/Native/minimap-resource-point-assets.asset'
DEST = 'unity/Assets/Official/World/Map/13/NativeMiniMapResourcePoints/'
CURRENT = 'unity/Assets/Official/World/Map/13/NativeMiniMapResourcesCurrent/'


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    inputs, staged, outputs, dependencies = {}, {}, [], []

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    def receipt(path):
        result = json.loads(read(path))
        assert result['manifest'] == source.version, path
        assert result['apk_sha256'] == source.apk_sha256, path
        return result

    def verified(row, provenance):
        raw, meta = read(row['path']), read(row['path'] + '.meta')
        assert sha(raw) == row['sha256'], row['path']
        assert sha(meta) == row['meta_sha256'], row['path']
        dependencies.append(dict(path=row['path'], sha256=sha(raw), receipt=provenance))
        return raw, guid(meta)

    def previous(path):
        assert deleted[path]['kind'] == 'obsolete_payload'
        assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        raw = historical(removal['head'], path)
        if sha(raw) != deleted[path]['sha256']:
            raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        assert sha(raw) == deleted[path]['sha256'], path
        return raw, historical(removal['head'], path + '.meta')

    config = {r['path']: r for r in receipt(CONFIG)['outputs']}
    for name in ('resource-point-data.json', 'resource-point-manager-fields.json'):
        path = DEST + name
        old, meta = previous(path)
        payload, _ = verified(config[CURRENT + name], CONFIG)
        before, after = defaultdict(set), defaultdict(set)
        layout(json.loads(old), before)
        layout(json.loads(payload), after)
        assert before == after, ('JSON format changed', path)
        staged[path], staged[path + '.meta'] = payload, meta
        outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
            projection=CONFIG, source_path=CURRENT + name,
            format='Identical JSON field/type layout; direct replacement'))

    old, meta = previous(CATALOG)
    old_docs = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
    local_id, = old_docs
    old_value = old_docs[local_id]['MonoBehaviour']
    current_catalog = CURRENT + 'Resources/Map13/Native/current-resource-point-assets.asset'
    raw, _ = verified(config[current_catalog], CONFIG)
    current_docs = documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
    value = deepcopy(next(iter(current_docs.values()))['MonoBehaviour'])
    assert set(value) == set(old_value)
    assert value['m_Name'] == old_value['m_Name']
    assert value['m_Script'] == old_value['m_Script']
    # Unity's empty editor identifier is exported as either an empty scalar
    # or an empty string; retain the existing serialization spelling.
    assert not value['m_EditorClassIdentifier'] and not old_value['m_EditorClassIdentifier']
    value['m_EditorClassIdentifier'] = old_value['m_EditorClassIdentifier']
    script_guid = value['m_Script']['guid']
    script = 'unity/Assets/Game/Runtime/Offline/World/NativeMap13MiniMapResources/MiniMapResourcePointAssets.cs'
    read(script)
    assert guid(read(script + '.meta')) == script_guid

    manager_rows = receipt(MANAGER)['outputs']
    manager_row, = manager_rows
    manager_raw, manager_guid = verified(manager_row, MANAGER)
    manager_ref = old_value['ManagerPrefab']
    assert manager_guid == manager_ref['guid']
    assert 'GameObject' in documents(manager_raw.decode('utf-8-sig'))[manager_ref['fileID']]
    value['ManagerPrefab'] = deepcopy(manager_ref)

    board_rows = {r['path']: r for r in receipt(PREFABS)['outputs']}
    old_boards = {r['RefreshGroup']: r for r in old_value['Boards']}
    assert set(old_boards) == {r['RefreshGroup'] for r in value['Boards']}
    fields = json.loads(staged[DEST + 'resource-point-manager-fields.json'])
    groups = {r['Key']: r['Value']['mAssetGuid'] for r in fields['mResourceLayerPrefabGuidDict']['mSerializeBuffer']}
    for board in value['Boards']:
        group = board['RefreshGroup']
        assert board['OriginalGuid'] == groups[group]
        path = DEST + f'Prefabs/Map/Map_13/MiniMap/MapResourcePoint13/ResourcePoint_13_{group}.prefab'
        board_raw, board_guid = verified(board_rows[path], PREFABS)
        ref = old_boards[group]['Prefab']
        assert board_guid == ref['guid']
        docs = documents(board_raw.decode('utf-8-sig'))
        assert 'GameObject' in docs[ref['fileID']]
        assert any(d.get('MonoBehaviour', {}).get('mRefreshGroup') == group for d in docs.values())
        board['Prefab'] = deepcopy(ref)

    sprite_rows = {r['guid']: r for r in receipt(SPRITES)['sprites']}
    old_icons = {r['Path']: r for r in old_value['Icons']}
    assert set(old_icons) == {r['Path'] for r in value['Icons']}
    for icon in value['Icons']:
        ref = old_icons[icon['Path']]['Sprite']
        row = sprite_rows[ref['guid']]
        sprite_raw, sprite_guid = verified(row, SPRITES)
        assert sprite_guid == ref['guid'] and row['local_file_id'] == ref['fileID']
        assert documents(sprite_raw.decode('utf-8-sig'))[ref['fileID']]['Sprite']['m_Name'] == icon['Path'].rsplit('/', 1)[1]
        icon['Sprite'] = deepcopy(ref)
    for field, name in [('SourceData', 'resource-point-data.json'), ('ManagerFields', 'resource-point-manager-fields.json')]:
        value[field] = dict(fileID=4900000, guid=guid(staged[DEST + name + '.meta']), type=3)
        assert value[field] == old_value[field]
    payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
        yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)).encode()
    before, after = defaultdict(set), defaultdict(set)
    layout(old_value, before)
    layout(value, after)
    assert before == after, 'Catalog format changed'
    staged[CATALOG], staged[CATALOG + '.meta'] = payload, meta
    outputs.append(dict(path=CATALOG, sha256=sha(payload), meta_sha256=sha(meta),
        projection=CONFIG, source_path=current_catalog,
        format='Identical catalog layout; retain local loading GUIDs and current dependencies'))
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())],
        dependencies=dependencies, outputs=outputs,
        operation='Reinstall only the existing resource-point catalog and two JSON projections; use authenticated current data and existing local asset identities'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    plan = dict(head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(),
        inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})
    (work / 'install-plan.json').write_bytes(encode(plan))
    print(json.dumps(dict(outputs=len(outputs), files=len(staged), dependencies=len(dependencies), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
