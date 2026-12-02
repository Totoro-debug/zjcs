"""Refresh recorded existing Texture2D assets from the selected conversion cache."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess

import yaml

from official_apk import ROOT
from official_source import OfficialSource
from replace_current_texture_assets import sha, retain_editor_defaults, retain_version_layout
from replace_current_native_images import serialization_format


def installed(document):
    rows = document.get('installed_output_sha256', document.get('installed', document.get('outputs', {})))
    if isinstance(rows, list):
        return {row['path']: row['sha256'] for row in rows
                if isinstance(row, dict) and 'path' in row and 'sha256' in row}
    return rows if isinstance(rows, dict) else {}


def refresh(selection, work, destination):
    work = work.resolve()
    if not work.is_relative_to(ROOT / 'output/validation') or work == ROOT / 'output/validation':
        raise ValueError('Use an isolated validation directory')
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    converted = cache / 'all-assets/windows-textures'
    inputs, documents = {}, {}

    def read(path):
        key = path.relative_to(ROOT).as_posix()
        if key not in documents:
            raw = path.read_bytes()
            inputs[key] = sha(raw)
            documents[key] = json.loads(raw)
        return documents[key]

    native = read(cache / 'source-manifest.json')
    inventory = read(cache / 'all-assets/inventory.json')
    textures = read(converted / 'source-manifest.json')
    if (any(row['manifest'] != source.version for row in (native, inventory, textures))
            or native['apk_sha256'] != source.apk_sha256 or not textures['completed']
            or inventory['input_manifest_sha256'] != inputs[(cache / 'source-manifest.json').relative_to(ROOT).as_posix()]
            or textures['inventory_sha256'] != inputs[(cache / 'all-assets/inventory.json').relative_to(ROOT).as_posix()]):
        raise ValueError('Selected native texture cache identity differs')
    native_inputs = {row['name']: row for row in native['inputs'] if row.get('package') == 'DefaultPackage'}
    online = {name for name, row in native_inputs.items() if row.get('source_manifest') == source.version}
    by_id = defaultdict(list)
    for row in textures['textures']:
        if row['source']['input'].startswith('inputs/DefaultPackage/'):
            by_id[str(row['source']['path_id'])].append(row)
    dirty = set(subprocess.check_output(['git', 'diff', '--name-only', '-z', 'HEAD'], cwd=ROOT).decode('utf-8').split('\0'))
    candidates = json.loads(selection.read_bytes())['plans']
    plans, pending, verified_bundles = [], [], set()
    for candidate in candidates:
        name = candidate['path']
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT / 'unity/Assets') or not path.is_file():
            raise ValueError('Select existing Unity assets only')
        if name in dirty or name + '.meta' in dirty:
            pending.append(dict(path=name, reason='Concurrent asset changes'))
            continue
        historical = candidate['historical']
        if any(row['receipt'] in dirty for row in historical):
            pending.append(dict(path=name, reason='Concurrent source receipt changes'))
            continue
        identities = set()
        expected_hashes = set()
        for old in historical:
            document = read(ROOT / old['receipt'])
            if old.get('record_pointer'):
                record = document
                assert old['record_pointer'].startswith('/')
                for token in old['record_pointer'].split('/')[1:]:
                    token = token.replace('~1', '/').replace('~0', '~')
                    record = record[int(token)] if isinstance(record, list) else record[token]
            else:
                rows = document[old['section']]
                record = rows[old['identity']] if isinstance(rows, dict) else rows[int(old['identity'])]
            if record['source'] != old['source'] or installed(document).get(name) != old['previous_sha256']:
                raise ValueError('Historical texture selection changed: ' + name)
            if old.get('installed_guid'):
                if record.get('guid') != old['original_guid']:
                    raise ValueError('Historical native texture GUID changed: ' + name)
                aliases = {}
                for field in ('guid_aliases', 'isolated_resource_guids', 'isolated_serialization_guids'):
                    aliases.update({key: value for key, value in document.get(field, {}).items()
                                    if isinstance(value, str)})
                mapped, seen = old['original_guid'], set()
                while mapped in aliases and aliases[mapped] != mapped:
                    if mapped in seen:
                        raise ValueError('Cyclic historical texture GUID aliases')
                    seen.add(mapped)
                    mapped = aliases[mapped]
                actual_guid, = re.findall(rb'^guid: ([0-9a-f]{32})\r?$', Path(str(path) + '.meta').read_bytes(), re.M)
                if mapped != old['installed_guid'] or actual_guid.decode() != mapped:
                    raise ValueError('Historical isolated texture GUID does not match installation: ' + name)
            elif old.get('binding'):
                converted_record = record.get('converted', record.get('output'))
                if (not isinstance(converted_record, dict)
                        or converted_record.get('path') != old['row_output']
                        or converted_record.get('sha256') != old['previous_sha256']):
                    raise ValueError('Historical converted payload does not bind the installed texture: ' + name)
            identities.add((old['source']['bundle'], str(old['source']['path_id'])))
            expected_hashes.add(old['previous_sha256'])
        if len(identities) != 1:
            pending.append(dict(path=name, reason='Historical source identities require consumer recovery'))
            continue
        old_raw = path.read_bytes()
        if sha(old_raw) not in expected_hashes and sha(old_raw.replace(b'\r\n', b'\n')) not in expected_hashes:
            pending.append(dict(path=name, reason='Installed bytes differ from historical conversion'))
            continue
        header = re.search(rb'^--- !u!28 &(-?\d+)\r?$', old_raw, re.M)
        old_name = re.search(rb'^  m_Name: (.*?)\r?$', old_raw, re.M)
        if header is None or old_name is None:
            raise ValueError('Select existing native Texture2D assets only')
        texture_name = str(yaml.safe_load(old_name[1].decode('utf-8')))
        if texture_name != candidate['name'] or re.search(r'SDF|FZY|MPLUS|GenJyuu|Font', texture_name, re.I):
            pending.append(dict(path=name, reason='Derived font atlas or changed native name'))
            continue
        old_bundle, number = next(iter(identities))
        choices = [row for row in by_id[number] if row['source']['name'] == texture_name]
        active = [row for row in choices if Path(row['source']['input']).name in online]
        choices = ([row for row in active if Path(row['source']['input']).name == old_bundle] or active
                   or [row for row in choices if Path(row['source']['input']).name == old_bundle] or choices)
        if not choices or len({row['source']['object_sha256'] for row in choices}) != 1:
            pending.append(dict(path=name, reason='Current texture identity requires consumer recovery'))
            continue
        current = choices[0]
        bundle = Path(current['source']['input']).name
        native_input = native_inputs[bundle]
        if bundle not in verified_bundles:
            if sha((cache / native_input['output']).read_bytes()) != native_input['decoded_sha256']:
                raise ValueError('Current native input changed: ' + bundle)
            verified_bundles.add(bundle)
        output = current['outputs'][0]
        payload = (converted / output['path']).read_bytes()
        if sha(payload) != output['sha256']:
            raise ValueError('Current converted texture changed: ' + name)
        payload, count = re.subn(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &' + header[1], payload)
        if count != 1:
            raise ValueError('Expected one current Texture2D')
        payload = retain_version_layout(old_raw, retain_editor_defaults(old_raw, payload))
        if serialization_format(old_raw) != serialization_format(payload):
            pending.append(dict(path=name, reason='Changed serialization format requires validation', source=current['source']))
            continue
        if b'\r\n' in old_raw:
            payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        meta = Path(str(path) + '.meta').read_bytes()
        staged = work / 'staged' / name
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(payload)
        plans.append(dict(path=name, previous_sha256=sha(old_raw), sha256=sha(payload), meta_sha256=sha(meta),
            source=current['source'], native_input=native_input,
            pixels_sha256=current['pixels_sha256'], cached_output=output,
            historical_sources=historical, local_file_id=int(header[1]),
            format_comparison='Identical class, local file ID, field layout and native texture format'))
        if len(plans) % 64 == 0:
            print('Staged existing textures:', len(plans), flush=True)
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Texture source changed during staging: ' + name)
    for row in plans:
        path = ROOT / row['path']
        if (sha(path.read_bytes()) != row['previous_sha256']
                or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']
                or sha((work / 'staged' / row['path']).read_bytes()) != row['sha256']):
            raise ValueError('Texture changed during staging: ' + row['path'])
    for row in plans:
        if row['sha256'] != row['previous_sha256']:
            path = ROOT / row['path']
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes((work / 'staged' / row['path']).read_bytes())
            temporary.replace(path)
    tools = [Path(__file__).resolve(), ROOT / 'scripts/replace_current_texture_assets.py',
             ROOT / 'scripts/replace_current_native_images.py']
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
        tools={path.relative_to(ROOT).as_posix(): sha(path.read_bytes()) for path in tools},
        inputs=inputs, outputs=plans, pending=pending,
        operation='Existing recorded native textures only. Current online objects take precedence over retained latest-APK copies. '
            'Preserve GUIDs, local file IDs, complete converted mip data and matching serialization formats. '
            'Derived font atlases, unresolved identities and changed formats remain outside this installation. '
            'No unused textures converted; no runtime validation for identical formats.')
    destination.write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Installed', len(plans), 'textures; changed', sum(row['sha256'] != row['previous_sha256'] for row in plans),
          '; pending', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', type=Path, required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    refresh(args.selection.resolve(), args.work, args.receipt.resolve())
