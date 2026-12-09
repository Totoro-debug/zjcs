"""Bind existing image/prefab resource catalogs to current assets and preserved local aliases."""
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

TARGETS = (
    'unity/Assets/Game/Resources/DailyChallenges/ActivityMonsterPrefabs.asset',
    'unity/Assets/Game/Resources/Home/HomeLevelUpImages.asset',
    *('unity/Assets/Game/Resources/Partners/OfficialPartner' + name + 'Images.asset' for name in
      ('Achievement', 'DialogueReward', 'GiftPage', 'Profile', 'Relationship', 'Roster')),
)
RECEIPT = 'assets/reference/current-image-resource-catalogs-source-manifest.json'
EXTRA = 'assets/reference/current-partner-got-gray-prefab-source-manifest.json'


def stage(work, selection_path, targets=TARGETS, receipt=RECEIPT, current_proofs=()):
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
    selection = json.loads(selection_path.read_bytes())
    assert selection['manifest'] == source.version
    covered = {row['path']: row for row in selection['covered']}
    remaining = {row['path']: row for row in selection['remaining']}
    for name in current_proofs:
        assert name.startswith('assets/reference/') and name.endswith('-source-manifest.json')
        encoded = read(name)
        document = json.loads(encoded)
        assert document['manifest'] == source.version and document['apk_sha256'] == source.apk_sha256
        selection['receipts'][name] = sha(encoded)
        for path, digest, version, pointer, meta in records(document):
            if version == source.version:
                covered.setdefault(path, dict(proofs=[]))['proofs'].append(dict(receipt=name, pointer=pointer,
                    manifest=version, sha256=digest, meta_sha256=meta))
    extra_raw = read(EXTRA)
    extra = json.loads(extra_raw)
    assert extra['manifest'] == source.version and extra['installed']
    for path, digest, version, pointer, meta in records(extra):
        if version == source.version:
            covered.setdefault(path, dict(proofs=[]))['proofs'].append(dict(receipt=EXTRA, pointer=pointer,
                manifest=version, sha256=digest, meta_sha256=meta))
    guid_path = work / 'image-catalog-guid-paths.json'
    lookup = json.loads(read(guid_path.relative_to(ROOT).as_posix()))
    manifest_raw = source.manifest_bytes('DefaultPackage')
    assets = read_asset_manifest(manifest_raw)
    by_guid = {row['guid']: row for row in assets}
    def keys(row):
        path = row['path']
        values = {path, path.rsplit('.', 1)[0]}
        if row['address']:
            values.add(row['address'])
        if path.startswith('Assets/Prefabs/'):
            relative = path.removeprefix('Assets/Prefabs/')
            values.update((relative, relative.rsplit('.', 1)[0]))
        return values
    by_key = {}
    for row in assets:
        for key in keys(row):
            by_key.setdefault(key, []).append(row)
    dependencies = {}
    def dependency(local, reference):
        if local in dependencies:
            raw = (ROOT / local).read_bytes()
            assert sha(raw) == dependencies[local]['sha256']
            if raw.startswith(b'%YAML'):
                assert re.search(rb'(?m)^--- !u!\d+ &' + str(reference['fileID']).encode() + rb'\r?$', raw), ('Missing local object', local)
            return dependencies[local]
        raw, meta = read(local), read(local + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == reference['guid']
        selected = None
        for proof in covered[local]['proofs']:
            if proof['manifest'] != source.version or proof['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                continue
            name = proof['receipt']
            if name not in proof_cache:
                proof_raw = read(name)
                if name != EXTRA:
                    assert sha(proof_raw) == selection['receipts'][name]
                proof_cache[name] = set((path, digest, version, pointer) for path, digest, version, pointer, _ in records(json.loads(proof_raw)))
            if (local, proof['sha256'], source.version, proof['pointer']) in proof_cache[name]:
                selected = proof
                break
        assert selected, ('No stable current resource proof', local)
        if selected.get('meta_sha256'):
            assert sha(meta) == selected['meta_sha256']
        if raw.startswith(b'%YAML'):
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(reference['fileID']).encode() + rb'\r?$', raw), ('Missing local object', local)
        elif reference['fileID'] == 4900000:
            assert local.endswith(('.json', '.txt', '.bytes', '.xml'))
        elif reference['fileID'] == 12800000:
            assert local.lower().endswith(('.ttf', '.otf'))
        else:
            raise AssertionError(('Review non-YAML resource object type', local, reference))
        dependencies[local] = dict(path=local, sha256=sha(raw), meta_sha256=sha(meta),
            proof=dict(path=selected['receipt'], sha256=inputs[selected['receipt']], pointer=selected['pointer'], output_sha256=selected['sha256']))
        return dependencies[local]
    catalogs, outputs = [], []
    assert targets and len(targets) == len(set(targets))
    assert re.fullmatch(r'assets/reference/current-[a-z0-9-]+-source-manifest\.json', receipt)
    for target in targets:
        raw, meta = read(target), read(target + '.meta')
        assert any(row['manifest'] == '884_156692' and row['sha256'] == sha(raw) for row in remaining[target]['historical'])
        data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
        assert data['m_Script']['guid'] == 'c1172483f11716659f12071f49ee69f8'
        entries = data['Entries']
        assert len(entries) == len({row['Path'] for row in entries}) == len({row['AssetGuid'] for row in entries})
        bindings = []
        for entry in entries:
            local, = lookup[entry['Asset']['guid']]
            assert (ROOT / local).resolve().is_relative_to(ROOT / 'unity/Assets')
            current = by_guid.get(entry['AssetGuid'])
            kind = 'official_asset_guid'
            if current is None:
                assert entry['AssetGuid'] == entry['Asset']['guid'], ('Unknown official asset GUID', target, entry)
                candidates = {row['guid']: row for row in by_key.get(entry['Path'], [])}
                assert len(candidates) == 1, ('Local alias has no unique current path/address', target, entry['Path'])
                current, = candidates.values()
                kind = 'preserved_local_guid_alias'
            path_kind = 'current_asset_path_or_address'
            if entry['Path'] not in keys(current):
                assert '/' not in entry['Path'] and entry['Path'] == Path(current['path']).stem, ('Path/address changed', target, entry['Path'], current)
                payload = (ROOT / local).read_bytes()
                match = re.search(rb'(?ms)^--- !u!\d+ &' + str(entry['Asset']['fileID']).encode() + rb'\r?\n(.*?)(?=^--- !u!|\Z)', payload)
                assert match
                body = next(iter(yaml.load(match[1], Loader=yaml.CSafeLoader).values()))
                assert body['m_Name'] == entry['Path'], ('Object name alias changed', target, entry['Path'])
                path_kind = 'preserved_native_object_name'
            dep = dependency(local, entry['Asset'])
            bindings.append(dict(path=entry['Path'], asset_guid=entry['AssetGuid'], key_kind=kind, path_kind=path_kind,
                current_asset=current, reference=entry['Asset'], resource=dep))
        catalogs.append(dict(path=target, bindings=bindings))
        outputs.append(dict(path=target, sha256=sha(raw), meta_sha256=sha(meta)))
        print('Current existing resource catalog:', Path(target).name, 'entries:', len(bindings), flush=True)
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(), 'scripts/official_manifest.py',
                 'scripts/inventory_resource_source_versions.py',
                 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs',
                 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageResourceLoader.cs'):
        read(name)
    for name, expected in inputs.items():
        assert sha((ROOT / name).read_bytes()) == expected
    folder = work / 'image-resource-catalogs-current'
    folder.mkdir(exist_ok=True)
    (folder / 'plan.json').write_bytes(json_bytes(dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
        inputs=inputs, receipt=receipt, current_asset_manifest_sha256=sha(manifest_raw), catalogs=catalogs, outputs=outputs,
        operation='Bind only existing image/prefab catalog entries to current asset paths/addresses and current resource payload proofs. Preserve catalog bytes, local aliases, ordered references and GUIDs; local GUID aliases remain local keys and are not reported as original official asset GUIDs.')))


