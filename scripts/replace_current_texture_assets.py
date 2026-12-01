"""Replace existing native texture assets from the selected verified conversion cache."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import yaml

from official_source import OfficialSource
from official_apk import ROOT
from replace_current_native_images import serialization_format
from validation_workspace import validation_root


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def retain_editor_defaults(previous, payload):
    """Retain only known zero-valued editor fields absent from player type trees."""
    for field in (b'm_ImageContentsHash', b'm_VTOnly', b'm_AlphaIsTransparency'):
        if re.search(rb'(?m)^  ' + field + rb':', payload):
            continue
        match = re.search(rb'(?m)^  ' + field + rb':[^\n]*(?:\n    [^\n]*)*\n?', previous)
        if match is None:
            continue
        value = yaml.safe_load(match[0].decode('utf8'))[field.decode()]
        expected = {'serializedVersion': 2, 'Hash': '0' * 32} if field == b'm_ImageContentsHash' else 0
        # YAML interprets the all-zero hash as an integer in some exports.
        if isinstance(value, dict) and value.get('Hash') == 0:
            value['Hash'] = '0' * 32
        if value != expected:
            return payload
        block = match[0].replace(b'\r\n', b'\n').rstrip(b'\n') + b'\n'
        payload = payload.replace(b'  image data:', block + b'  image data:', 1)
    return payload


def retain_version_layout(previous, payload):
    """Keep the installed spelling of converter-supplied serialization versions."""
    if not re.search(rb'(?m)^  serializedVersion:', previous):
        payload = re.sub(rb'(?m)^  serializedVersion: 2\n', b'', payload)
    for field in (b'm_TextureSettings', b'm_StreamData'):
        pattern = rb'(?m)^  ' + field + rb':[^\n]*(?:\n    [^\n]*)*'
        old = re.search(pattern, previous)
        if old is None or b'serializedVersion:' in old[0]:
            continue
        def remove(match):
            block = re.sub(rb', serializedVersion: 2(?=[,}])', b'', match[0])
            block = re.sub(rb'serializedVersion: 2, ', b'', block)
            return re.sub(rb'\n    serializedVersion: 2(?=\n|$)', b'', block)
        payload = re.sub(pattern, remove, payload)
    return payload


def replace(receipt_paths, work, destination, *, only_paths=None):
    work = work.resolve()
    if work == validation_root() or not work.is_relative_to(validation_root()):
        raise ValueError('Use an isolated validation directory')
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion'
    conversion = cache / 'all-assets/windows-textures'
    inputs = {}

    def read(path):
        raw = path.read_bytes()
        inputs[path.relative_to(ROOT).as_posix()] = sha(raw)
        return json.loads(raw)

    native_inputs = read(cache / 'source-manifest.json')
    inventory = read(cache / 'all-assets/inventory.json')
    textures = read(conversion / 'source-manifest.json')
    if (any(d['manifest'] != source.version for d in (native_inputs, inventory, textures))
            or native_inputs['apk_sha256'] != source.apk_sha256
            or inventory['input_manifest_sha256'] != inputs[(cache / 'source-manifest.json').relative_to(ROOT).as_posix()]
            or textures['inventory_sha256'] != inputs[(cache / 'all-assets/inventory.json').relative_to(ROOT).as_posix()]
            or not textures['completed']):
        raise ValueError('Texture conversion cache is not bound to the selected official source')
    bank = {}
    for row in textures['textures']:
        if not row['source']['input'].startswith('inputs/DefaultPackage/'):
            continue
        key = (Path(row['source']['input']).name, str(row['source']['path_id']))
        if key in bank:
            raise ValueError('Ambiguous texture identity: ' + str(key))
        bank[key] = row
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode('utf8').split('\0'))
    plans = {}
    pending = []
    for receipt_path in receipt_paths:
        document = read(receipt_path)
        recorded = document.get('installed_output_sha256', document.get('installed', document.get('outputs', {})))
        if isinstance(recorded, list):
            recorded = {row['path']: row['sha256'] for row in recorded
                        if isinstance(row, dict) and 'path' in row and 'sha256' in row}
        if not isinstance(recorded, dict):
            recorded = {}
        rows = document['textures']
        if isinstance(rows, dict):
            rows = rows.values()
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get('source'), dict):
                continue
            output = row.get('output', {})
            if not output and row.get('path') in recorded:
                output = dict(path=row['path'], sha256=recorded[row['path']])
            if not isinstance(output, dict) or not output.get('path', '').startswith('unity/Assets/'):
                continue
            name = output['path']
            if not name.endswith('.asset') or not row['source'].get('bundle') or 'path_id' not in row['source']:
                continue
            if only_paths is not None and name not in only_paths:
                continue
            path = ROOT / name
            if not path.is_file():
                continue
            old = path.read_bytes()
            header = re.search(rb'(?m)^--- !u!28 &(-?\d+)', old)
            if header is None:
                continue
            name_field = re.search(rb'(?m)^  m_Name: (.*)\r?$', old)
            original_name = row.get('original_fields', {}).get('m_Name')
            if original_name is None and name_field is not None:
                original_name = str(yaml.safe_load(name_field[1].decode('utf8')))
            current = bank.get((row['source']['bundle'], str(row['source']['path_id'])))
            relocated_catalog = []
            if current is None:
                # Packing can move an existing texture to another bundle. Retain
                # both its stable object ID and name; a name alone is ambiguous
                # between character and NPC atlases.
                candidates = [item for (_, number), item in bank.items()
                              if number == str(row['source']['path_id'])
                              and item['source']['name'] == original_name]
                if len(candidates) == 1:
                    candidate = candidates[0]
                    relocated_catalog = [asset for asset in native_inputs['catalogs']['DefaultPackage']['merged']
                                         if asset['bundle'] == Path(candidate['source']['input']).name
                                         and Path(asset['path']).stem == candidate['source']['name']]
                    if len(relocated_catalog) == 1:
                        current = candidate
            if current is None or current['source']['name'] != original_name:
                pending.append(dict(path=name, reason='Current texture identity requires recovery'))
                continue
            if name in dirty or name + '.meta' in dirty:
                pending.append(dict(path=name, reason='Concurrent modifications'))
                continue
            if sha(old) != output['sha256']:
                pending.append(dict(path=name, reason='Installed texture differs from its historical receipt'))
                continue
            native = current['outputs'][0]
            payload = (conversion / native['path']).read_bytes()
            if sha(payload) != native['sha256']:
                raise ValueError('Cached texture payload changed: ' + name)
            # Preserve the installed local object ID as well as its metadata GUID.
            payload, count = re.subn(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &' + header[1], payload)
            if count != 1:
                raise ValueError('Expected one converted Texture2D: ' + name)
            payload = retain_editor_defaults(old, payload)
            payload = retain_version_layout(old, payload)
            if serialization_format(old) != serialization_format(payload):
                pending.append(dict(path=name, reason='Serialization format changed; module validation required'))
                continue
            if b'\r\n' in old:
                payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            metadata = Path(str(path) + '.meta').read_bytes()
            staged = work / 'staged' / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            plan = dict(path=name, previous_sha256=sha(old), sha256=sha(payload),
                        meta_sha256=sha(metadata), source=current['source'],
                        pixels_sha256=current['pixels_sha256'], cached_output=native,
                        relocated_catalog=relocated_catalog,
                        historical_receipt=receipt_path.relative_to(ROOT).as_posix())
            if name in plans:
                compare = lambda record: {key: value for key, value in record.items() if key != 'historical_receipt'}
                if compare(plans[name]) != compare(plan):
                    raise ValueError('Conflicting texture plans: ' + name)
            else:
                plans[name] = plan
            if len(plans) % 64 == 0:
                print('Staged existing texture assets:', len(plans), flush=True)
    for name, digest in inputs.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('Source receipt changed during staging: ' + name)
    for name, row in plans.items():
        path = ROOT / name
        if (sha(path.read_bytes()) != row['previous_sha256']
                or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']
                or sha((work / 'staged' / name).read_bytes()) != row['sha256']):
            raise ValueError('Texture changed during staging: ' + name)
    for name, row in plans.items():
        if row['previous_sha256'] != row['sha256']:
            path = ROOT / name
            temporary = path.with_name(path.name + '.current.tmp')
            temporary.write_bytes((work / 'staged' / name).read_bytes())
            temporary.replace(path)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256,
                 generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs,
                 replacement_policy='Existing Texture2D assets only; preserve GUID, local fileID, serialized field layout and native texture format. Same-format direct replacement without runtime validation.',
                 outputs=list(plans.values()), pending=pending)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Installed:', len(plans), 'changed:', sum(r['previous_sha256'] != r['sha256'] for r in plans.values()),
          'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, action='append', required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--activate', type=Path, required=True)
    parser.add_argument('--only-paths', type=Path, help='JSON array of existing repository-relative paths')
    args = parser.parse_args()
    selected = None
    if args.only_paths:
        selected = json.loads(args.only_paths.read_bytes())
        if not isinstance(selected, list) or not all(isinstance(path, str) for path in selected):
            parser.error('--only-paths must contain a JSON array of paths')
        selected = set(selected)
    replace([p.resolve() for p in args.receipt], args.work, args.activate, only_paths=selected)
