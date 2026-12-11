"""Rebuild existing local maps' address catalogs from current-covered assets."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from inventory_resource_source_versions import records
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper


RECEIPT = 'assets/reference/official-map/current-local-map-catalogs-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/World/NativeMap13/NativeMap13AssetCatalog.cs'
SUPPLEMENTS = (
    'assets/reference/official-map/current-map-bare-prefabs-source-manifest.json',
    'assets/reference/official-map/current-map13-flag-prefabs-source-manifest.json',
    'assets/reference/official-map/current-map14-npc-playable-prefabs-source-manifest.json',
)


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def stage(work, removal_path, selection_path, receipt=RECEIPT, supplements=()):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / receipt).exists()
    source = OfficialSource()
    removal, selection = json.loads(removal_path.read_bytes()), json.loads(selection_path.read_bytes())
    assert removal['manifest'] == selection['manifest'] == source.version
    targets = [r for r in removal['removal'] if r['kind'] == 'obsolete_payload'
        and re.fullmatch(r'unity/Assets/Game/Resources/Map(?:12|13|14)/Native/[^/]*catalog\.asset', r['path'])
        and not (ROOT / r['path']).exists()]
    inputs, staged, outputs, pending, dependencies, proofs = {}, {}, [], [], {}, {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    script_raw = read(SCRIPT)
    assert 'public Binding[] Bindings' in script_raw.decode('utf-8-sig')
    script_guid = guid(read(SCRIPT + '.meta'))
    candidates = {}
    for row in selection['covered']:
        path = row['path']
        if not (ROOT / path).is_file() or not (ROOT / (path + '.meta')).is_file():
            continue
        candidates.setdefault(guid((ROOT / (path + '.meta')).read_bytes()), []).append(row)
    for receipt_path in dict.fromkeys((*SUPPLEMENTS, *supplements)):
        doc = json.loads(read(receipt_path))
        assert doc['manifest'] == source.version and doc['apk_sha256'] == source.apk_sha256
        for index, row in enumerate(doc['outputs']):
            path = row['path']
            asset_guid = guid(read(path + '.meta'))
            proof = dict(receipt=receipt_path, pointer='/outputs/' + str(index), sha256=row['sha256'],
                meta_sha256=row['meta_sha256'], current=True)
            existing = [r for r in candidates.get(asset_guid, []) if r['path'] == path]
            if existing:
                existing[0]['proofs'].append(proof)
            else:
                candidates.setdefault(asset_guid, []).append(dict(path=path, proofs=[proof]))
    print('Indexed current-covered existing assets:', len(candidates), flush=True)

    def dependency(pointer):
        asset_guid = pointer['guid']
        if asset_guid in dependencies:
            result = dependencies[asset_guid]
            assert pointer['fileID'] in result['file_ids'], result['path']
            return
        options = candidates.get(asset_guid, [])
        assert len(options) == 1, ('Missing or ambiguous current dependency', asset_guid)
        row, = options
        path = row['path']
        raw, meta = read(path), read(path + '.meta')
        matching = [p for p in row['proofs'] if p['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))]
        assert matching, ('Current dependency changed', path)
        chosen = matching[0]
        name = chosen['receipt']
        if name not in proofs:
            receipt_raw = read(name) if chosen.get('current') else historical(selection['head'], name)
            doc = json.loads(receipt_raw)
            assert doc['manifest'] == source.version
            proofs[name] = sha(receipt_raw), {(p, h, v) for p, h, v, _, _ in records(doc)}
        digest, entries = proofs[name]
        assert (path, chosen['sha256'], source.version) in entries
        if chosen.get('meta_sha256'):
            assert chosen['meta_sha256'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), path
        file_ids = [int(v) for v in re.findall(rb'(?m)^--- !u!\d+ &(-?\d+)', raw)]
        assert pointer['fileID'] in file_ids, ('Current local object missing', path, pointer['fileID'])
        source_proof = dict(receipt=name, receipt_sha256=digest, pointer=chosen['pointer'])
        if not chosen.get('current'):
            source_proof['revision'] = selection['head']
        dependencies[asset_guid] = dict(path=path, sha256=sha(raw), meta_sha256=sha(meta), file_ids=file_ids, proof=source_proof)

    for row in targets:
        path = row['path']
        try:
            assert not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != row['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == row['sha256']
            docs = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
            local_id, = docs
            value = docs[local_id]['MonoBehaviour']
            assert value['m_Script'] == dict(fileID=11500000, guid=script_guid, type=3), 'Different local catalog class'
            assert {k for k in value if not k.startswith('m_')} == {'Bindings'}, 'Different catalog fields'
            seen, bindings = set(), []
            for binding in value['Bindings']:
                assert set(binding) == {'OfficialPath', 'Asset'}
                key = binding['OfficialPath']
                assert isinstance(key, str) and key and key not in seen
                seen.add(key)
                ref = binding['Asset']
                assert set(ref) == {'fileID', 'guid', 'type'}
                dependency(ref)
                bindings.append(dict(OfficialPath=key, Asset=deepcopy(ref)))
            value['Bindings'] = bindings
            payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
                yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
            assert schemas(old) == schemas(payload), 'Catalog format changed'
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                bindings=[dict(address=b['OfficialPath'], guid=b['Asset']['guid'], file_id=b['Asset']['fileID']) for b in bindings],
                format='Same local address-to-asset catalog layout; complete referenced assets have authenticated current coverage'))
            print('Staged current local catalog:', path, len(bindings), flush=True)
        except (AssertionError, KeyError, ValueError) as error:
            pending.append(dict(path=path, reason=str(error)))
            print('Pending local catalog:', path, str(error)[:180], flush=True)
    assert outputs, 'No complete current catalog selected'
    used = {b['guid'] for row in outputs for b in row['bindings']}
    dependencies = {g: row for g, row in dependencies.items() if g in used}
    staged[receipt] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], dependencies=dependencies, outputs=outputs,
        operation='Rebuild only existing local identity maps whose complete referenced assets have authenticated current source coverage; preserve all original local address aliases, asset GUIDs, object IDs and catalog fields. These local loading aliases do not select a resource version. No content asset or unused catalog entry is added'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'pending.json').write_bytes(encode(pending))
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(catalogs=len(outputs), dependencies=len(dependencies), pending=len(pending), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--selection', type=Path)
    parser.add_argument('--receipt', default=RECEIPT)
    parser.add_argument('--supplement', action='append', default=[])
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), args.selection.resolve(), args.receipt, args.supplement)
    else:
        install(args.work.resolve())
