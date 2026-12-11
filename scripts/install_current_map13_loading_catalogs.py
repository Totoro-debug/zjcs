"""Rebuild existing local catalogs using current official addresses and assets."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from bind_current_existing_font_copies import native_match
from current_native_apk import CurrentNativeApk
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_map13_flag_data import clean_yaml
from install_current_weapon_prefabs import schemas
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper


RECEIPT = 'assets/reference/official-map/current-map13-loading-catalogs-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/World/NativeMap13/NativeMap13AssetCatalog.cs'
TARGETS = {
    'native-flag-scene-catalog': 'assets/reference/official-map/current-map13-flag-prefabs-source-manifest.json',
    'native-npc-story-playables-catalog': 'assets/reference/official-map/current-map13-npc-playable-prefabs-source-manifest.json',
}


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def stage(work, removal_path, targets=TARGETS, receipt=RECEIPT):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / receipt).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    inputs, staged, outputs = {}, {}, []

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    read(SCRIPT)
    script_guid = guid(read(SCRIPT + '.meta'))
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        read(union['path'])
        manifest = source.manifest_bytes('DefaultPackage', apk.archive)
        apk_manifest_entry, = [name for name in apk.archive.namelist()
            if name.startswith('assets/yoo/DefaultPackage/PackageManifest_') and name.endswith('.bytes')]
        apk_manifest = apk.archive.read(apk_manifest_entry)
        routes = read_asset_manifest(apk_manifest) + read_asset_manifest(manifest)
        by_guid = {r['guid']: r for r in routes if r['guid']}
        by_path = {r['path'].casefold(): r for r in routes}
        for name, receipt_path in targets.items():
            path = name if name.startswith('unity/') else 'unity/Assets/Game/Resources/Map13/Native/' + name + '.asset'
            assert deleted[path]['kind'] == 'obsolete_payload'
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != deleted[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == deleted[path]['sha256'], path
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            docs = documents(old.decode('utf-8-sig').replace('\r\n','\n'))
            local_id, = docs
            value = docs[local_id]['MonoBehaviour']
            assert value['m_Script'] == dict(fileID=11500000, guid=script_guid, type=3)
            assert set(value) == {'m_ObjectHideFlags', 'm_CorrespondingSourceObject', 'm_PrefabInstance',
                'm_PrefabAsset', 'm_GameObject', 'm_Enabled', 'm_EditorHideFlags', 'm_Script',
                'm_Name', 'm_EditorClassIdentifier', 'Bindings'}
            proof = json.loads(read(receipt_path))
            assert proof['manifest'] == source.version and proof['apk_sha256'] == source.apk_sha256
            assets = {}
            for row in proof['outputs']:
                raw, asset_meta = read(row['path']), read(row['path'] + '.meta')
                assert sha(raw) == row['sha256'] and sha(asset_meta) == row['meta_sha256']
                assets[guid(asset_meta)] = row, raw
            bindings, seen, sources = [], set(), []
            for previous in value['Bindings']:
                address = previous['OfficialPath']
                assert address not in seen
                seen.add(address)
                row, raw = assets[previous['Asset']['guid']]
                route = by_guid.get(address) if re.fullmatch('[a-f0-9]{32}', address) else by_path.get((address + '.prefab').casefold())
                expected_id = row['source']['path_id']
                if route:
                    matches = {(obj.assets_file.name, obj.path_id): obj for name, ptr in apk.container(route['bundle'])
                        for obj in [ptr.deref()] if name.casefold() == route['path'].casefold()
                        and obj.type.name == 'GameObject' and str(obj.path_id) == expected_id}
                    native, = matches.values()
                else:
                    # A partition can reference a prefab inside its bundle even
                    # when that prefab has no independent addressable row.
                    assert not re.fullmatch('[a-f0-9]{32}', address), address
                    bundle = row['source']['bundle']
                    matches = {(obj.assets_file.name, obj.path_id): obj for name, ptr in apk.container(bundle)
                        for obj in [ptr.deref()] if name.casefold() == (address + '.prefab').casefold()
                        and obj.type.name == 'GameObject' and str(obj.path_id) == expected_id}
                    native, = matches.values()
                    route = dict(path=address + '.prefab', bundle=bundle, origin='current native bundle container')
                assert native.type.name == 'GameObject' and native_match(row, native, apk), route
                local_docs = documents(raw.decode('utf-8-sig').replace('\r\n','\n'))
                root = local_docs[previous['Asset']['fileID']]['GameObject']
                assert root['m_Name'] == native.peek_name()
                object_row, = [r for r in row['objects'] if r['local_file_id'] == previous['Asset']['fileID']]
                assert object_row['source'] == apk.provenance(native)
                assert object_row['object_sha256'] == sha(native.get_raw_data())
                bindings.append(dict(OfficialPath=address, Asset=deepcopy(previous['Asset'])))
                sources.append(dict(address=address, route=route, source=apk.provenance(native),
                    object_sha256=sha(native.get_raw_data()), path=row['path'], sha256=row['sha256'], receipt=receipt_path))
            assert len(bindings) == len({(r['Asset']['guid'],r['Asset']['fileID']) for r in bindings})
            value['Bindings'] = bindings
            payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
                yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
            assert schemas(old) == schemas(payload), path
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), bindings=sources,
                format='Same existing local address-to-asset catalog fields and loading GUIDs; direct replacement'))
    staged[receipt] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        asset_manifest_sha256=sha(manifest), inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        apk_asset_manifest=dict(entry=apk_manifest_entry, sha256=sha(apk_manifest)),
        operation='Rebuild only selected existing loading catalogs; resolve each existing official path or GUID through current official manifests or native bundle containers, and bind the exact current native root to its authenticated installed prefab'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(catalogs=len(outputs), files=len(staged), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--receipt', default=RECEIPT)
    parser.add_argument('--catalog', action='append', default=[], metavar='EXISTING_PATH=CURRENT_PREFAB_RECEIPT')
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), dict(item.split('=',1) for item in args.catalog) or TARGETS,args.receipt)
    else:
        install(args.work.resolve())
