"""Stage companion bindings for the current shared map resource migration."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_bundle_reader import OfficialBundleReader
from official_source import OfficialSource
from official_map_codec import unpack
from official_tables import Constructors
from official_apk import ROOT
from refresh_current_battle_bgm_assets import sha, encode


BASE = 'unity/Assets/Game/Runtime/Offline/World/NativeMap14SharedEntities/'
MAP_CONFIG = 'unity/Assets/Official/World/Shared/SharedMapConfiguration/Resources/MainlineSharedWorld/MapConfiguration/'
WORLD = 'unity/Assets/Official/World/Shared/SharedWorldDataCurrent/Resources/MainlineSharedWorld/'
RUNTIME_CATALOG = 'unity/Assets/Game/Resources/Map14/Native/shared-assembly-catalog.asset'


def complete(work):
    assert work.is_dir() and work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    source = OfficialSource()
    plan = json.loads((work / 'shared-resource-plan.json').read_bytes())
    readers = json.loads((work / 'shared-readers-plan.json').read_bytes())
    for document in (plan, readers):
        assert document['manifest'] == source.version and document['apk_sha256'] == source.apk_sha256
    assert len(plan['pending']) == 1 and plan['pending'][0]['reason'].startswith('Complete selected-reader adaptation'), plan['pending']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs = plan['inputs']
    inputs.update(readers['inputs'])
    outputs = {r['path']: r for r in plan['outputs']}
    outputs.update({r['path']: r for r in readers['outputs']})

    def read(path):
        assert path not in dirty, ('Concurrent shared binding edit', path)
        return (ROOT / path).read_bytes()

    def staged(path):
        return (work / 'staged' / path).read_bytes() if path in outputs else read(path)

    def write(path, payload, **details):
        previous = read(path)
        meta = read(path + '.meta')
        row = dict(path=path, previous_sha256=sha(previous), sha256=sha(payload), meta_sha256=sha(meta), **details)
        if path in outputs:
            assert outputs[path]['previous_sha256'] == sha(previous)
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
        outputs[path] = row
        inputs.pop(path, None)
        inputs[path + '.meta'] = sha(meta)

    def json_write(path, data):
        payload = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()
        if b'\r\n' in read(path):
            payload = payload.replace(b'\n', b'\r\n')
        write(path, payload, format='Existing JSON binding fields')

    catalog = staged(RUNTIME_CATALOG).decode()
    for name in ('Console', 'Luban', 'Framework.FirstPass.Runtime', 'GFrameCore.Extensions.Cloneable'):
        asset = 'unity/Assets/Official/World/Map/14/SharedRuntime/' + name + '.bytes'
        output = outputs[asset]
        native_path = output['native']['path']
        inspection_path = work / ('current-' + name + '-identity.json')
        subprocess.run(['pwsh', '-NoProfile', '-NonInteractive', '-File', str(ROOT / 'scripts/inspect_shared_resource_assembly.ps1'),
            '-AssemblyPath', str(ROOT / native_path), '-OutputPath', str(inspection_path)],
            check=True, capture_output=True, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        identity = json.loads(inspection_path.read_bytes())
        assert identity['Name'] == name
        pattern = r'(  - Name: ' + re.escape(name) + r'\r?\n    Data: [^\r\n]+\r?\n    Sha256: )[^\r\n]+(\r?\n    ModuleId: )[^\r\n]+'
        catalog, count = re.subn(pattern, lambda m: m[1] + output['sha256'] + m[2] + identity['ModuleId'], catalog)
        assert count == 1
    write(RUNTIME_CATALOG, catalog.encode(), scope='Only the four current original assembly SHA256/MVID fields; other runtime contracts and publisher modules retained')
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        settings_obj = apk.asset('config_luban', '/game_settings.g.bytes')
        settings_raw = settings_obj.read().m_Script.encode('utf8', 'surrogateescape')
        settings_path = 'unity/Assets/Official/World/Map/14/SharedConfig/Resources/Map14/SharedConfig/game_settings.g.bytes'
        write(settings_path, settings_raw, source=apk.provenance(settings_obj), original_path='Config/Luban/game_settings.g.bytes')
        container_obj = apk.asset('config_luban_ec', '/EC/container.g.bytes')
        container_raw = container_obj.read().m_Script.encode('utf8', 'surrogateescape')
        for path, binding in (
            (WORLD + 'Payload/Luban/EC/container.g.bytes', WORLD + 'container-binding.json'),
            ('unity/Assets/Official/World/Map/14/SharedRoot/Resources/Map14/SharedRoot/container.g.bytes',
             'unity/Assets/Official/World/Map/14/SharedRoot/Resources/Map14/SharedRoot/container-binding.json')):
            write(path, container_raw, source=apk.provenance(container_obj), original_path='Config/Luban/EC/container.g.bytes')
            data = json.loads(staged(binding))
            data['Sha256'] = sha(container_raw)
            json_write(binding, data)
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    with OfficialBundleReader(source) as reader:
        binary = reader.read('WwiseBnk', 'wwisebnk_assets_config_binary_level_prop_g_bytes.rawfile')
        binary_path = 'unity/Assets/StreamingAssets/PartnerNpcShared/Config/Binary/level_prop.g.bytes'
        assert read(binary_path)[:6] == binary.data[:6] == b'FBPL\x01\x00'
        write(binary_path, binary.data, source=dict(binary.provenance), format='Existing FBPL version 1 header')
    client_catalog = 'unity/Assets/Official/World/Shared/SharedClientConfiguration/Resources/MainlineSharedWorld/ClientConfiguration/catalog.json'
    client = json.loads(staged(client_catalog))
    client['BinarySha256'] = sha(binary.data)
    json_write(client_catalog, client)
    map_catalog = MAP_CONFIG + 'catalog.json'
    data = json.loads(staged(map_catalog))
    data['AssemblySha256'] = outputs[MAP_CONFIG + 'selected-readers.bytes']['sha256']
    for placement in data['PlacementMaps']:
        catalog_path = WORLD + str(placement['MapClassId']) + '/catalog.json'
        placement['CatalogSha256'] = outputs[catalog_path]['sha256']
    json_write(map_catalog, data)
    constructors = Constructors(source.prepared_path / 'official-code')
    entity_rows = constructors.table(staged(MAP_CONFIG + 'entity_extend_parameter.g.bytes'), 'TbEntityExtendParameterInfo')
    world_rows = constructors.table(staged(MAP_CONFIG + 'map_world.g.bytes'), 'TbMapWorldInfo')
    required = {row['EntityClassId'] for row in entity_rows} | {
        row['InteractionActionId'] for row in entity_rows if row['InteractionActionId'] > 0}
    installed = set()
    for output in outputs.values():
        original = output.get('original_path', '')
        if not original.startswith('Config/EC/') or '/MapRootEntityLite/' in original:
            continue
        if original.endswith('/FightStageEntityLiteInfoPack.g.bytes'):
            continue
        for parent, identity, components in unpack(staged(output['path']))[0]:
            if not parent:
                installed.add(identity)
    assert not required - installed, ('Current table needs additional original EC dependencies', sorted(required - installed))
    json_write(MAP_CONFIG + 'expected.json', dict(
        World=[dict(ClassId=row['ClassId'], SupportFastClear=row['SupportFastClear'],
            EnterNavigateKey=row['EnterNavigateKey'], EnterNavigateKeyIsNull=not row['EnterNavigateKey']) for row in world_rows],
        Entities=[{key: row[key] for key in ('EntityClassId', 'IgnoreFastClear')} for row in entity_rows]))
    stage_types = {row['EntityClassId']: row['WorldStageType'] for row in entity_rows}
    expected_maps = []
    for placement in data['PlacementMaps']:
        mid = placement['MapClassId']
        world_catalog = json.loads(staged(WORLD + str(mid) + '/catalog.json'))
        entry, = [row for row in world_catalog['Entries']
            if row['OriginalPath'] == f'Config/MapInfoWrap/mapinfowrap_{mid}.g.bytes']
        wrap = unpack(staged('unity/Assets/Official/World/Shared/SharedWorldDataCurrent/Resources/' + entry['Resource'] + '.bytes'))
        assert len(wrap) == 5 and wrap[0] == mid
        entities, goddesses = [], {region: 0 for region in wrap[4]}
        for region, placements in wrap[1].items():
            for placed in placements:
                position, spawn = placed[4], placed[5]
                assert position[4] == region
                entities.append(dict(Id=placed[0], Region=region, Area=position[3], X=position[0][0], Y=position[0][1],
                    EntityClassId=spawn[0] if spawn else 0, StageType=spawn[1] if spawn else 0))
                if spawn and stage_types[spawn[0]] == 202:
                    goddesses[region] = placed[0]
        entity_text = ''.join(','.join(str(entity[key]) for key in
            ('Id', 'Region', 'Area', 'X', 'Y', 'EntityClassId', 'StageType')) + '\n'
            for entity in sorted(entities, key=lambda entity: entity['Id']))
        expected_maps.append(dict(MapClassId=mid, EntityCount=len(entities), EntitySha256=sha(entity_text.encode()),
            Regions=[dict(Region=region, Maximum=maximum, GoddessId=goddesses[region])
                for region, maximum in sorted(wrap[4].items())]))
    json_write(MAP_CONFIG + 'placement-expected.json', dict(Maps=expected_maps))
    code_files = []
    for name, text in constructors.sources.items():
        if not text:
            continue
        candidate = constructors.source_root / (name + '.cs')
        if not candidate.exists() or name in ('Pos2d', 'Vector2', 'Vector3'):
            candidate = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
        code_files.append(candidate)
    inputs.update(source.verify_code_files(code_files))
    for filename in ('MainlineSharedMapConfiguration.cs', 'MainlineSharedClientConfiguration.cs', 'MainlineSharedWorldConfiguration.cs'):
        path = BASE + filename
        raw = read(path)
        assert raw.count(b'catalog.Manifest != "884_156692"') == 1
        write(path, raw.replace(b'catalog.Manifest != "884_156692"', b'catalog.Manifest != "911_156995"'),
            scope='Catalog source identity only; local loader behavior preserved')
    path = BASE + 'NativeMap14SharedConfiguration.cs'
    raw = read(path)
    payload, count = re.subn(rb'(public const string SettingsSha256 = ")[a-f0-9]{64}(";)',
        lambda m: m[1] + sha(settings_raw).encode() + m[2], raw)
    assert count == 1
    write(path, payload, scope='Current game-settings payload identity only')
    partner_catalog = 'unity/Assets/Game/Resources/Partners/OfficialPartnerNpcRuntimeCatalog.asset'
    payload, count = re.subn(rb'(  propertyBinarySha256: )[a-f0-9]{64}',
        lambda m: m[1] + sha(binary.data).encode(), read(partner_catalog))
    assert count == 1
    write(partner_catalog, payload, scope='Shared existing FBPL property binary hash only; retained NPC modules and tables remain separately versioned')
    inputs['scripts/complete_current_shared_map_bindings.py'] = sha(Path(__file__).read_bytes())
    previous_console = json.loads((work / 'previous-console.json').read_bytes())
    current_console = json.loads((work / 'current-console.json').read_bytes())
    config_types = {'GameSettings', 'ContainerInfo'}
    for output in outputs.values():
        if output['path'].endswith('catalog.json'):
            for entry in json.loads(staged(output['path'])).get('Entries', []):
                if entry.get('Config') and entry.get('OriginalPath', '').startswith('Config/Luban/'):
                    config_types.add(entry['Config'])
    constructor_comparisons = []
    for typ in sorted(config_types):
        keys = [key for key in current_console['Constructors'] if ' Common.' + typ + '::.ctor(' in key]
        assert keys, ('Recover the selected native table constructor', typ)
        for key in keys:
            before = previous_console['Constructors'].get(key)
            after = current_console['Constructors'][key]
            constructor_comparisons.append(dict(type=typ, constructor=key, previous_sha256=before,
                current_sha256=after, unchanged=before == after))
    for path, digest in inputs.items():
        candidate = Path(path) if Path(path).is_absolute() else ROOT / path
        assert sha(candidate.read_bytes()) == digest, path
    plan.update(inputs=inputs, outputs=list(outputs.values()), pending=[], luban_constructor_comparisons=constructor_comparisons,
        changed_luban_constructors=[row for row in constructor_comparisons if not row['unchanged']],
        validation=dict(required=bool(plan['requires_validation']), completed=False,
            scope='Changed used MessagePack schemas, selected native Luban constructor differences, the current shared reader bridge and the affected actual map loading/startup flows; runtime validation remains required before installation'))
    (work / 'complete-shared-resource-plan.json').write_bytes(encode(plan))
    print('Staged complete shared resource/binding set:', len(outputs), 'required changed-format validation:', len(plan['requires_validation']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    complete(parser.parse_args().work)
