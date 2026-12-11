"""Reinstall the existing stele catalog from current entity playable pointers."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_map13_flag_data import clean_yaml
from install_current_weapon_prefabs import schemas
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from refresh_current_battle_bgm_assets import Dumper


CATALOG = 'unity/Assets/Game/Resources/Map12/Native/stele-playables-catalog.asset'
PREFABS = 'assets/reference/official-map/current-stele-native-prefabs-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Official/StelePlayables/OfficialStelePlayableCatalog.cs'
RECEIPT = 'assets/reference/official-map/current-stele-playable-catalog-source-manifest.json'


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    assert not (ROOT / CATALOG).exists() and not (ROOT / (CATALOG + '.meta')).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    row, = [r for r in removal['removal'] if r['path'] == CATALOG]
    old = historical(removal['head'], CATALOG)
    if sha(old) != row['sha256']:
        old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    assert sha(old) == row['sha256'] and row['kind'] == 'obsolete_payload'
    meta = clean_yaml(historical(removal['head'], CATALOG + '.meta'))
    inputs, assets, bindings = {}, {}, []

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    read(SCRIPT)
    script_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(SCRIPT + '.meta'))[1].decode()
    docs = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
    local_id, = docs
    value = docs[local_id]['MonoBehaviour']
    assert value['m_Script'] == dict(fileID=11500000, guid=script_guid, type=3)
    proof = json.loads(read(PREFABS))
    assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
    for row in proof['outputs']:
        raw, asset_meta = read(row['path']), read(row['path'] + '.meta')
        assert sha(raw) == row['sha256'] and sha(asset_meta) == row['meta_sha256']
        asset_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', asset_meta)[1].decode()
        assets[row['source']['bundle'], row['source']['path_id']] = row, raw, asset_guid
    native_cache = source.prepared_path / 'native-conversion'
    schema = CurrentSchemas(native_cache / 'inputs/Managed')
    with CurrentNativeApk(native_cache, source.version) as apk:
        union = apk.native_union_identity
        read(union['path'])
        assert [r['entityClassId'] for r in value['entries']] == [6650, 6655]
        for entry in value['entries']:
            identity = entry['entityClassId']
            relative = f'Prefabs/Map/Map_12/EntityDisplays/WorldGamePlay/{identity}_12_view.prefab'
            native_meta = read((native_cache / 'native-export/ExportedProject/Assets' / (relative + '.meta')).relative_to(ROOT).as_posix())
            bundle = re.search(rb'(?m)^  assetBundleName: (\S+)', native_meta)[1].decode() + '.bundle'
            root = apk.asset(bundle, f'/{identity}_12_view.prefab')
            driver, = [p.component.deref() for p in root.read().m_Component if p.component.deref().type.name == 'MonoBehaviour']
            fields = schema.read(driver)
            assert driver.read(check_read=False).m_Script.read().m_ClassName == 'ECViewDriver'
            state, = [r['data'] for r in fields['references']['RefIds'] if r['type']['class'] == 'ECPeriodicityInteractionStateView']
            for field in ('mCanInteractionPlayable', 'mEndInteractionPlayable'):
                obj = pointer(state[field], driver)
                current_source = apk.provenance(obj)
                row, raw, asset_guid = assets[current_source['bundle'], current_source['path_id']]
                previous = entry[field]
                assert previous['guid'] == asset_guid
                current_object, = [o for o in row['objects'] if o['local_file_id'] == previous['fileID']]
                assert current_object['type'] == 'GameObject' and current_object['source'] == current_source
                assert current_object['object_sha256'] == sha(obj.get_raw_data())
                assert documents(raw.decode('utf-8-sig'))[previous['fileID']]['GameObject']['m_Name'] == obj.peek_name()
                entry[field] = deepcopy(previous)
                bindings.append(dict(entity=identity, field=field, source=current_source, object_sha256=sha(obj.get_raw_data()),
                    entity_source=apk.provenance(driver), entity_object_sha256=sha(driver.get_raw_data()), path=row['path'], sha256=row['sha256']))
    payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
        yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
    assert schemas(old) == schemas(payload)
    staged = {CATALOG: payload, CATALOG + '.meta': meta}
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())],
        outputs=[dict(path=CATALOG, sha256=sha(payload), meta_sha256=sha(meta), bindings=bindings,
            format='Same two-entity local catalog layout; direct replacement')],
        operation='Bind only existing stele playable catalog entries to the exact current periodicity-view component pointers and authenticated installed current prefab roots'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(catalogs=1, bindings=len(bindings), work=str(work))))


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
