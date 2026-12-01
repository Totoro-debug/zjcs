"""Synchronize existing JSON sprite metadata and hashes with current PNG replacements."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from official_apk import Apk, ROOT
from official_source import OfficialSource
from validation_workspace import validation_root


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def sync(receipts, work, destination, *, only_configs=None):
    work = work.resolve()
    if work == validation_root() or not work.is_relative_to(validation_root()):
        raise ValueError('Use an isolated validation directory')
    if destination.exists():
        raise FileExistsError(destination)
    work.mkdir(parents=True, exist_ok=True)
    source = OfficialSource()
    definitions, aliases, leaves, inputs, bundles = {}, {}, {}, {}, {}
    with Apk.current() as apk:
        for receipt in receipts:
            raw = receipt.read_bytes()
            inputs[receipt.relative_to(ROOT).as_posix()] = sha(raw)
            proof = json.loads(raw)
            if proof['manifest'] != source.version or proof['apk_sha256'] != source.apk_sha256:
                raise ValueError('PNG bindings use another official source')
            for row in proof['outputs']:
                name = row['path']
                if not name.endswith('.png') or 'source' not in row:
                    continue
                if sha((ROOT / name).read_bytes()) != row['sha256']:
                    raise ValueError('Current PNG differs from its recorded replacement: ' + name)
                bundle = row['source']['bundle']
                if bundle not in bundles:
                    bundles[bundle] = {str(obj.path_id): obj for obj in apk.objects(bundle)}
                obj = bundles[bundle][str(row['source']['path_id'])]
                if obj.type.name != 'Sprite' or sha(obj.get_raw_data()) != row['original_sha256']:
                    continue
                value = obj.read()
                # Map11SupportUi.add_sprite projects pivots into the extracted
                # PNG, whose tight bounds can differ from the full Sprite rect.
                fields = dict(width=row['width'], height=row['height'],
                    border=[value.m_Border.x, value.m_Border.y, value.m_Border.z, value.m_Border.w],
                    ppu=value.m_PixelsToUnits,
                    pivot=[value.m_Pivot.x * row['width'], value.m_Pivot.y * row['height']],
                    normalized_pivot=[value.m_Pivot.x, value.m_Pivot.y])
                definitions[name] = dict(path=name, fields=fields, sha256=row['sha256'], previous_sha256=row['previous_sha256'],
                                         historical_output_sha256=row.get('historical_output_sha256'))
                for alias in (name, 'res://' + name, name.removeprefix('unity/')):
                    aliases[alias] = name
                leaves.setdefault(Path(name).name, set()).add(name)
    patterns = work / 'png-filenames.txt'
    patterns.write_text('\n'.join(leaves) + '\n', encoding='utf8')
    found = subprocess.run(['rg', '-l', '-F', '-f', str(patterns), '-g', '*.json', 'unity/Assets'],
                           cwd=ROOT, capture_output=True, encoding='utf8')
    if found.returncode not in (0, 1):
        raise ValueError(found.stderr)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode('utf8').split('\0'))
    plans, pending = [], []
    for relative in found.stdout.splitlines():
        path = ROOT / relative
        name = path.relative_to(ROOT).as_posix()
        if only_configs is not None and name not in only_configs:
            continue
        if path.name.endswith('manifest.json'):
            continue
        if name in dirty:
            pending.append(dict(path=name, reason='Concurrent modifications'))
            continue
        raw = path.read_bytes()
        document = json.loads(raw)
        changes = []
        def resolve(value):
            if not isinstance(value, str):
                return None
            if value in aliases:
                return definitions[aliases[value]]
            matches = leaves.get(value.rsplit('/', 1)[-1], set())
            if len(matches) == 1:
                return definitions[next(iter(matches))]
            return None
        def walk(value, location=''):
            if isinstance(value, list):
                for i, child in enumerate(value):
                    walk(child, location + '/' + str(i))
            elif isinstance(value, dict):
                binding = resolve(value.get('image_sprite_file'))
                fields = {}
                if binding:
                    fields = {'image_sprite_' + key: item for key, item in binding['fields'].items()
                              if key != 'normalized_pivot'}
                else:
                    binding = resolve(value.get('uri')) or resolve(value.get('file'))
                    if binding and 'width' in value and 'height' in value:
                        fields = {key: binding['fields'][key] for key in ('border', 'ppu')}
                        fields['pixelsPerUnit'] = fields['ppu']
                        if '/World/Map/' in name or '/Resources/Map' in name or 'pixelsPerUnit' in value:
                            fields.update({key: binding['fields'][key] for key in ('width', 'height', 'pivot')})
                        # The legacy tower table stores normalized pivots.
                        if '/TowerPush/' in name:
                            fields['pivot'] = binding['fields']['normalized_pivot']
                            fields.update({key: binding['fields'][key] for key in ('width', 'height')})
                        if 'sha256' in value:
                            if value['sha256'] not in (binding['previous_sha256'], binding['sha256'], binding['historical_output_sha256']):
                                # Legacy resource names retain the original PNG
                                # digest after subsequent committed conversions.
                                # It is a stable load key, not the current byte hash.
                                digest = value['sha256']
                                stem = Path(binding['path']).stem
                                if (not isinstance(digest, str) or len(digest) != 64
                                        or not all(c in '0123456789abcdef' for c in digest)
                                        or not (stem.endswith('-' + digest[:10]) or stem.endswith('_' + digest))):
                                    raise ValueError('Sprite catalogue hash differs from its PNG: ' + name + location)
                            fields['sha256'] = binding['sha256']
                edited = []
                for key, item in fields.items():
                    if key in value and value[key] != item:
                        value[key] = item
                        edited.append(key)
                if edited:
                    changes.append(dict(pointer=location, fields=edited))
                for key, child in value.items():
                    if isinstance(child, (dict, list)):
                        walk(child, location + '/' + key)
        walk(document)
        if changes:
            payload = json.dumps(document, ensure_ascii=False, separators=(',', ':')).encode('utf8')
            staged = work / 'staged' / name
            staged.parent.mkdir(parents=True, exist_ok=True)
            staged.write_bytes(payload)
            plans.append(dict(path=name, previous_sha256=sha(raw), sha256=sha(payload), changes=changes,
                              meta_sha256=sha(Path(str(path) + '.meta').read_bytes())))
    for name, digest in inputs.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError('PNG source receipt changed during synchronization: ' + name)
    for row in plans:
        path = ROOT / row['path']
        if (sha(path.read_bytes()) != row['previous_sha256']
                or sha(Path(str(path) + '.meta').read_bytes()) != row['meta_sha256']):
            raise ValueError('Sprite configuration changed during synchronization: ' + row['path'])
    for row in plans:
        path = ROOT / row['path']
        payload = (work / 'staged' / row['path']).read_bytes()
        if sha(payload) != row['sha256']:
            raise ValueError('Staged sprite configuration changed')
        temporary = path.with_name(path.name + '.current.tmp')
        temporary.write_bytes(payload)
        temporary.replace(path)
    destination.write_text(json.dumps(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=plans, pending=pending,
        operation='Update existing JSON sprite metadata and PNG catalogue hashes from the selected official Sprite objects; retain table schema, resource paths and unrelated module fields.'),
        ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Updated existing JSON bindings:', len(plans), 'sprite records:', sum(len(r['changes']) for r in plans), 'pending:', len(pending))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt', type=Path, action='append', required=True)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--activate', type=Path, required=True)
    parser.add_argument('--only-configs', type=Path, help='JSON array of existing configuration paths')
    args = parser.parse_args()
    selected = None
    if args.only_configs:
        selected = json.loads(args.only_configs.read_bytes())
        if not isinstance(selected, list) or not all(isinstance(name, str) for name in selected):
            parser.error('--only-configs must contain a JSON array of paths')
        selected = set(selected)
    sync([path.resolve() for path in args.receipt], args.work, args.activate, only_configs=selected)
