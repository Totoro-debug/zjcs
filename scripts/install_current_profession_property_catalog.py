"""Rebuild the existing forty property-image bindings from current identities."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from bind_current_existing_font_copies import native_match, pointer as json_pointer
from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from inventory_resource_source_versions import records
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents
from refresh_current_battle_bgm_assets import Dumper


TARGET = 'unity/Assets/Game/Resources/ProfessionUI/property-images.asset'
RECEIPT = 'assets/reference/profession-ui/current-property-image-catalog-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs'


def stage(work, removal_path, selection_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / TARGET).exists() and not (ROOT / (TARGET + '.meta')).exists()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal, selection = json.loads(removal_path.read_bytes()), json.loads(selection_path.read_bytes())
    assert removal['manifest'] == selection['manifest'] == source.version
    row, = [r for r in removal['removal'] if r['path'] == TARGET and r['kind'] == 'obsolete_payload']
    old = historical(removal['head'], TARGET)
    if sha(old) != row['sha256']:
        old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
    assert sha(old) == row['sha256']
    doc = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
    local_id, = doc
    value = deepcopy(doc[local_id]['MonoBehaviour'])
    assert len(value['Entries']) == 40 and {k for k in value if not k.startswith('m_')} == {'Entries'}
    inputs, dependencies, receipts = {}, [], {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    script_raw, script_meta = read(SCRIPT), read(SCRIPT + '.meta')
    assert b'class OfflineProfessionImageCatalog : ScriptableObject' in script_raw
    assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode() == value['m_Script']['guid']
    covered = {}
    for item in selection['covered']:
        path = item['path']
        if not (ROOT / path).is_file() or not (ROOT / (path + '.meta')).is_file():
            continue
        token = re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (path + '.meta')).read_bytes())[1].decode()
        covered.setdefault(token, []).append(item)
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        table_raw = source.manifest_bytes('DefaultPackage', apk.archive)
        assets = read_asset_manifest(table_raw)
        for entry in value['Entries']:
            record, = [r for r in assets if r['address'] == entry['Path']]
            original = apk.asset(record['bundle'], record['path'])
            assert original.type.name == 'Sprite'
            local, = covered[entry['Asset']['guid']]
            path = local['path']
            raw, meta = read(path), read(path + '.meta')
            candidates = [p for p in local['proofs'] if p['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))]
            matches = []
            for proof in candidates:
                name = proof['receipt']
                if name not in receipts:
                    receipt_raw = historical(selection['head'], name)
                    receipt = json.loads(receipt_raw)
                    assert receipt['manifest'] == source.version
                    receipts[name] = receipt, sha(receipt_raw)
                receipt, receipt_sha = receipts[name]
                assert (path, proof['sha256'], source.version) in {(p, h, v) for p, h, v, _, _ in records(receipt)}
                views = [json_pointer(receipt, proof['pointer'])]
                views.extend(r for r in receipt.get('sources', []) if isinstance(r, dict) and r.get('path') == path)
                if any(native_match(view, original, apk) for view in views):
                    matches.append(dict(receipt=name, revision=selection['head'], receipt_sha256=receipt_sha,
                        pointer=proof['pointer']))
            assert matches, ('Current local sprite is not the actual native address target', entry['Path'], path)
            assert entry['Asset']['fileID'] in documents(raw.decode('utf-8-sig').replace('\r\n', '\n'))
            entry['AssetGuid'] = record['guid']
            dependencies.append(dict(address=record['address'], original_guid=record['guid'], path=path,
                sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(original),
                object_sha256=sha(original.get_raw_data()), proof=matches[0]))
    payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
        yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
    assert schemas(old) == schemas(payload)
    meta = clean_yaml(historical(removal['head'], TARGET + '.meta'))
    staged = {TARGET: payload, TARGET + '.meta': meta}
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        asset_table_sha256=sha(table_raw), inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())],
        dependencies=dependencies, outputs=[dict(path=TARGET, sha256=sha(payload), meta_sha256=sha(meta),
            entries=len(value['Entries']), format='Same property-image directory layout; direct replacement')],
        operation='Rebuild only the existing forty property-image entries from current official addresses and exact authenticated local sprite objects; retain entry order, local GUIDs, object IDs and runtime loader'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged current property-image directory:', len(dependencies))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--selection', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve(), args.selection.resolve())
    else:
        install(args.work.resolve())
