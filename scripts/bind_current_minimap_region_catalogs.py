"""Bind existing minimap region catalogs to current region IDs and prefab addresses."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from official_apk import Apk
from official_manifest import read_asset_manifest
from official_tables import Constructors
from inventory_resource_source_versions import records
from prepare_unity_map16_battle_data import sha
from prepare_unity_map10_battle_data import json_bytes

RECEIPT = 'assets/reference/official-map/current-minimap-region-catalogs-source-manifest.json'


def stage(work, selection_path):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    assert selection_path.is_relative_to(ROOT / 'output/validation')
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, dependency_cache, proof_cache = {}, {}, {}
    def read(name):
        assert name not in dirty or name == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row for row in selection['covered']}
    def dependency(name, reference):
        if name not in dependency_cache:
            raw, meta = read(name), read(name + '.meta')
            assert name in covered, ('Missing current prefab proof', name)
            selected = None
            for proof in covered[name]['proofs']:
                if proof['manifest'] != source.version or proof['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                    continue
                proof_name = proof['receipt']
                if proof_name not in proof_cache:
                    proof_raw = read(proof_name)
                    assert sha(proof_raw) == selection['receipts'][proof_name]
                    proof_cache[proof_name] = set((path, digest, version, pointer) for path, digest, version, pointer, _ in records(json.loads(proof_raw)))
                if (name, proof['sha256'], source.version, proof['pointer']) in proof_cache[proof_name]:
                    selected = proof
                    break
            assert selected, ('No stable path-specific current proof', name)
            if selected.get('meta_sha256'):
                assert sha(meta) == selected['meta_sha256']
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            dependency_cache[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), guid=guid,
                proof=dict(path=selected['receipt'], sha256=inputs[selected['receipt']], pointer=selected['pointer'], output_sha256=selected['sha256']))
        row = dependency_cache[name]
        assert row['guid'] == reference['guid'] and reference['type'] == 3
        assert re.search(rb'(?m)^--- !u!1 &' + str(reference['fileID']).encode() + rb'\r?$', (ROOT / name).read_bytes())
        return row
    code_root = source.prepared_path / 'official-code'
    constructors = Constructors(code_root)
    code_manifest = json.loads(read((source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code_manifest['manifest'] == source.version and code_manifest['apk_sha256'] == source.apk_sha256
    assert sha(read((code_root / 'global-metadata.dat').relative_to(ROOT).as_posix())) == code_manifest['metadata_sha256']
    with Apk.current() as apk:
        obj = apk.asset('config_luban_map', '/map_region.g.bytes')
        table_raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
        regions = constructors.table(table_raw, 'TbMapRegionInfo')
        table_source = dict(apk.provenance(obj), payload_sha256=sha(table_raw), object_sha256=sha(obj.get_raw_data()))
        manifest_raw = source.manifest_bytes('DefaultPackage', apk.archive)
        assets = {row['guid']: row for row in read_asset_manifest(manifest_raw)}
    outputs, catalogs, pending = [], [], []
    for map_id in range(10, 15):
        try:
            name = f'unity/Assets/Official/World/Map/{map_id}/NativeMiniMapCurrent/Resources/Map{map_id}/Native/mini-map-regions.asset'
            history_name = f'assets/reference/official-map/map{map_id}-current-minimap-regions-source-manifest.json'
            history = json.loads(read(history_name))
            assert history['manifest'] == '884_156692' and history['mapClassId'] == map_id
            raw, meta = read(name), read(name + '.meta')
            assert sha(raw) == history['outputs'][name] and sha(meta) == history['outputs'][name + '.meta']
            data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
            assert data['MapClassId'] == map_id and data['m_Script']['guid'] == 'f563da324a71f1e439df54942cd792aa'
            original = {row['guid']: row for row in history['original_resource_bindings']}
            assert len(data['Regions']) == len(original) and {row['OriginalGuid'] for row in data['Regions']} == set(original)
            ground_name = name.rsplit('/', 1)[0] + '/mini-map-ground.prefab'
            ground = dependency(ground_name, data['Ground'])
            bindings, region_ids = [], []
            for row in data['Regions']:
                asset = assets[row['OriginalGuid']]
                assert asset['path'] == original[row['OriginalGuid']]['path'] and asset['bundle'] == original[row['OriginalGuid']]['bundle']
                match = re.fullmatch(r'RegionGround_(\d+)\.prefab', Path(asset['path']).name)
                assert match, ('Unexpected current region filename', asset['path'])
                region_ids.append(int(match[1]))
                local = f'unity/Assets/Official/World/Map/{map_id}/NativeMiniMapCurrent/Regions/' + Path(asset['path']).name
                current = dependency(local, row['Prefab'])
                bindings.append(dict(original_guid=row['OriginalGuid'], current_asset=asset, prefab=current))
            table_ids = [row['Region'] for row in regions if row['ClassId'] == map_id]
            assert len(set(table_ids)) == len(table_ids) and len(set(region_ids)) == len(region_ids)
            assert set(region_ids) == set(table_ids), ('Installed catalog scope differs from current official regions', map_id)
            catalogs.append(dict(mapClassId=map_id, path=name, ground=ground, regions=bindings, current_region_ids=table_ids))
            outputs.append(dict(path=name, sha256=sha(raw), meta_sha256=sha(meta)))
            print('Current minimap catalog:', map_id, 'regions:', len(bindings), flush=True)
        except (AssertionError, KeyError, FileNotFoundError) as error:
            pending.append(dict(mapClassId=map_id, reason=str(error)))
            print('Catalog needs further review:', map_id, str(error), flush=True)
    paths = [next(path for path in (code_root / 'common-source' / folder / (name + '.cs')
        for folder in ('Common', 'Common.LubanGen')) if path.is_file()) for name in constructors.sources]
    official_code = source.verify_code_files(sorted(paths))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/official_tables.py',
                 'scripts/official_manifest.py', 'scripts/inventory_resource_source_versions.py',
                 'unity/Assets/Game/Runtime/Presentation/World/MainlineMiniMapRegions/MainlineMiniMapRegionAssets.cs'):
        read(name)
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest
    folder = work / 'region-catalogs-current'
    folder.mkdir(exist_ok=True)
    (folder / 'plan.json').write_bytes(json_bytes(dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
        inputs=inputs, official_code=official_code, region_table=table_source, current_asset_manifest_sha256=sha(manifest_raw),
        catalogs=catalogs, outputs=outputs, pending=pending,
        operation='Bind only installed minimap region catalogs. Preserve catalog bytes, resource GUIDs and ordered prefab references after checking current official region IDs, current asset GUID/path/bundle addresses, current path-specific prefab proofs and local GameObject file IDs.')))


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    plan = json.loads((work / 'region-catalogs-current/plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['format_changed'] and plan['outputs'] and not (ROOT / RECEIPT).exists()
    for name, expected in dict(plan['inputs'], **plan['official_code']).items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    for row in plan['outputs']:
        target = ROOT / row['path']
        raw = target.read_bytes()
        assert sha(raw) == row['sha256'] and sha(Path(str(target) + '.meta').read_bytes()) == row['meta_sha256']
        target.write_bytes(raw)
    # Unresolved candidates stay in the owned workspace, not in active provenance.
    plan.pop('pending')
    (ROOT / RECEIPT).write_bytes(json_bytes(dict(plan, installed=True)))
    print('Bound current existing minimap catalogs:', [row['mapClassId'] for row in plan['catalogs']], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.mode == 'stage':
        assert args.selection
        stage(args.work.resolve(), args.selection.resolve())
    else:
        install(args.work.resolve())
