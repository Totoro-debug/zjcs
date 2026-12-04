"""Refresh only the two installed minimap world configuration resources."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import yaml

from current_native_apk import CurrentNativeApk
from finalize_current_grid_entity_assets import layout
from official_map_codec import unpack
from official_source import ROOT, OfficialSource
from official_tables import Constructors
from refresh_current_battle_bgm_assets import encode


BASE = 'unity/Assets/Game/Resources/MainlineMiniMap/'
RECEIPT = 'assets/reference/official-map/current-minimap-world-configuration-source-manifest.json'
RUNTIME = 'unity/Assets/Game/Runtime/Offline/World/MainlineMiniMap/MainlineMiniMapWorldData.cs'
ASSEMBLY = str(Path(RUNTIME).with_name('Zjcs.Offline.World.MainlineMiniMap.asmdef')).replace('\\', '/')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def refresh(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, native_inputs, outputs = {}, [], []

    def read(path):
        assert path not in dirty, ('Concurrent minimap configuration input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    source = OfficialSource()
    code = source.prepared_path / 'official-code'
    constructors = Constructors(code)
    display_path, entity_path = (BASE + name for name in ('current-region-displays.json', 'current-entity-data.json'))
    displays_before, entities_before = json.loads(read(display_path)), json.loads(read(entity_path))
    maps = {r['MapClassId'] for r in entities_before['Areas']}
    assert maps == {10, 11, 12, 13, 14, 16}
    assert {r['MapClassId'] for r in displays_before['Displays']} <= maps
    definitions = {mid: json.loads(read(f'unity/Assets/Official/World/Map/{mid}/map{mid}.json')) for mid in maps}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])

        def payload(bundle, suffix):
            obj = apk.asset(bundle, suffix)
            raw = obj.read().m_Script
            if isinstance(raw, str):
                raw = raw.encode('utf-8', 'surrogateescape')
            raw = bytes(raw)
            native_inputs.append(dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(raw)))
            return raw

        def table(name, kind):
            return constructors.table(payload('config_luban_map', '/' + name + '.g.bytes'), kind)

        addresses = [address for address, _ in apk.container('config_luban_map')
            if address.rsplit('/', 1)[-1].replace('_', '').lower() == 'minimapregiondisplay.g.bytes']
        assert len(addresses) == 1
        displays = [r for r in constructors.table(payload('config_luban_map', addresses[0]), 'TbMinimapRegionDisplayInfo') if r['MapClassId'] in maps]
        areas = [dict(MapClassId=r['ClassId'], Area=r['Area'], AreaTag=r['AreaTag'])
            for r in table('map_area', 'TbMapAreaInfo') if r['ClassId'] in maps]
        tags = [r for r in table('map_logic_entity_tag', 'TbMapLogicEntityTagInfo') if r['MapClass'] in maps]
        pack = unpack(payload('config_map', '/MapTransportEntityInfoPack.g.bytes'))
        assert isinstance(pack, list) and len(pack) == 1 and isinstance(pack[0], dict)
        transports = []
        for mid, entries in pack[0].items():
            if mid not in maps:
                continue
            placements = {r['Id']: r for r in definitions[mid]['Entities']}
            for pid, row in entries.items():
                assert len(row) == 6 and row[:2] == [pid, mid] and pid in placements
                target_path = f'unity/Assets/Official/World/Map/{row[4]}/map{row[4]}.json'
                target_definition = definitions[row[4]] if row[4] in definitions else json.loads(read(target_path))
                target, = [r for r in target_definition['Entities'] if r['Id'] == row[2]]
                assert row[3] == target['Grid'] and row[5] == target['Region'], ('Transport needs current destination migration', mid, pid)
                transports.append(dict(MapClassId=mid, LoEntityId=pid, TargetLoEntityId=row[2],
                    TargetPos=dict(X=row[3][0], Y=row[3][1]), TargetMapClassId=row[4], TargetRegion=row[5]))
        for mid, definition in definitions.items():
            regions = {r['Region']: r for c in definition['Configs'] if c['TableName'] == 'TbMapRegionInfo' for r in [json.loads(c['Json'])]}
            expected_areas = {area for region in regions.values() for area in region['Areas']}
            assert expected_areas == {r['Area'] for r in areas if r['MapClassId'] == mid}, ('Area coverage needs map migration', mid)
            assert all(r['Region'] in regions for r in displays if r['MapClassId'] == mid), mid
    payloads = {display_path: dict(Manifest=source.version, Displays=displays),
        entity_path: dict(Manifest=source.version, Transports=transports, Areas=areas, EntityTags=tags)}
    for path, body in payloads.items():
        before = json.loads(read(path))
        changed_format = layout(before) != layout(body)
        if changed_format:
            normalized = json.loads(json.dumps(body))
            for row in normalized['Areas']:
                if row['AreaTag'] is None:
                    row['AreaTag'] = ''
            assert layout(before) == layout(normalized), ('Additional changed format needs review', path)
        before_paths = {(r['LinePrefabPath'], r['HighlightPrefabPath']) for r in displays_before['Displays']}
        assert all((r['LinePrefabPath'], r['HighlightPrefabPath']) in before_paths for r in displays), 'Review newly required minimap prefab dependencies'
        raw = (json.dumps(body, ensure_ascii=False, indent=2) + '\n').encode()
        staged = work / 'staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(raw)
        outputs.append(dict(path=path, previous_sha256=inputs[path], sha256=sha(raw), meta_sha256=sha(read(path + '.meta')),
            format_changed=changed_format,
            format='Existing complete JSON fields, map selection and prefab dependency set; current native table values, nullable area tags and transport projection'))
    runtime_before = read(RUNTIME)
    assert runtime_before.count(b'"884_156692"') == 2
    runtime_after = runtime_before.replace(b'"884_156692"', ('"' + source.version + '"').encode())
    assert runtime_after.count(b' || row.AreaTag == null') == 1
    runtime_after = runtime_after.replace(b' || row.AreaTag == null', b'')
    old_parser = b'JsonUtility.FromJson<EntityData>(entityData.text)'
    assert runtime_after.count(old_parser) == 1
    runtime_after = runtime_after.replace(old_parser, b'Newtonsoft.Json.JsonConvert.DeserializeObject<EntityData>(entityData.text)')
    staged_runtime = work / 'staged' / RUNTIME
    staged_runtime.parent.mkdir(parents=True, exist_ok=True)
    staged_runtime.write_bytes(runtime_after)
    assembly = json.loads(read(ASSEMBLY))
    assert 'Unity.Newtonsoft.Json' not in assembly['references']
    assembly['references'].append('Unity.Newtonsoft.Json')
    assembly_after = (json.dumps(assembly, ensure_ascii=False, indent=2) + '\n').encode()
    (work / 'staged' / ASSEMBLY).write_bytes(assembly_after)
    read('unity/Packages/manifest.json')
    for name in ('code-manifest.json', 'official-code/global-metadata.dat'):
        read((source.prepared_path / name).relative_to(ROOT).as_posix())
    code_inputs = []
    for name in constructors.sources:
        code_inputs.extend(p for folder in ('Common', 'Common.LubanGen')
            if (p := code / 'common-source' / folder / (name + '.cs')).is_file())
    verified = source.verify_code_files(code_inputs)
    for name in ('refresh_current_minimap_world_configuration.py', 'current_native_apk.py', 'official_tables.py', 'official_map_codec.py', 'finalize_current_grid_entity_assets.py'):
        read('scripts/' + name)
    for path, expected in inputs.items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    receipt = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        native_inputs=native_inputs, constructors=verified, outputs=outputs,
        reader=dict(installed_path=RUNTIME, installed_sha256=sha(runtime_after),
            assembly=dict(installed_path=ASSEMBLY, installed_sha256=sha(assembly_after)),
            change='Synchronize the two configuration manifest guards, use the existing Newtonsoft JSON package to retain native null strings, and allow the native pooled-string null area tag; retain complete area coverage and existing lookup return semantics'),
        operation='Replace only the two existing minimap region-display/entity configuration resources for their installed map selection. Decode complete current official table rows and actual transport MessagePack fields; preserve resource GUIDs and prefab dependencies. Keep native pooled-string null area tags and require actual Unity loading/query checks for that changed data format before installation. Check area coverage and exact installed transport destination identities. Map definitions, runtime rules and referenced resources retain separate provenance; no unused asset conversion.')
    (work / 'minimap-world-configuration-plan.json').write_bytes(encode(receipt))
    print('Staged current minimap configuration:', len(outputs), 'resources,', len(displays), 'displays,', len(areas), 'areas,', len(tags), 'tags,', len(transports), 'transports', flush=True)


def install(work):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    proof = json.loads((work / 'minimap-world-configuration-plan.json').read_bytes())
    assert proof['manifest'] == OfficialSource().version
    for path, expected in proof['inputs'].items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    result = json.loads((work / 'current-minimap-configuration-result.json').read_bytes())
    assert result['passed'] is True and result['maps'] == 6 and result['nullTags'] > 0
    assert (work / 'unity-exit-code.txt').read_text().strip() == '0'
    validation = json.loads((work / 'validation-inputs.json').read_bytes())
    project = Path(validation['project'])
    targets = {r['path']: r['sha256'] for r in proof['outputs']}
    targets[RUNTIME] = proof['reader']['installed_sha256']
    targets[ASSEMBLY] = proof['reader']['assembly']['installed_sha256']
    for path, expected in targets.items():
        assert sha((work / 'staged' / path).read_bytes()) == expected
        assert sha((project / Path(path).relative_to('unity')).read_bytes()) == expected
    for path, expected in validation['files'].items():
        raw = (project / path).read_bytes()
        if sha(raw) == expected:
            continue
        assert path.endswith('.cs.meta'), ('Validated input changed', path)
        original = subprocess.check_output(['git', 'show', validation['head'] + ':unity/' + path], cwd=ROOT)
        assert sha(original) == expected
        before, after = yaml.safe_load(original), yaml.safe_load(raw)
        assert set(before) == {'fileFormatVersion', 'guid'} and after == dict(before, MonoImporter=dict(
            externalObjects={}, serializedVersion=2, defaultReferences=[], executionOrder=0,
            icon=dict(instanceID=0), userData=None, assetBundleName=None, assetBundleVariant=None)), ('Unexpected importer change', path)
    fixture = 'scripts/fixtures/current_minimap_configuration_validation.cs'
    assert sha((ROOT / fixture).read_bytes()) == validation['fixture_sha256']
    proof['format_validation'] = dict(fixture=dict(path=fixture, sha256=validation['fixture_sha256']),
        preparation=dict(path='scripts/prepare_current_minimap_configuration_validation.py',
            sha256=sha((ROOT / 'scripts/prepare_current_minimap_configuration_validation.py').read_bytes())), result=result)
    backup = work / 'preimages'
    for path in targets:
        preimage = backup / path
        preimage.parent.mkdir(parents=True, exist_ok=True)
        preimage.write_bytes((ROOT / path).read_bytes())
        assert sha(preimage.read_bytes()) == proof['inputs'][path]
    (backup / 'completed.json').write_bytes(encode(dict(paths=list(targets))))
    for path in targets:
        assert sha((ROOT / path).read_bytes()) == proof['inputs'].pop(path)
        (ROOT / path).write_bytes((work / 'staged' / path).read_bytes())
    (ROOT / RECEIPT).write_bytes(encode(proof))
    print('Installed current minimap world configuration with verified nullable area tags.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--install', action='store_true')
    args = parser.parse_args()
    (install if args.install else refresh)(args.work)
