"""Bind retained map materials to current complete fields and original reference identities."""
import argparse
from collections import defaultdict
import gc
import json
from pathlib import Path
import subprocess

from bind_current_materials import sha
from official_apk import Apk, ROOT, canonical_bundle_name
from official_source import OfficialSource
from prepare_unity_bundle_inputs import serialized_files


def field_values(value):
    if isinstance(value, dict):
        if set(value) == {'m_FileID', 'm_PathID'}:
            return dict(PPtr='nonnull' if value['m_PathID'] else 'null')
        return {key:field_values(child) for key, child in value.items()}
    if isinstance(value, (list, tuple)):
        return [field_values(child) for child in value]
    return value


def references(value, owner, types, field=''):
    if isinstance(value, dict):
        if set(value) == {'m_FileID', 'm_PathID'}:
            if not value['m_PathID']:
                return []
            index, pid = value['m_FileID'], str(value['m_PathID'])
            cab = owner.assets_file.name if index == 0 else owner.assets_file.externals[index - 1].path.rsplit('/', 1)[-1]
            kind = types.get((cab.lower(), pid))
            if index == 0 and int(pid) in owner.assets_file.objects:
                kind = owner.assets_file.objects[int(pid)].type.name
            if kind is None:
                raise ValueError('Current material dependency type requires recovery: ' + cab + ':' + pid)
            return [dict(field=field, cab=cab.lower(), path_id=pid, type=kind)]
        return [row for key, child in value.items() for row in references(child, owner, types, field + '.' + key)]
    if isinstance(value, (list, tuple)):
        return [row for index, child in enumerate(value) for row in references(child, owner, types, field + '[' + str(index) + ']')]
    return []


def original_references(rows):
    return [dict(field=r['field'], cab=r['cab'].lower(), path_id=str(r['path_id']), type=r['type']) for r in rows]


def fingerprint(value):
    return sha(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode('utf8'))


def matching_hash(raw, expected):
    lf = raw.replace(b'\r\n', b'\n')
    return expected in {sha(raw), sha(lf), sha(lf.replace(b'\n', b'\r\n'))}


