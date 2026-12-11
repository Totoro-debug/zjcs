"""Rebuild existing skeleton metadata, split lookup SOs and character directory."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path
import re

import yaml

from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from home_native_cache_verification import code_receipt_matches
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_weapon_prefabs import schemas
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_current_partner_native import documents
from prepare_unity_profession_reward_sprites import fields
from refresh_current_battle_bgm_assets import Dumper
from refresh_current_minimap_resource_configuration import layout


RECEIPT = 'assets/reference/profession-ui/current-character-resources-source-manifest.json'
PACKETS = 'assets/reference/profession-ui/current-player-skeleton-packets-source-manifest.json'
PREFIX = 'unity/Assets/Official/ProfessionUI/CharacterResources/'
CATALOG = 'unity/Assets/Game/Resources/ProfessionUI/character-resources.asset'
SCRIPTS = (
    'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSkeletonAsset.cs',
    'unity/Assets/Game/Runtime/Official/ProfessionUI/SpineAnimationSplitBinarySO.cs',
    'unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeCharacterCatalog.cs',
)


def guid(raw):
    return re.search(rb'(?m)^guid: ([a-f0-9]{32})', raw)[1].decode()


def json_booleans(previous, current):
    if type(previous) is bool:
        assert current in (0, 1, False, True)
        return bool(current)
    if isinstance(previous, dict) and isinstance(current, dict):
        assert previous.keys() == current.keys()
        return {key: json_booleans(previous[key], value) for key, value in current.items()}
    if isinstance(previous, list) and isinstance(current, list):
        return [json_booleans(previous[min(index, len(previous) - 1)], value)
                if previous else value for index, value in enumerate(current)]
    return current


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve() and not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    scope = {r['path']: r for r in removal['removal'] if r['kind'] == 'obsolete_payload'}
    inputs, staged, outputs, origins, metadata = {}, {}, [], [], {}

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    def previous(path):
        assert path in scope and not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
        raw = historical(removal['head'], path)
        if sha(raw) != scope[path]['sha256']:
            raw = raw.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        assert sha(raw) == scope[path]['sha256']
        return raw

    def save(path, payload, old):
        meta = clean_yaml(historical(removal['head'], path + '.meta'))
        if path.endswith('.asset'):
            assert schemas(old) == schemas(payload), ('Resource serialized layout changed', path)
        else:
            a, b = defaultdict(set), defaultdict(set)
            layout(json.loads(old), a)
            layout(json.loads(payload), b)
            assert a == b, ('Metadata JSON layout changed', path)
        staged[path], staged[path + '.meta'] = payload, meta
        metadata[path] = meta
        outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
            format='Same existing carrier, metadata or split lookup field layout; direct replacement'))

    def asset(path, value, old):
        local_id, = documents(old.decode('utf-8-sig').replace('\r\n', '\n'))
        payload = (f'%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!114 &{local_id}\n' +
            yaml.dump(dict(MonoBehaviour=value), Dumper=Dumper, sort_keys=False, allow_unicode=True, width=1000000)).encode()
        save(path, clean_yaml(payload), old)

    packet_receipt = json.loads(read(PACKETS))
    assert packet_receipt['manifest'] == source.version and packet_receipt['apk_sha256'] == source.apk_sha256
    checkpoint = source.prepared_path / 'native-conversion/native-export-source-manifest.json'
    checkpoint_data = json.loads(read(checkpoint.relative_to(ROOT).as_posix()))
    assert checkpoint_data['manifest'] == source.version
    code = source.prepared_path / 'code-manifest.json'
    assert code_receipt_matches(code, checkpoint_data['code_manifest_sha256'], source.version)
    read(code.relative_to(ROOT).as_posix())
    script_guids = []
    for script in SCRIPTS:
        read(script)
        script_guids.append(guid(read(script + '.meta')))
    schema = CurrentSchemas(source.prepared_path / 'native-conversion/inputs/Managed')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert apk.native_union_identity['sha256'] == checkpoint_data['input_manifest_sha256']
        table_raw = source.manifest_bytes('DefaultPackage', apk.archive)
        table = {row['path']: row for row in read_asset_manifest(table_raw)}
        bindings = {}
        for sex in ('male', 'female'):
            root_path = f'Assets/AppearanceAssets/Character/Model/{sex.title()}_1/character_{sex.title()}_1_SkeletonData.asset'
            root_row = table[root_path]
            root = apk.asset(root_row['bundle'], root_path)
            native = schema.read(root)
            packet, = [r for r in packet_receipt['outputs'] if r['sex'] == sex]
            assert packet['skeleton_data']['fields'] == native
            payload_raw, payload_meta = read(packet['path']), read(packet['path'] + '.meta')
            assert sha(payload_raw) == packet['sha256'] and sha(payload_meta) == packet['meta_sha256']
            path = PREFIX + sex + '-original-metadata.json'
            old_metadata = previous(path)
            save(path, encode(json_booleans(json.loads(old_metadata), native)), old_metadata)
            carrier_path = PREFIX + sex + '-skeleton.asset'
            old = previous(carrier_path)
            carrier = deepcopy(next(iter(documents(old.decode('utf-8-sig').replace('\r\n', '\n')).values()))['MonoBehaviour'])
            assert carrier['m_Script']['guid'] == script_guids[0]
            carrier.update(sourcePath=root_path, sourceGuid=root_row['guid'], sex=sex,
                payload=dict(fileID=4900000, guid=guid(payload_meta), type=3),
                originalMetadata=dict(fileID=4900000, guid=guid(metadata[path]), type=3))
            asset(carrier_path, carrier, old)
            bindings[root_path] = dict(Guid=root_row['guid'], Asset=dict(fileID=11400000, guid=guid(metadata[carrier_path]), type=2))
            split_path = root_path.removesuffix('.asset') + '_SplitBinarySO.asset'
            split_row = table[split_path]
            split_obj = apk.asset(split_row['bundle'], split_path)
            split = schema.read(split_obj)
            path = PREFIX + sex + '-split-animations.asset'
            old = previous(path)
            value = deepcopy(next(iter(documents(old.decode('utf-8-sig').replace('\r\n', '\n')).values()))['MonoBehaviour'])
            assert value['m_Script']['guid'] == script_guids[1]
            assert {k for k in value if not k.startswith('m_')} == {k for k in split if not k.startswith('m_')}
            for key, content in fields({k: v for k, v in split.items() if k != 'm_Script'}).items():
                value[key] = content
            asset(path, value, old)
            bindings[split_path] = dict(Guid=split_row['guid'], Asset=dict(fileID=11400000, guid=guid(metadata[path]), type=2))
            origins.append(dict(sex=sex, skeleton=dict(source=apk.provenance(root), object_sha256=sha(root.get_raw_data()), fields=native),
                split=dict(source=apk.provenance(split_obj), object_sha256=sha(split_obj.get_raw_data()), fields=split),
                packet=dict(path=packet['path'], sha256=packet['sha256'])))
        old = previous(CATALOG)
        value = deepcopy(next(iter(documents(old.decode('utf-8-sig').replace('\r\n', '\n')).values()))['MonoBehaviour'])
        assert value['m_Script']['guid'] == script_guids[2] and len(value['entries']) == 4
        assert {r['Path'] for r in value['entries']} == set(bindings)
        for entry in value['entries']:
            entry.update(bindings[entry['Path']])
        asset(CATALOG, value, old)
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        asset_table_sha256=sha(table_raw), inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())],
        originals=origins, outputs=outputs,
        operation='Rebuild only the existing male/female metadata, native skeleton carriers, complete original split-animation lookup SOs and four-entry directory. Bind the already-installed current packets; preserve original resource paths, local GUIDs, field layout and declaration order. No additional animation binary is converted'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs,
        outputs={p: sha(raw) for p, raw in staged.items()})))
    print('Staged current character resource configuration:', len(outputs))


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
