"""Stage the installed shared map data and its current formatter/assembly inputs.

This preparation never installs a partly migrated shared parser. Format changes
and the selected reader adapter are recorded before any runtime resource write.
"""
from official_source import current_version
import argparse
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_ec_codec import Formats, Reader
from official_source import OfficialSource
from official_map_codec import unpack
from official_tables import Constructors
from prepare_mainline_shared_map_configuration import TABLES as MAP_TABLES
from prepare_mainline_shared_client_configuration import TABLES as CLIENT_TABLES
from refresh_current_battle_bgm_assets import sha, encode
from refresh_current_dungeon_source_assemblies import managed_format


RECEIPTS = tuple('assets/reference/official-map/' + name + '-source-manifest.json' for name in (
    'mainline-shared-world-data', 'map14-shared-serialization', 'mainline-shared-map-configuration',
    'mainline-shared-client-configuration', 'map14-shared-config', 'map14-shared-root', 'map14-shared-ec-runtime',
    'mainline-shared-client-dependencies', 'mainline-shared-world-configuration'))
WORLD = 'unity/Assets/Official/World/Shared/SharedWorldDataCurrent/Resources/'
SERIALIZATION = 'unity/Assets/Official/World/Map/14/SharedSerialization/Resources/'
MAP_CONFIG = 'unity/Assets/Official/World/Shared/SharedMapConfiguration/Resources/'
CLIENT_CONFIG = 'unity/Assets/Official/World/Shared/SharedClientConfiguration/Resources/'
WORLD_CONFIG = 'unity/Assets/Official/World/Shared/SharedWorldConfiguration/Resources/'
LOOKUP = SERIALIZATION + 'Map14/SharedSerialization/formatter-map.json'
ASSEMBLIES = 'unity/Assets/Official/World/Map/14/SharedRuntime/'


class UsedFormats(Formats):
    def __init__(self, code_root):
        super().__init__(code_root)
        self.used_unions = set()

    def read(self, reader, typ):
        value = super().read(reader, typ)
        if isinstance(value, dict) and isinstance(value.get('_type'), str):
            self.used_unions.add(value['_type'])
        return value