def install(work):
    assert work.parent == ROOT / 'output/validation'
    assert Path(json.loads((work / '.zjcs-validation.json').read_text(encoding='utf-8-sig'))['repository']).resolve() == ROOT
    plan = json.loads((work / 'image-resource-catalogs-current/plan.json').read_bytes())
    source = OfficialSource()
    assert plan['manifest'] == source.version and plan['apk_sha256'] == source.apk_sha256
    receipt = plan.get('receipt', RECEIPT)
    assert re.fullmatch(r'assets/reference/current-[a-z0-9-]+-source-manifest\.json', receipt)
    assert not plan['format_changed'] and not (ROOT / receipt).exists()
    for name, expected in plan['inputs'].items():
        assert sha((ROOT / name).read_bytes()) == expected, name
    for row in plan['outputs']:
        path = ROOT / row['path']
        raw = path.read_bytes()
        assert sha(raw) == row['sha256'] and sha(Path(str(path) + '.meta').read_bytes()) == row['meta_sha256']
        path.write_bytes(raw)
    (ROOT / receipt).write_bytes(json_bytes(dict(plan, installed=True)))
    print('Bound current existing resource catalogs:', len(plan['outputs']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path)
    parser.add_argument('--target', action='append')
    parser.add_argument('--receipt', default=RECEIPT)
    parser.add_argument('--current-proof', action='append', default=[], help='Committed current receipt added since the inventory snapshot')
    args = parser.parse_args()
    if args.mode == 'stage':
        assert args.selection
        stage(args.work.resolve(), args.selection.resolve(), args.target or TARGETS, args.receipt, args.current_proof)
    else:
        install(args.work.resolve())
