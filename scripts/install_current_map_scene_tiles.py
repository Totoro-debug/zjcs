"""Install previously used map tiles from verified current native objects."""
from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import documents, pointer
from refresh_current_battle_bgm_assets import Dumper
from refresh_current_weapon_meshes import same_native_fields
from replace_current_native_images import serialization_format


RECEIPT = 'assets/reference/official-map/current-map-scene-tiles-source-manifest.json'
SPRITES = 'assets/reference/current-existing-sprites-source-manifest.json'
SCRIPT = 'unity/Assets/Game/Runtime/Official/World/NativeTerrain/MapGroundTile.cs'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()


def historical(revision, path):
    raw = subprocess.check_output(['git', 'show', revision + ':' + path], cwd=ROOT)
    if raw.startswith(b'version https://git-lfs.github.com/spec/v1'):
        oid = re.search(rb'(?m)^oid sha256:([a-f0-9]{64})', raw)[1].decode()
        raw = (ROOT / '.git/lfs/objects' / oid[:2] / oid[2:4] / oid).read_bytes()
        assert sha(raw) == oid
    return raw


def stage(work, removal_path):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    targets = [r for r in removal['removal'] if r['kind'] == 'obsolete_payload'
               and '/NativeScene/' in r['path'] and r['path'].endswith('.asset')]
    assert targets
    inputs, outputs, staged = {}, [], {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    sprite_receipt = json.loads(read(SPRITES))
    assert sprite_receipt['manifest'] == source.version
    sprite_index = {}
    for index, row in enumerate(sprite_receipt['sprites']):
        key = row['source']['bundle'], str(row['source']['path_id'])
        sprite_index.setdefault(key, []).append((index, row))
    native = source.prepared_path / 'native-conversion'
    export_receipt_path = (native / 'native-export-source-manifest.json').relative_to(ROOT).as_posix()
    export_receipt = json.loads(read(export_receipt_path))
    assert export_receipt['manifest'] == source.version
    exported_files = {r['path']: r['sha256'] for r in export_receipt['outputs']}
    export_root = native / export_receipt['export_directory']
    schemas = CurrentSchemas(native / 'inputs/Managed')
    script_meta = read(SCRIPT + '.meta')
    read(SCRIPT)
    script_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', script_meta)[1].decode()
    objects = {}

    with CurrentNativeApk(native, source.version) as apk:
        union = apk.native_union_identity
        assert export_receipt['input_manifest_sha256'] == union['sha256']
        for row in targets:
            path = row['path']
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists(), path
            old = historical(removal['head'], path)
            if sha(old) != row['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == row['sha256'], path
            meta = historical(removal['head'], path + '.meta')
            guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode()
            relative = 'ExportedProject/Assets/' + path.split('/NativeScene/', 1)[1]

            def exported(name):
                raw = read((export_root / name).relative_to(ROOT).as_posix())
                assert sha(raw) == exported_files[name], name
                return raw

            current = exported(relative)
            export_meta = exported(relative + '.meta')
            bundle = re.search(rb'(?m)^  assetBundleName: (\S+)', export_meta)[1].decode() + '.bundle'
            document, = documents(current.decode('utf-8-sig').replace('\r\n', '\n')).values()
            value = document['MonoBehaviour']
            if bundle not in objects:
                objects[bundle] = {}
                for obj in apk.objects(bundle):
                    if obj.type.name != 'MonoBehaviour':
                        continue
                    header = obj.read(check_read=False)
                    if header.m_Script.deref().read().m_ClassName in ('MapGroundTile', 'Tile'):
                        objects[bundle].setdefault(header.m_Name, []).append(obj)
            obj, = objects[bundle][value['m_Name']]
            fields = schemas.read(obj)
            native_script = pointer(fields['m_Script'], obj).read()
            assert native_script.m_ClassName in ('MapGroundTile', 'Tile')
            # Exported matrices use Unity YAML eXY names, native readers use mXY.
            comparable = deepcopy(fields)
            comparable['m_Transform'] = {'e' + key[1:]: val for key, val in fields['m_Transform'].items()}
            for key in ('m_Script', 'm_Sprite'):
                del comparable[key]
            for key in ('m_GameObject', 'm_InstancedGameObject'):
                assert comparable[key] == dict(m_FileID=0, m_PathID=0)
                comparable[key] = dict(fileID=0)
            # The exporter omits built-in Tile fields. Recover those from the
            # original current engine descriptors, not from an old tile copy.
            if native_script.m_ClassName == 'MapGroundTile':
                same_native_fields(comparable, value)
                value['m_Script'] = dict(fileID=11500000, guid=script_guid, type=3)
            else:
                assert native_script.m_Namespace == 'UnityEngine.Tilemaps'
                assert value['m_Script'] == dict(fileID=13312, guid='0000000000000000e000000000000000', type=0)
                value.update(comparable)
            sprite_reference = None
            if fields['m_Sprite']['m_PathID']:
                sprite = pointer(fields['m_Sprite'], obj)
                provenance = apk.provenance(sprite)
                choices = sprite_index[(provenance['bundle'], str(sprite.path_id))]
                prefix = path.split('/NativeScene/', 1)[0] + '/NativeScene/'
                index, sprite_row = next((i, r) for i, r in choices if r['path'].startswith(prefix))
                assert sprite_row['source'] == provenance
                assert sha(sprite.get_raw_data()) == sprite_row['object_sha256']
                assert sha(read(sprite_row['path'])) == sprite_row['sha256']
                assert sha(read(sprite_row['path'] + '.meta')) == sprite_row['meta_sha256']
                assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', (ROOT / (sprite_row['path'] + '.meta')).read_bytes())[1].decode() == sprite_row['guid']
                value['m_Sprite'] = dict(fileID=sprite_row['local_file_id'], guid=sprite_row['guid'], type=2)
                sprite_reference = dict(path=sprite_row['path'], receipt=SPRITES, record_pointer='/sprites/' + str(index),
                                        sha256=sprite_row['sha256'], guid=sprite_row['guid'])
            else:
                assert fields['m_Sprite']['m_FileID'] == 0
                value['m_Sprite'] = dict(fileID=0)
            local_id, = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
            payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
                       yaml.dump(document, Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)).encode()
            if b'\r\n' in old:
                payload = payload.replace(b'\n', b'\r\n')
            assert serialization_format(old) == serialization_format(payload), path
            assert documents(old.decode('utf-8-sig').replace('\r\n', '\n'))[local_id]['MonoBehaviour']['m_Script'] == value['m_Script']
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), guid=guid,
                source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                exported=dict(path=(export_root / relative).relative_to(ROOT).as_posix(), sha256=sha(current)),
                sprite=sprite_reference, script_class=native_script.m_ClassName,
                format='Identical native Tile serialized field layout; direct replacement'))

    receipt = dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
                   inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
                   operation='Install only previously used native map tiles; retain local GUIDs and current sprite references')
    staged[RECEIPT] = encode(receipt)
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    plan = dict(head=subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT).decode().strip(),
                inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})
    (work / 'install-plan.json').write_bytes(encode(plan))
    print(json.dumps(dict(tiles=len(outputs), files=len(staged), work=str(work))))


def install(work):
    plan = json.loads((work / 'install-plan.json').read_bytes())
    for path, digest in plan['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for path, digest in plan['outputs'].items():
        assert not (ROOT / path).exists(), path
        assert sha((work / 'staged' / path).read_bytes()) == digest, path
    for path in plan['outputs']:
        target = ROOT / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((work / 'staged' / path).read_bytes())
    (work / 'owned-paths.nul').write_bytes(b''.join(p.encode() + b'\0' for p in sorted(plan['outputs'])))
    print(json.dumps(dict(installed=len(plan['outputs']))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--removal-plan', type=Path)
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