def prepare(work):
    assert work.is_dir() and work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))
    inputs, known, outputs, pending, files, catalogs = {}, {}, [], [], {}, {}

    def read(path):
        assert path not in dirty, ('Concurrent shared resource edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    def existing(path):
        raw = read(path)
        assert known[path] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), ('Historical preimage changed', path)
        return raw

    def output(path, payload, **details):
        assert path not in files, ('Duplicate output', path)
        raw, meta = existing(path), read(path + '.meta')
        files[path] = payload
        inputs.pop(path)
        row = dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta), **details)
        outputs.append(row)
        return row

    assert json.loads(read('official-source.json'))['active'] == source.version == current_version()
    for path in RECEIPTS:
        record = json.loads(read(path))
        known.update({r['path']: r['sha256'] for r in record['outputs']})
    code_path = (source.prepared_path / 'code-manifest.json').relative_to(ROOT).as_posix()
    code = json.loads(read(code_path))
    assert code['manifest'] == source.version and code['apk_sha256'] == source.apk_sha256
    for label in ('previous', 'current'):
        target = work / (label + '-console.json')
        assembly = ROOT / (ASSEMBLIES + 'Console.bytes') if label == 'previous' else source.prepared_path / 'native-conversion/inputs/Managed/Console.dll'
        subprocess.run(['pwsh', '-NoProfile', '-NonInteractive', '-File', str(ROOT / 'scripts/inspect_shared_resource_assembly.ps1'),
            '-AssemblyPath', str(assembly), '-OutputPath', str(target)], check=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    old_console = json.loads((work / 'previous-console.json').read_bytes())
    new_console = json.loads((work / 'current-console.json').read_bytes())
    assert old_console['Lookup'] == json.loads(existing(LOOKUP))
    for name in ('Console', 'Luban', 'Framework.FirstPass.Runtime', 'GFrameCore.Extensions.Cloneable'):
        native_path = (source.prepared_path / 'native-conversion/inputs/Managed' / (name + '.dll')).relative_to(ROOT).as_posix()
        payload = read(native_path)
        assert sha(payload) == code['assemblies'][name + '.dll']['decoded_sha256']
        path = ASSEMBLIES + name + '.bytes'
        assert managed_format(existing(path)) == managed_format(payload)
        output(path, payload, native=dict(path=native_path, sha256=sha(payload)), format='Existing managed PE/CLI envelope')
    lookup_payload = (json.dumps(new_console['Lookup'], ensure_ascii=False, separators=(',', ':')) + '\n').encode()
    if b'\r\n' in (ROOT / LOOKUP).read_bytes():
        lookup_payload = lookup_payload.replace(b'\n', b'\r\n')
    output(LOOKUP, lookup_payload, format='Existing Closed/Open formatter dictionary and TypeRecord fields',
        derivation='Current Console generated resolver token and branch order, read through Mono.Cecil without execution')
    for path, prefix in [(WORLD + 'MainlineSharedWorld/' + str(mid) + '/catalog.json', WORLD) for mid in range(10, 17)] + [
        (SERIALIZATION + 'Map14/SharedSerialization/catalog.json', SERIALIZATION),
        (MAP_CONFIG + 'MainlineSharedWorld/MapConfiguration/catalog.json', MAP_CONFIG),
        (MAP_CONFIG + 'MainlineSharedWorld/MapConfiguration/entities.json', MAP_CONFIG),
        (CLIENT_CONFIG + 'MainlineSharedWorld/ClientConfiguration/catalog.json', CLIENT_CONFIG),
        (WORLD_CONFIG + 'MainlineSharedWorld/Configuration/catalog.json', WORLD_CONFIG)]:
        catalogs[path] = dict(prefix=prefix, raw=existing(path), data=json.loads((ROOT / path).read_bytes()))
    formats = UsedFormats(source.prepared_path / 'official-code')
    decoded, selected_objects = {}, {}
    table_bundles = {'Config/Luban/' + table + '.g.bytes': 'defaultpackage_assets_' + bundle + '.bundle'
        for bundle, table, _ in (*MAP_TABLES, *CLIENT_TABLES) if bundle != 'config_ec'}
    table_bundles.update({
        'Config/Luban/EC/entity_grid_mover.g.bytes': 'defaultpackage_assets_config_luban_ec.bundle',
        'Config/Luban/Map/map_logic_entity_tag.g.bytes': 'defaultpackage_assets_config_luban_map.bundle',
        'Config/Luban/map_entity_condition_show.g.bytes': 'defaultpackage_assets_config_luban.bundle',
    })
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        def current_payload(original):
            if original in selected_objects:
                return selected_objects[original]
            if original.startswith('Config/EC/MapRootEntityLite/'):
                bundle = 'defaultpackage_assets_config_ec_maprootentitylite.bundle'
            elif original.startswith('Config/EC/'):
                bundle = 'defaultpackage_assets_config_ec.bundle'
            elif original.startswith('Config/MapInfoWrap/'):
                bundle = 'defaultpackage_assets_config_mapinfowrap.bundle'
            else:
                bundle = table_bundles[original]
            obj = apk.asset(bundle, 'Assets/' + original)
            assert obj.type.name == 'TextAsset'
            raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
            result = dict(payload=raw, source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()))
            selected_objects[original] = result
            return result

        def decode(original, raw):
            if not original.startswith(('Config/EC/', 'Config/MapInfoWrap/')):
                return
            if original in decoded:
                return
            typ = ('MapRootEntityLiteSingleInfo' if '/MapRootEntityLite/' in original else
                'MapInfoWrap' if '/MapInfoWrap/' in original else
                'FightStageEntityLiteInfoPack' if original.endswith('/FightStageEntityLiteInfoPack.g.bytes') else 'EcPersistentConfig')
            reader = Reader(raw)
            value = formats.read(reader, typ)
            assert reader.pos == len(raw), ('Unconsumed current shared data', original, reader.pos, len(raw))
            if typ == 'EcPersistentConfig':
                for entity in value['EcRawEntities']:
                    for component in entity['EcRawComponents']:
                        info = component['ComponentInfoBytes']
                        formats.component(component['ComponentType'], bytes(info) if info is not None else None)
            decoded[original] = dict(type=typ, sha256=sha(raw), consumed=reader.pos)

        for path, catalog in catalogs.items():
            data = catalog['data']
            for entry in data['Entries']:
                original = entry['OriginalPath']
                local = entry.get('path') or catalog['prefix'] + entry['Resource'] + '.bytes'
                try:
                    current = current_payload(original)
                    if local not in files:
                        decode(original, current['payload'])
                        output(local, current['payload'], original_path=original, source=current['source'],
                            object_sha256=current['object_sha256'], format='Existing official EC/MessagePack or Luban payload; schema comparison recorded separately')
                    entry['Sha256'] = sha(current['payload'])
                    if 'source' in entry:
                        entry['source'] = current['source']
                except (AssertionError, ValueError, KeyError, StopIteration) as error:
                    pending.append(dict(path=local, original_path=original, reason=str(error)))
            if 'LookupSha256' in data:
                data['LookupSha256'] = sha(lookup_payload)
            if 'Manifest' in data:
                data['Manifest'] = source.version
        constructors = Constructors(source.prepared_path / 'official-code')
        rows = constructors.table(current_payload('Config/Luban/Map/entity_extend_parameter.g.bytes')['payload'], 'TbEntityExtendParameterInfo')
        required = {row['EntityClassId'] for row in rows} | {row['InteractionActionId'] for row in rows if row['InteractionActionId'] > 0}
        installed = set()
        for original, selected in selected_objects.items():
            if not original.startswith('Config/EC/') or '/MapRootEntityLite/' in original or original.endswith('/FightStageEntityLiteInfoPack.g.bytes'):
                continue
            installed.update(row[1] for row in unpack(selected['payload'])[0] if not row[0])
        missing = required - installed
        additions = []
        if missing:
            for address, pointer in apk.container('config_ec'):
                if not address.endswith('.g.bytes'):
                    continue
                obj = pointer.deref()
                raw = obj.read().m_Script.encode('utf8', 'surrogateescape')
                try:
                    records = unpack(raw)[0]
                except (ValueError, TypeError, IndexError):
                    continue
                if not isinstance(records, list):
                    continue
                matched = {row[1] for row in records if isinstance(row, list) and len(row) == 3 and not row[0] and row[1] in missing}
                if not matched:
                    continue
                original = address.removeprefix('Assets/')
                local = MAP_CONFIG + 'MainlineSharedWorld/MapConfiguration/EC/' + Path(original).name
                assert not (ROOT / local).exists() and not (ROOT / (local + '.meta')).exists(), local
                decode(original, raw)
                files[local] = raw
                outputs.append(dict(path=local, previous_sha256=None, sha256=sha(raw), original_path=original,
                    source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                    required_template_ids=sorted(matched), format='Current EC dependency required by the already installed table PostParse'))
                meta_path = local + '.meta'
                guid = sha(('current-shared-map-dependency:' + current_version() + ':' + local).encode())[:32]
                meta = ('fileFormatVersion: 2\nguid: ' + guid + '\nTextScriptImporter:\n  externalObjects: {}\n  userData:\n  assetBundleName:\n  assetBundleVariant:\n').encode()
                files[meta_path] = meta
                outputs.append(dict(path=meta_path, previous_sha256=None, sha256=sha(meta), format='New required dependency TextScriptImporter metadata'))
                additions.append(dict(OriginalPath=original, Resource='MainlineSharedWorld/MapConfiguration/EC/' + Path(original).name.removesuffix('.bytes'), Sha256=sha(raw)))
                missing -= matched
                if not missing:
                    break
        assert not missing, ('Missing current required EC dependencies', sorted(missing))
        catalogs[MAP_CONFIG + 'MainlineSharedWorld/MapConfiguration/entities.json']['data']['Entries'].extend(additions)
        # Current templates can move between the original EC part files. Bind
        # only the part files required by each existing map's default spawns,
        # reusing installed resources instead of broadening its entity set.
        template_parts = {}
        for original, selected in selected_objects.items():
            if not original.startswith('Config/EC/') or '/MapRootEntityLite/' in original or original.endswith('/FightStageEntityLiteInfoPack.g.bytes'):
                continue
            for parent, identity, components in unpack(selected['payload'])[0]:
                if not parent:
                    template_parts.setdefault(identity, set()).add(original)
        for entry in additions:
            raw = files[MAP_CONFIG + entry['Resource'] + '.bytes']
            for parent, identity, components in unpack(raw)[0]:
                if not parent:
                    template_parts.setdefault(identity, set()).add(entry['OriginalPath'])
        available_entries = {}
        for catalog in catalogs.values():
            for entry in catalog['data']['Entries']:
                if entry['OriginalPath'].startswith('Config/EC/'):
                    available_entries.setdefault(entry['OriginalPath'], entry)
        for mid in range(10, 17):
            data = catalogs[WORLD + f'MainlineSharedWorld/{mid}/catalog.json']['data']
            bound = {row['OriginalPath'] for row in data['Entries']}
            current_map = current_payload(f'Config/EC/map_{mid}.g.bytes')['payload']
            entities = formats.read(Reader(current_map), 'EcPersistentConfig')['EcRawEntities']
            for entity in entities:
                for component in entity['EcRawComponents']:
                    if component['ComponentType'] != 'Common.LoEntityComponent':
                        continue
                    info = formats.component(component['ComponentType'], bytes(component['ComponentInfoBytes']))
                    identity = info['SpanwInfo']['ClassId']
                    if identity <= 0:
                        continue
                    candidates = template_parts.get(identity, set())
                    assert candidates, ('Missing current default-spawn template', mid, identity)
                    if not candidates & bound:
                        chosen = sorted(candidates)[0]
                        data['Entries'].append(dict(available_entries[chosen]))
                        bound.add(chosen)
        code_files = []
        for name, text in constructors.sources.items():
            if not text:
                continue
            path = constructors.source_root / (name + '.cs')
            if not path.exists() or name in ('Pos2d', 'Vector2', 'Vector3'):
                path = constructors.source_root.parent / 'Common.LubanGen' / (name + '.cs')
            code_files.append(path)
        inputs.update(source.verify_code_files(code_files))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    comparisons = []
    for typ, schema in formats.cache.items():
        if not isinstance(schema, list):
            continue
        suffix = ',System.Int32,Common.' + typ.replace('.', '/') + ',MessagePack.IFormatterResolver)'
        keys = [k for k in new_console['Formatters'] if k.endswith(suffix)]
        if len(keys) != 1:
            pending.append(dict(type=typ, reason='Recover exact native formatter identity for format classification'))
            continue
        key, = keys
        before, after = old_console['Formatters'].get(key), new_console['Formatters'][key]
        comparisons.append(dict(type=typ, previous_serialize_sha256=before, current_serialize_sha256=after, unchanged=before == after))
    for typ in sorted(formats.used_unions):
        key = typ if typ.startswith('Common.') else 'Common.' + typ
        before, after = old_console['Opcodes'].get(key), new_console['Opcodes'].get(key)
        assert after is not None, ('Recover the actual native union opcode identity', typ)
        comparisons.append(dict(type=typ, kind='Raw UInt16 polymorphic discriminator',
            previous_opcode_sha256=before, current_opcode_sha256=after, unchanged=before == after))
    for original, catalog in catalogs.items():
        payload = (json.dumps(catalog['data'], ensure_ascii=False, indent=2) + '\n').encode()
        if b'\r\n' in catalog['raw']:
            payload = payload.replace(b'\n', b'\r\n')
        output(original, payload, format='Existing catalog JSON fields; hash/source bindings updated')
    pending.append(dict(reason='Complete selected-reader adaptation, runtime assembly identity catalog, raw container/config/binary bindings and dependent catalog hashes before installation'))
    inputs.update(source.verify_code_files(sorted(set(formats.sources.values()))))
    inputs['scripts/prepare_current_shared_map_resources.py'] = sha(Path(__file__).read_bytes())
    inputs['scripts/inspect_shared_resource_assembly.ps1'] = sha((ROOT / 'scripts/inspect_shared_resource_assembly.ps1').read_bytes())
    for path, payload in files.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    plan = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        decoded=decoded, used_schema_comparisons=comparisons, schemas={k: v for k, v in formats.cache.items() if isinstance(v, list)},
        source_files={k: str(v.relative_to(ROOT)).replace('\\', '/') for k, v in formats.sources.items()},
        pending=pending, requires_validation=[r for r in comparisons if not r['unchanged']],
        operation='Preparation only. Stage existing shared maps/configuration and the actual current Console/Luban/Framework inputs. Preserve paths and GUIDs, retain original resource selection, and classify only used serialized schemas. No installation until companion adapters, identity/hash catalogs and required changed-format runtime validation are complete.')
    (work / 'shared-resource-plan.json').write_bytes(encode(plan))
    print('Staged shared resources:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs),
        'decoded:', len(decoded), 'pending:', len(pending), 'changed schemas:', len(plan['requires_validation']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    prepare(parser.parse_args().work)
