"""Bind only the installed minimap marker catalog entries to current prefab sources."""
import argparse
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from inventory_resource_source_versions import records
from prepare_unity_map16_battle_data import sha
from prepare_unity_map10_battle_data import json_bytes

HISTORY = 'assets/reference/official-map/mainline-current-minimap-markers-source-manifest.json'
TARGET = 'unity/Assets/Official/World/Shared/NativeMiniMapMarkersCurrent/Resources/MainlineMiniMap/current-marker-assets.asset'
RECEIPT = 'assets/reference/official-map/current-minimap-marker-catalog-source-manifest.json'


def stage(work, selection_path):
    assert work.parent == ROOT / 'output/validation' and selection_path.is_relative_to(ROOT / 'output/validation')
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, proof_cache = {}, {}
    def read(name):
        assert name not in dirty or name == Path(__file__).relative_to(ROOT).as_posix(), ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw
    history = json.loads(read(HISTORY))
    assert history['manifest'] == '884_156692'
    raw, meta = read(TARGET), read(TARGET + '.meta')
    assert sha(raw) == history['outputs'][TARGET] and sha(meta) == history['outputs'][TARGET + '.meta']
    data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
    assert data['m_Script']['guid'] == '31f715a104a399b4cb62a7eb627ed35b'
    assert len(data['Bindings']) == len({row['OfficialPath'] for row in data['Bindings']}) == len(history['root_source'])
    local_guids = {}
    for name in history['outputs']:
        if not name.endswith('.prefab'):
            continue
        guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(name + '.meta'))[1].decode()
        assert guid not in local_guids
        local_guids[guid] = name
    native_paths = {row['source']['nativeSource'].split('/ExportedProject/', 1)[1] for row in history['root_source']}
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row for row in selection['covered']}
    manifest_raw = source.manifest_bytes('DefaultPackage')
    assets = {row['path']: row for row in read_asset_manifest(manifest_raw)}
    bindings = []
    for binding in data['Bindings']:
        original_path = 'Assets/Prefabs/' + binding['OfficialPath']
        assert original_path in native_paths and original_path in assets
        local = local_guids[binding['Asset']['guid']]
        assert Path(local).name == Path(original_path).name and local in covered
        prefab, prefab_meta = read(local), read(local + '.meta')
        assert binding['Asset']['type'] == 3
        assert re.search(rb'(?m)^--- !u!1 &' + str(binding['Asset']['fileID']).encode() + rb'\r?$', prefab)
        selected = None
        for proof in covered[local]['proofs']:
            if proof['manifest'] != source.version or proof['sha256'] not in (sha(prefab), sha(prefab.replace(b'\r\n', b'\n'))):
                continue
            proof_name = proof['receipt']
            if proof_name not in proof_cache:
                proof_raw = read(proof_name)
                assert sha(proof_raw) == selection['receipts'][proof_name]
                proof_cache[proof_name] = set((path, digest, version, pointer) for path, digest, version, pointer, _ in records(json.loads(proof_raw)))
            if (local, proof['sha256'], source.version, proof['pointer']) in proof_cache[proof_name]:
                selected = proof
                break
        assert selected, ('No stable current marker prefab source', local)
        if selected.get('meta_sha256'):
            assert sha(prefab_meta) == selected['meta_sha256']
        bindings.append(dict(official_path=binding['OfficialPath'], current_asset=assets[original_path],
            prefab=dict(path=local, sha256=sha(prefab), meta_sha256=sha(prefab_meta), reference=binding['Asset']),
            current_proof=dict(path=selected['receipt'], sha256=inputs[selected['receipt']], pointer=selected['pointer'], output_sha256=selected['sha256'])))
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/official_manifest.py',
                 'scripts/inventory_resource_source_versions.py'):
        read(name)
    for name, expected in inputs.items():
        assert sha((ROOT / name).read_bytes()) == expected
    folder = work / 'marker-catalog-current'
    folder.mkdir(exist_ok=True)
    (folder / 'plan.json').write_bytes(json_bytes(dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
        inputs=inputs, current_asset_manifest_sha256=sha(manifest_raw), bindings=bindings,
        outputs=[dict(path=TARGET, sha256=sha(raw), meta_sha256=sha(meta))],
        operation='Bind only the existing minimap marker catalog entries to the current asset manifest and current path-specific prefab proofs. Preserve the ordered logical paths, catalog payload, local GameObject file IDs and GUID references; do not convert unused markers.')))
    print('Staged current existing minimap marker catalog:', len(bindings), 'bindings', flush=True)


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    plan = json.loads((work / 'marker-catalog-current/plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    assert not plan['format_changed'] and not (ROOT / RECEIPT).exists()
    for name, expected in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    for row in plan['outputs']:
        path = ROOT / row['path']
        raw = path.read_bytes()
        assert sha(raw) == row['sha256'] and sha(Path(str(path) + '.meta').read_bytes()) == row['meta_sha256']
        path.write_bytes(raw)
    (ROOT / RECEIPT).write_bytes(json_bytes(dict(plan, installed=True)))
    print('Bound existing current minimap marker catalog.', flush=True)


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