def bind(work):
    if not work.resolve().is_relative_to((ROOT / 'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    inventory_path = cache / 'all-assets/inventory.json'
    inventory_raw = inventory_path.read_bytes()
    inventory = json.loads(inventory_raw)
    input_path = cache / 'source-manifest.json'
    input_raw = input_path.read_bytes()
    prepared = json.loads(input_raw)
    if (inventory['manifest'] != source.version or not inventory['completed']
            or inventory['input_manifest_sha256'] != sha(input_raw)
            or prepared['manifest'] != source.version or prepared['apk_sha256'] != source.apk_sha256):
        raise ValueError('Current object inventory differs from the selected official source')
    types = {(r['cab'].lower(), str(r['path_id'])):r['type'] for r in inventory['textures'] + inventory['shaders']}
    common_inputs = {inventory_path.relative_to(ROOT).as_posix():sha(inventory_raw),
                     input_path.relative_to(ROOT).as_posix():sha(input_raw)}
    tasks, modules = defaultdict(list), {}
    dirty = set(subprocess.check_output(['git', 'diff', '--name-only', '-z', 'HEAD'], cwd=ROOT).decode('utf8').split('\0'))
    for number in (13, 14):
        destination = ROOT / f'assets/reference/official-map/current-map{number}-entity-materials-source-manifest.json'
        if destination.exists():
            raise FileExistsError(destination)
        table = ROOT / f'unity/Assets/Official/World/Map/{number}/Source/native-entity-materials.json'
        receipt = ROOT / f'assets/reference/official-map/map{number}-native-entity-materials-native-source-manifest.json'
        table_raw, receipt_raw = table.read_bytes(), receipt.read_bytes()
        original, native = json.loads(table_raw), json.loads(receipt_raw)
        rows = {(r['cab'].lower(), str(r['path_id'])):r for r in original['materials']}
        inputs = dict(common_inputs, **{table.relative_to(ROOT).as_posix():sha(table_raw), receipt.relative_to(ROOT).as_posix():sha(receipt_raw)})
        if number == 13:
            binding_path = ROOT / 'unity/Assets/Official/World/Map/13/Source/native-entity-material-bindings.json'
            binding_raw = binding_path.read_bytes()
            entries = json.loads(binding_raw)['entries']
            inputs[binding_path.relative_to(ROOT).as_posix()] = sha(binding_raw)
        else:
            entries = native['materials']
        modules[number] = dict(destination=destination, inputs=inputs, outputs=[], pending=[])
        for row in entries:
            output = row['output']
            if not output['path'].endswith('.mat') or not (ROOT / output['path']).is_file():
                continue
            key = row['cab'].lower(), str(row['path_id'])
            tasks[key[0]].append(dict(map=number, original=rows[key], output=output))
    cabinets = sorted(tasks)
    print('Retained map material scope:', sum(len(rows) for rows in tasks.values()), 'assets;', len(cabinets), 'CAB files', flush=True)
    for start in range(0, len(cabinets), 60):
        # Bound memory use: references are compared to the verified current
        # class inventory, without loading every referenced texture stream.
        with Apk.current() as apk:
            for cab in cabinets[start:start + 60]:
                rows = tasks[cab]
                try:
                    if cab in ('unity default resources', 'unity_builtin_extra', 'globalgamemanagers', 'globalgamemanagers.assets', 'resources.assets'):
                        loaded = apk.load_builtin('assets/bin/Data/unity default resources' if cab == 'unity default resources' else 'assets/bin/Data/data.unity3d')
                    else:
                        if cab not in apk.cabs:
                            raise ValueError('Recover relocated current Material CAB')
                        loaded = apk.load(canonical_bundle_name(apk.cabs[cab], apk.index))
                    file, = [file for file in serialized_files(loaded) if file.name.lower() == cab]
                except (ValueError, FileNotFoundError, KeyError) as error:
                    for row in rows:
                        modules[row['map']]['pending'].append(dict(path=row['output']['path'], reason=str(error), cab=cab, path_id=row['original']['path_id']))
                    continue
                for row in rows:
                    module, original, output = modules[row['map']], row['original'], row['output']
                    name = output['path']
                    try:
                        if name in dirty or name + '.meta' in dirty:
                            raise ValueError('Concurrent map material modifications')
                        payload, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
                        if not matching_hash(payload, output['sha256']) or not matching_hash(meta, output['meta_sha256']):
                            raise ValueError('Installed native material differs beyond newline convention')
                        obj = file.objects.get(int(original['path_id']))
                        if obj is None or obj.type.name != 'Material':
                            raise ValueError('Recover relocated current Material object')
                        current = obj.read_typetree()
                        previous_values, current_values = field_values(original['fields']), field_values(current)
                        if previous_values != current_values:
                            fields = [key for key in set(previous_values) | set(current_values) if previous_values.get(key) != current_values.get(key)]
                            raise ValueError('Replace changed current Material fields: ' + ','.join(sorted(fields)))
                        expected = sorted(original_references(original['pointers']), key=lambda r:r['field'])
                        actual = sorted(references(current, obj, types), key=lambda r:r['field'])
                        if expected != actual:
                            raise ValueError('Recover current Material dependency relocation')
                        module['outputs'].append(dict(path=name, sha256=sha(payload), meta_sha256=sha(meta),
                            source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data()),
                            historical_original_sha256=original['payload_sha256'],
                            runtime_fields_sha256=fingerprint(current_values), reference_identities_sha256=fingerprint(actual)))
                    except (ValueError, KeyError, FileNotFoundError) as error:
                        module['pending'].append(dict(path=name, cab=cab, path_id=original['path_id'], reason=str(error)))
        gc.collect()
        print('Compared CAB files:', min(start + 60, len(cabinets)), '/', len(cabinets),
              'bound:', sum(len(m['outputs']) for m in modules.values()),
              'pending:', sum(len(m['pending']) for m in modules.values()), flush=True)
    for number, module in modules.items():
        for name, expected in module['inputs'].items():
            if sha((ROOT / name).read_bytes()) != expected:
                raise ValueError('Map material source input changed: ' + name)
        for row in module['outputs']:
            if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
                raise ValueError('Map material output changed while binding: ' + row['path'])
        proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, mapClassId=number,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=module['inputs'],
                     outputs=module['outputs'], pending=module['pending'],
                     replacement_policy='Only existing native map Material outputs are bound. Compare all current official player fields, nonnull/null PPtr topology and exact field/CAB/object/class reference identities against the complete historical material projection. Retain verified Windows material bytes, GUIDs, platform bindings and loader keys; source PPtr file-index relocation does not change values. Dependency payloads and consumer prefabs remain separately sourced. Identical Material values need no conversion or runtime validation; changed fields/identities are pending replacement.')
        module['destination'].write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        print('Map', number, 'bound:', len(module['outputs']), 'pending:', len(module['pending']), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    args = parser.parse_args()
    bind(args.work)
