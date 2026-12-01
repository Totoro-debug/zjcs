"""Bind current native shader text when only historical newline hashes differ."""
import json
from pathlib import Path

from bind_current_materials import sha
from official_apk import Apk, ROOT
from official_source import OfficialSource


def bind():
    destination = ROOT / 'assets/reference/current-retained-native-shaders-source-manifest.json'
    if destination.exists():
        raise FileExistsError(destination)
    previous_path = ROOT / 'assets/reference/current-installed-native-shaders-source-manifest.json'
    previous_raw = previous_path.read_bytes()
    selected = OfficialSource()
    cache = selected.prepared_path / 'native-conversion/all-assets/windows-shaders'
    cache_path = cache / 'source-manifest.json'
    cache_raw = cache_path.read_bytes()
    converted = json.loads(cache_raw)
    if converted['manifest'] != selected.version or not converted['completed'] or converted['unresolved']:
        raise ValueError('Current native shader conversion is incomplete')
    inventory = cache.parent / 'inventory.json'
    if sha(inventory.read_bytes()) != converted['inventory_sha256']:
        raise ValueError('Shader object inventory changed')
    mapping = {(r['source']['input'].removeprefix('inputs/DefaultPackage/'), r['source']['path_id']):r
               for r in converted['shaders'] if r['source']['input'].startswith('inputs/DefaultPackage/')}
    inputs = {previous_path.relative_to(ROOT).as_posix():sha(previous_raw),
              cache_path.relative_to(ROOT).as_posix():sha(cache_raw),
              inventory.relative_to(ROOT).as_posix():converted['inventory_sha256']}
    outputs, bundles = [], {}
    with Apk.current() as apk:
        for pending in json.loads(previous_raw)['pending']:
            if not pending['reason'].startswith('Activated payload has no recorded conversion'):
                continue
            name, receipt_name = pending['path'], pending['receipt']
            receipt_raw = (ROOT / receipt_name).read_bytes()
            receipt = json.loads(receipt_raw)
            objects = receipt.get('objects', receipt.get('resources', {}))
            installed = receipt.get('installed_output_sha256', receipt.get('installed', {}))
            row, = [r for r in objects.values() if r.get('type') == 'Shader' and r.get('output') and name.endswith('/' + r['output'])]
            identity = row['source']
            current = mapping[identity['bundle'], identity['path_id']]
            converted_raw = (cache / current['path']).read_bytes()
            if sha(converted_raw) != current['sha256']:
                raise ValueError('Current shader payload changed')
            payload, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
            if payload.replace(b'\r\n', b'\n') != converted_raw.replace(b'\r\n', b'\n'):
                raise ValueError('Shader text differs beyond newline convention: ' + name)
            normalized_meta = meta.replace(b'\r\n', b'\n')
            if installed[name + '.meta'] not in {sha(meta), sha(normalized_meta), sha(normalized_meta.replace(b'\n', b'\r\n'))}:
                raise ValueError('Shader metadata changed: ' + name)
            bundle = identity['bundle']
            if bundle not in bundles:
                bundles[bundle] = {str(o.path_id):o for o in apk.objects(bundle)}
            obj = bundles[bundle][identity['path_id']]
            if obj.type.name != 'Shader' or sha(obj.get_raw_data()) != current['source']['object_sha256']:
                raise ValueError('Current shader source identity changed')
            for program in current['programs']:
                if sha((cache / program['path']).read_bytes()) != program['sha256']:
                    raise ValueError('Current original GPU program changed')
            inputs[receipt_name] = sha(receipt_raw)
            outputs.append(dict(path=name, sha256=sha(payload), meta_sha256=sha(meta),
                                historical_output_sha256=installed[name], converted_sha256=current['sha256'],
                                source=apk.provenance(obj), original_sha256=sha(obj.get_raw_data())))
        proof = dict(manifest=apk.version, apk_sha256=apk.source.apk_sha256,
                     generator_sha256=sha(Path(__file__).read_bytes()), inputs=inputs, outputs=outputs,
                     replacement_policy='Installed shader text equals the complete current Windows conversion after LF/CRLF normalization. Verify the pinned original Shader object and GPU programs; retain exact installed bytes and metadata without conversion or runtime validation. Historical output hashes remain unchanged in their original receipts.')
    for name, expected in inputs.items():
        if sha((ROOT / name).read_bytes()) != expected:
            raise ValueError('Shader source receipt changed: ' + name)
    for row in outputs:
        if sha((ROOT / row['path']).read_bytes()) != row['sha256'] or sha((ROOT / (row['path'] + '.meta')).read_bytes()) != row['meta_sha256']:
            raise ValueError('Shader changed during binding: ' + row['path'])
    destination.write_text(json.dumps(proof, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('Bound retained current shader payloads:', len(outputs))


if __name__ == '__main__':
    bind()
