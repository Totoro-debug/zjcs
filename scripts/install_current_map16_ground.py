"""Install the same-format current ground palette and bind the existing minimap catalog."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from inventory_resource_source_versions import records
from prepare_unity_map10_battle_data import json_bytes
from prepare_unity_map16_battle_data import sha


def install(work, selection_path):
    assert work.parent == ROOT / 'output/validation' and selection_path.is_relative_to(work)
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    source = OfficialSource()
    folder = work / 'map16-ground-current'
    graph_raw, palette_raw = (folder / 'plan.json').read_bytes(), (folder / 'palette-plan.json').read_bytes()
    plan, palette = json.loads(graph_raw), json.loads(palette_raw)
    assert plan['manifest'] == palette['manifest'] == source.version
    assert plan['apk_sha256'] == palette['apk_sha256'] == source.apk_sha256
    assert palette['graph_plan_sha256'] == sha(graph_raw) and not palette['format_changed']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = {}
    def read(name):
        assert name not in dirty or name == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    for name, expected in dict(plan['inputs'], **palette['inputs']).items():
        assert sha(read(name)) == expected, name
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row for row in selection['covered']}
    proof_records, dependencies = {}, {}
    def current_dependency(name):
        if name in dependencies:
            return
        raw, meta = read(name), read(name + '.meta')
        assert name in covered, ('Missing current dependency identity', name)
        selected = None
        for proof in covered[name]['proofs']:
            if proof['manifest'] != source.version or proof['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                continue
            proof_name = proof['receipt']
            if proof_name not in proof_records:
                proof_raw = read(proof_name)
                assert sha(proof_raw) == selection['receipts'][proof_name]
                proof_records[proof_name] = set((path, digest, version, pointer) for path, digest, version, pointer, _ in records(json.loads(proof_raw)))
            if (name, proof['sha256'], source.version, proof['pointer']) in proof_records[proof_name]:
                selected = proof
                break
        assert selected, ('No stable path-specific current dependency proof', name)
        if selected.get('meta_sha256'):
            assert sha(meta) == selected['meta_sha256']
        dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta),
            current_proof=dict(path=selected['receipt'], sha256=inputs[selected['receipt']], pointer=selected['pointer'], output_sha256=selected['sha256']))
    ground, = [row for row in plan['items'] if row['kind'] == 'ground']
    minimap, = [row for row in plan['items'] if row['kind'] == 'minimapGround']
    assert minimap['same_graph'] and minimap['same_external_table'] and not minimap['changed_objects']
    assert ground['same_external_table'] and ground['changed_objects'] == [palette['native_tilemap_path_id']]
    target = palette['output']['path']
    raw = (folder / 'current-ground.prefab').read_bytes()
    assert sha(raw) == palette['output']['sha256'] and sha(read(target)) == palette['output']['previous_sha256']
    assert sha(read(target + '.meta')) == palette['output']['meta_sha256']
    catalog = 'unity/Assets/Official/World/Map/16/NativeMiniMapCurrent/Resources/Map16/Native/mini-map-regions.asset'
    previous_catalog = None
    for item in plan['items']:
        history = json.loads(read(item['history']))
        assert history['manifest'] == '884_156692' and history['mapClassId'] == 16
        for name, expected in history['outputs'].items():
            if name.endswith('.meta'):
                continue
            if name == target:
                assert sha(read(name)) == expected
            elif name == catalog:
                previous_catalog = read(name)
                assert sha(previous_catalog) == expected
                assert sha(read(name + '.meta')) == history['outputs'][name + '.meta']
            else:
                current_dependency(name)
    assert previous_catalog is not None
    body = previous_catalog.split(b'\n', 3)[3]
    data = yaml.load(body, Loader=yaml.CSafeLoader)['MonoBehaviour']
    assert data['MapClassId'] == 16
    guid = lambda name: re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(name + '.meta'))[1].decode()
    assert data['Ground']['guid'] == guid(minimap['path']) and minimap['path'] in dependencies
    native_regions = json.loads(read(minimap['history']))
    old_bindings = {row['guid']: row for row in native_regions['original_resource_bindings']}
    manifest_raw = source.manifest_bytes('DefaultPackage')
    assets = {row['guid']: row for row in read_asset_manifest(manifest_raw)}
    assert len(data['Regions']) == len(old_bindings) == 43
    region_bindings = []
    for row in data['Regions']:
        original = old_bindings[row['OriginalGuid']]
        current = assets[row['OriginalGuid']]
        assert current['path'] == original['path'] and current['bundle'] == original['bundle']
        local_path = 'unity/Assets/Official/World/Map/16/NativeMiniMapCurrent/Regions/' + Path(current['path']).name
        assert row['Prefab']['guid'] == guid(local_path) and local_path in dependencies
        region_bindings.append(dict(original_guid=row['OriginalGuid'], current_asset=current,
                                    path=local_path, sha256=dependencies[local_path]['sha256']))
    outputs = [palette['output'], dict(path=catalog, previous_sha256=sha(previous_catalog), sha256=sha(previous_catalog),
                                      meta_sha256=sha(read(catalog + '.meta')))]
    compact_graphs = copy.deepcopy(plan['items'])
    for row in compact_graphs:
        row.pop('field_differences')
    read(Path(__file__).relative_to(ROOT).as_posix())
    read('scripts/official_manifest.py')
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, mapClassId=16, format_changed=False,
        inputs={name: digest for name, digest in inputs.items() if name not in (target, catalog)},
        native_graphs=compact_graphs, current_dependencies=list(dependencies.values()), palette_change=palette,
        current_asset_manifest_sha256=sha(manifest_raw), region_bindings=region_bindings, outputs=outputs,
        operation='Replace only the current three RGB values of the existing UnderObject Tilemap palette entry. Native hierarchy, remaining field values and external reference tables are unchanged. Existing ground dependencies and minimap region prefabs retain path-specific current source proofs; bind the unchanged catalog to the current asset addresses and preserve resource metadata.',
        generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(), sha256=sha(Path(__file__).read_bytes())))
    receipt = ROOT / 'assets/reference/official-map/current-map16-ground-source-manifest.json'
    assert not receipt.exists()
    for name, expected in inputs.items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    (ROOT / target).write_bytes(raw)
    (ROOT / catalog).write_bytes(previous_catalog)
    receipt.write_bytes(json_bytes(proof))
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256']
    print('Installed current ground RGB values and existing minimap catalog; current dependencies:', len(dependencies), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    args = parser.parse_args()
    install(args.work.resolve(), args.selection.resolve())
