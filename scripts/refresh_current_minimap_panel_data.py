"""Refresh the current fields of existing minimap panel rows without adding unused entries or images."""
import argparse
import copy
import json
from pathlib import Path
import re
import subprocess
import zipfile

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from inventory_resource_source_versions import records, sha
from official_apk import ROOT
from official_source import OfficialSource
from official_tables import Constructors
from prepare_current_partner_native import documents
from refresh_current_weapon_meshes import same_format, same_native_fields
from stage_current_partner_detail_window_prefab import PrefabDumper

TARGET = 'unity/Assets/Official/World/Shared/NativeMiniMapPanelCurrent/Resources/World/Native/mini-map-panel-data.asset'
HISTORY = 'assets/reference/official-map/mainline-current-minimap-panel-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-minimap-panel-data-source-manifest.json'


def refresh(work, selection_work):
    assert work.parent == selection_work.parent == ROOT / 'output/validation' and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(name):
        assert name not in dirty, ('Concurrent edit', name)
        raw = (ROOT / name).read_bytes()
        inputs[name] = sha(raw)
        return raw

    raw, meta = read(TARGET), read(TARGET + '.meta')
    history = json.loads(read(HISTORY))
    assert history['outputs'][TARGET] in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}
    body = documents(raw.decode('utf-8-sig'))[11400000]['MonoBehaviour']
    updated = copy.deepcopy(body)
    selection = json.loads((selection_work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    lookup = json.loads((selection_work / 'guid-paths.json').read_bytes())
    cache, dependencies = {}, []
    for icon in body['Icons']['mSerializeBuffer']:
        ref = icon['Value']
        name, = lookup[ref['guid']]
        payload, metadata = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', metadata)[1].decode() == ref['guid']
        assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', payload)
        proof = None
        for row in covered[name]:
            if row['manifest'] != source.version or row['sha256'] not in {sha(payload), sha(payload.replace(b'\r\n', b'\n'))}:
                continue
            owner = row['receipt']
            if owner not in cache:
                encoded = read(owner)
                assert sha(encoded) == selection['receipts'][owner]
                cache[owner] = set(records(json.loads(encoded)))
            assert (name, row['sha256'], source.version, row['pointer'], row.get('meta_sha256')) in cache[owner]
            if row.get('meta_sha256'):
                assert sha(metadata) == row['meta_sha256']
            proof = row
            break
        assert proof, ('No complete current icon output', icon['Key'], name)
        dependencies.append(dict(key=icon['Key'], path=name, sha256=sha(payload), meta_sha256=sha(metadata), proof=proof))
    constructors = Constructors(source.prepared_path / 'official-code')
    schemas = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    native_tables, changes = {}, []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert sha(read(apk.native_union_identity['path'])) == apk.native_union_identity['sha256']
        for name, bundle, suffix, kind, keys, identity in (
            ('Maps', 'config_luban_map', '/map.g.bytes', 'TbMapInfo',
             ('ClassId', 'MapGroupId', 'MiniMapSwitchTabGroup', 'MiniMapIcon'), 'ClassId'),
            ('Marks', 'config_luban', '/minimap_marks.g.bytes', 'TbMiniMapMarkInfo',
             ('Name', 'Image', 'Description', 'ShowOnFilterEntry', 'ShowOnMapGroupId', 'ShowOnMapClassId'), 'Name')):
            obj = apk.asset(bundle, suffix)
            data = obj.read().m_Script.encode('utf8', 'surrogateescape')
            rows = constructors.table(data, kind)
            current = {row[identity]: {key: row[key] for key in keys} for row in rows}
            assert len(current) == len(rows)
            selected = []
            for old in body[name]:
                assert set(old) == set(keys) and old[identity] in current
                new = current[old[identity]]
                if new != old:
                    changes.append(dict(table=name, identity=old[identity], fields={key: dict(before=old[key], after=new[key]) for key in keys if old[key] != new[key]}))
                if name == 'Marks':
                    assert new['Image'] == old['Image'], 'A changed existing icon needs its own source binding'
                selected.append(new)
            updated[name] = selected
            native_tables[name] = dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                payload_sha256=sha(data), fields=list(keys), selected_identities=[row[identity] for row in body[name]],
                excluded_unused_identities=[row[identity] for row in rows if row[identity] not in {old[identity] for old in body[name]}])
        scaler_record = history['configuration']['tables']['CanvasScaler']
        scaler, = [obj for obj in apk.objects(scaler_record['source']['bundle']) if str(obj.path_id) == scaler_record['source']['path_id']]
        scaler_fields = schemas.read(scaler)
        scaling = {name: scaler_fields[key] for name, key in (
            ('ReferenceResolution', 'm_ReferenceResolution'), ('ScaleMode', 'm_UiScaleMode'),
            ('ScreenMatchMode', 'm_ScreenMatchMode'), ('ReferencePixelsPerUnit', 'm_ReferencePixelsPerUnit'),
            ('ScaleFactor', 'm_ScaleFactor'), ('MatchWidthOrHeight', 'm_MatchWidthOrHeight'))}
        same_native_fields(scaling, {key: body[key] for key in scaling})
        scaler_proof = dict(source=apk.provenance(scaler), object_sha256=sha(scaler.get_raw_data()), fields=scaling)
    code_paths = [next(path for path in (source.prepared_path / 'official-code/common-source' / folder / (name + '.cs')
                  for folder in ('Common', 'Common.LubanGen')) if path.is_file()) for name in constructors.sources]
    for name, digest in source.verify_code_files(code_paths).items():
        assert sha(read(name)) == digest
    for name in ('official-source.json', Path(__file__).relative_to(ROOT).as_posix(),
                 'scripts/official_tables.py', 'scripts/official_metadata.py', 'scripts/official_apk.py',
                 'scripts/current_component_schemas.py', 'scripts/current_native_apk.py',
                 'scripts/prepare_current_partner_native.py', 'scripts/refresh_current_weapon_meshes.py',
                 'scripts/stage_current_partner_detail_window_prefab.py'):
        read(name)
    assert body['Maps'] == updated['Maps'] and body['Icons'] == updated['Icons']
    same_format(body, updated)
    marks = yaml.dump(dict(Marks=updated['Marks']), Dumper=PrefabDumper, allow_unicode=True, sort_keys=False, width=1000000)
    block = ''.join('  ' + line if line.strip() else line for line in marks.splitlines(True)).encode()
    if b'\r\n' in raw:
        block = block.replace(b'\n', b'\r\n')
    candidate, count = re.subn(rb'(?ms)^  Marks:\r?\n.*?(?=^  [A-Za-z_]\w*:|\Z)', lambda _: block, raw)
    assert count == 1 and documents(candidate.decode('utf-8-sig'))[11400000]['MonoBehaviour'] == updated
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    backup = work / 'minimap-panel-data-installed-preimage.zip'
    with zipfile.ZipFile(backup, 'x', zipfile.ZIP_DEFLATED) as archive:
        archive.write(ROOT / TARGET, TARGET)
        archive.write(ROOT / (TARGET + '.meta'), TARGET + '.meta')
    with zipfile.ZipFile(backup) as archive:
        assert archive.testzip() is None and sha(archive.read(TARGET)) == sha(raw)
    (ROOT / TARGET).write_bytes(candidate)
    result = dict(manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        outputs=[dict(path=TARGET, previous_sha256=sha(raw), sha256=sha(candidate), meta_sha256=sha(meta))],
        format_changed=False, native_tables=native_tables, canvas_scaler=scaler_proof, changes=changes,
        dependencies=dependencies,
        operation='Refresh every current consumed field of the existing map and mark rows only. Preserve selected row identities/order, scalar/list schema, all existing icon pointers, CanvasScaler settings, GUID and editor envelope. Update current visibility lists and description keys; do not add unused new map/mark entries or convert their images. Current tables are completely decoded with authenticated official constructors. Same resource schema: direct replacement without runtime validation; chapter/window hosts and localization providers retain their own ownership.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Updated existing minimap panel rows:', len(changes), 'changed mark records; no new images.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--selection-work', required=True, type=Path)
    args = parser.parse_args()
    refresh(args.work.resolve(), args.selection_work.resolve())
