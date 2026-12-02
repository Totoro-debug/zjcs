"""Bind existing Texture2D files only when all same-name current objects have identical complete contents."""
from __future__ import annotations

import argparse
from collections import defaultdict
import gc
import hashlib
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT, Apk, UnityPy
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer, texture_equivalent


RECEIPT = 'assets/reference/current-unanimous-texture-contents-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selection = json.loads((work / 'additional-unanimous-native-texture-selection.json').read_bytes())['selected']
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending = {}, [], []

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    cache = source.prepared_path / 'native-conversion'
    union_path = (cache / 'source-manifest.json').relative_to(ROOT).as_posix()
    union = json.loads(read(union_path))
    inventory_path = (cache / 'all-assets/inventory.json').relative_to(ROOT).as_posix()
    inventory = json.loads(read(inventory_path))
    texture_path = (cache / 'all-assets/windows-textures/source-manifest.json').relative_to(ROOT).as_posix()
    textures = json.loads(read(texture_path))
    assert union['manifest'] == inventory['manifest'] == textures['manifest'] == source.version
    assert union['apk_sha256'] == source.apk_sha256 and inventory['input_manifest_sha256'] == inputs[union_path]
    assert textures['inventory_sha256'] == inputs[inventory_path] and textures['completed']
    by_name = defaultdict(list)
    for row in textures['textures']:
        by_name[row['source']['name']].append(row)
    source_inputs = {row['output']: row for row in union['inputs']}
    desired, accepted = defaultdict(dict), []
    for row in selection:
        path = row['path']
        if path in dirty or path + '.meta' in dirty:
            pending.append(dict(path=path, reason='Concurrent texture edit'))
            continue
        raw, meta = read(path), read(path + '.meta')
        assert sha(raw) == row['sha256'] and sha(meta) == row['meta_sha256']
        headers = re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)', raw)
        assert len(headers) == 1 and headers[0][0] == b'28', 'Embedded objects need separate owner binding'
        name = row['native_name']
        assert not name.startswith('sactx-'), 'Packed atlas aliases require original pointer identity'
        candidates = by_name[name]
        assert candidates and {r['pixels_sha256'] for r in candidates} == {row['candidates'][0]['pixels_sha256']}
        checked = {}
        for candidate in candidates:
            converted, = [r for r in candidate['outputs'] if r['path'].endswith('.asset')]
            if converted['path'] not in checked:
                payload = read((cache / 'all-assets/windows-textures' / converted['path']).relative_to(ROOT).as_posix())
                assert sha(payload) == converted['sha256'] and texture_equivalent(raw, payload), path
                data = re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]*)[\'\"]?\r?$', payload)
                assert data is not None
                pixels = bytes.fromhex(data[1].decode())
                assert sha(pixels) == candidate['pixels_sha256']
                offset = 0
                for mip in candidate['mips']:
                    size = mip.get('native_size', mip.get('rgba_size'))
                    digest = mip.get('native_sha256', mip.get('rgba_sha256'))
                    assert size is not None and digest is not None and sha(pixels[offset:offset + size]) == digest
                    offset += size
                assert offset == len(pixels), 'Complete mip chain must be consumed'
                checked[converted['path']] = True
            origin = candidate['source']
            key = origin['input'], origin['cab'].lower(), str(origin['path_id'])
            desired[origin['input']][key] = candidate
        historical = []
        for original in row['historical']:
            if original['receipt'] in dirty:
                continue
            value = pointer(json.loads(read(original['receipt'])), original['pointer'])
            assert (value['sha256'] if isinstance(value, dict) else value) == original['sha256']
            if original['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                historical.append(original)
        assert historical, ('Historical output snapshot requires recovery', path)
        accepted.append((row, candidates, historical))
        inputs.pop(path)
    verified = {}
    with CurrentNativeApk(cache, source.version) as apk:
        assert apk.native_union_identity == dict(path=union_path, sha256=inputs[union_path])
        for ordinal, (input_name, wanted) in enumerate(desired.items(), 1):
            record = source_inputs[input_name]
            prepared = read((cache / input_name).relative_to(ROOT).as_posix())
            assert sha(prepared) == record['decoded_sha256']
            if record['format'] == 'builtin':
                entry = record['source']['apk_entry']
                assert sha(apk.archive.read(entry)) == record['raw_sha256']
                apk.load_builtin(entry)
                objects = {(o.assets_file.name.lower(), str(o.path_id)): o for o in apk.env.objects}
                origin = None
                env = None
            else:
                if record['source']['origin'] == 'apk_zip':
                    origin = record['source']
                    assert origin['apk_sha256'] == source.apk_sha256 and origin.get('apk_manifest', source.apk_version) == source.apk_version
                    raw_input = apk.archive.read(origin['apk_entry'])
                else:
                    current = apk.reader.read(record['package'], record['name'])
                    raw_input, origin = current.data, current.provenance
                assert sha(raw_input) == record['raw_sha256']
                assert hashlib.md5(raw_input).hexdigest() == record['hash']
                decoded = Apk.decode(raw_input)
                assert sha(decoded) == record['decoded_sha256']
                env = UnityPy.load(decoded)
                objects = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects if o.type.name == 'Texture2D'}
            for key, candidate in wanted.items():
                obj = objects[(key[1], key[2])]
                assert obj.type.name == 'Texture2D' and sha(obj.get_raw_data()) == candidate['source']['object_sha256']
                assert obj.read().m_Name == candidate['source']['name']
                if origin is None:
                    native_origin = apk.provenance(obj)
                else:
                    fields = ('origin', 'url', 'manifest', 'source_manifest', 'apk_manifest', 'apk_sha256', 'apk_entry', 'raw_size', 'raw_sha256')
                    native_origin = {k: origin[k] for k in fields if k in origin}
                    native_origin.update(bundle=record['name'], bundle_hash=record['hash'], path_id=str(obj.path_id))
                    if origin['origin'] == 'official_cdn':
                        native_origin.update(bundle_size=len(raw_input), bundle_sha256=sha(raw_input))
                converted, = [r for r in candidate['outputs'] if r['path'].endswith('.asset')]
                verified[key] = dict(source=dict(candidate['source'], **native_origin),
                    object_sha256=sha(obj.get_raw_data()), cached_output=converted, pixels_sha256=candidate['pixels_sha256'])
            objects.clear()
            env = None
            gc.collect()
            if ordinal % 32 == 0:
                print('Verified current texture input packages:', ordinal, '/', len(desired), flush=True)
    for row, candidates, historical in accepted:
        keys = {(c['source']['input'], c['source']['cab'].lower(), str(c['source']['path_id'])) for c in candidates}
        outputs.append(dict(path=row['path'], previous_sha256=row['sha256'], sha256=row['sha256'], meta_sha256=row['meta_sha256'],
            name=row['native_name'], type='Texture2D', historical=historical, sources=[verified[key] for key in sorted(keys)],
            format='Existing complete Texture2D bytes, local object ID, GUID and metadata retained',
            identity='Content binding: every current native object with this exact non-generated name has matching full converted texture fields and mip pixels; no unique old object mapping is invented'))
    for name in ('scripts/bind_current_unanimous_texture_contents.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/refresh_current_existing_sprites.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    assert outputs
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, pending=pending,
        operation='Bind only existing, historically recorded standalone Texture2D assets whose complete converted fields match every exact same-name current texture. Verify each actual latest-APK/CDN input, complete native object bytes and all cached mip data before retaining the installed bytes and metadata. Generated atlas aliases, changed/ambiguous named objects and concurrent edits remain outside this scope. Same contents and format: no runtime validation or unused resource conversion.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Retained unanimous complete current Texture2D contents:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
