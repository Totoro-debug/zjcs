"""Replace existing standalone textures using recovered historical native object identities."""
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
from refresh_current_existing_sprites import pointer
from replace_current_native_images import serialization_format
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout


RECEIPT = 'assets/reference/current-recovered-native-textures-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def replace(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    selection = json.loads((work / 'recovered-current-texture-selection.json').read_bytes())['selected']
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
    bank = {(r['source']['input'], r['source']['cab'].lower(), str(r['source']['path_id'])): r for r in textures['textures']}
    source_inputs = {row['output']: row for row in union['inputs']}
    desired = defaultdict(dict)
    for row in selection:
        path = row['path']
        identity = row['identity']
        receipts = [identity['receipt']] + [h['receipt'] for h in row['historical']]
        if any(p in dirty for p in [path, path + '.meta', *receipts]):
            pending.append(dict(path=path, reason='Concurrent texture or source edit'))
            continue
        old, meta = read(path), read(path + '.meta')
        headers = re.findall(rb'(?m)^--- !u!(\d+) &(-?\d+)', old)
        assert len(headers) == 1 and headers[0][0] == b'28', 'Embedded textures require owner migration'
        historical = []
        for original in row['historical']:
            recorded = pointer(json.loads(read(original['receipt'])), original['pointer'])
            assert (recorded['sha256'] if isinstance(recorded, dict) else recorded) == original['sha256']
            if original['sha256'] in (sha(old), sha(old.replace(b'\r\n', b'\n'))):
                historical.append(original)
        if not historical:
            pending.append(dict(path=path, reason='Installed texture differs from historical output; recover later transition'))
            inputs.pop(path)
            continue
        recorded = pointer(json.loads(read(identity['receipt'])), identity['pointer'])
        assert recorded == identity['record'], path
        native_origin = recorded['source']
        while isinstance(native_origin.get('source'), dict):
            native_origin = native_origin['source']
        assert native_origin == identity['source']
        candidate = row['current']
        origin = candidate['source']
        key = origin['input'], origin['cab'].lower(), str(origin['path_id'])
        assert bank[key] == candidate
        assert Path(native_origin['bundle']).name == Path(origin['input']).name
        assert str(native_origin['path_id']) == str(origin['path_id'])
        converted, = [r for r in candidate['outputs'] if r['path'].endswith('.asset')]
        payload = read((cache / 'all-assets/windows-textures' / converted['path']).relative_to(ROOT).as_posix())
        assert sha(payload) == converted['sha256']
        assert re.search(rb'(?m)^  m_Name: ([^\r\n]*)', old)[1] == re.search(rb'(?m)^  m_Name: ([^\r\n]*)', payload)[1]
        pixels = bytes.fromhex(re.search(rb'(?m)^  _typelessdata: [\'\"]?([0-9a-f]*)[\'\"]?\r?$', payload)[1].decode())
        assert sha(pixels) == candidate['pixels_sha256']
        offset = 0
        for mip in candidate['mips']:
            size = mip.get('native_size', mip.get('rgba_size'))
            digest = mip.get('native_sha256', mip.get('rgba_sha256'))
            assert size is not None and digest is not None and sha(pixels[offset:offset + size]) == digest
            offset += size
        assert offset == len(pixels)
        payload, count = re.subn(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &' + headers[0][1], payload)
        assert count == 1
        payload = retain_version_layout(old, retain_editor_defaults(old, payload))
        if serialization_format(old) != serialization_format(payload):
            pending.append(dict(path=path, reason='Serialization or native texture format changed; validation required'))
            continue
        if b'\r\n' in old:
            payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
        staged = work / 'recovered-textures-staged' / path
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(payload)
        outputs.append(dict(path=path, previous_sha256=sha(old), sha256=sha(payload), meta_sha256=sha(meta),
            historical=historical, historical_identity=identity, source=origin,
            pixels_sha256=candidate['pixels_sha256'], mips=candidate['mips'], cached_output=converted))
        inputs.pop(path)
        desired[origin['input']][key] = candidate
    verified = {}
    with CurrentNativeApk(cache, source.version) as apk:
        assert apk.native_union_identity == dict(path=union_path, sha256=inputs[union_path])
        for input_name, wanted in desired.items():
            record = source_inputs[input_name]
            prepared = read((cache / input_name).relative_to(ROOT).as_posix())
            assert sha(prepared) == record['decoded_sha256']
            if record['format'] == 'builtin':
                entry = record['source']['apk_entry']
                assert sha(apk.archive.read(entry)) == record['raw_sha256']
                apk.load_builtin(entry)
                objects = {(o.assets_file.name.lower(), str(o.path_id)): o for o in apk.env.objects}
                origin = env = None
            else:
                if record['source']['origin'] == 'apk_zip':
                    origin = record['source']
                    assert origin['apk_sha256'] == source.apk_sha256 and origin.get('apk_manifest', source.apk_version) == source.apk_version
                    raw_input = apk.archive.read(origin['apk_entry'])
                else:
                    current = apk.reader.read(record['package'], record['name'])
                    raw_input, origin = current.data, current.provenance
                assert sha(raw_input) == record['raw_sha256'] and hashlib.md5(raw_input).hexdigest() == record['hash']
                decoded = Apk.decode(raw_input)
                assert sha(decoded) == record['decoded_sha256']
                env = UnityPy.load(decoded)
                objects = {(o.assets_file.name.lower(), str(o.path_id)): o for o in env.objects if o.type.name == 'Texture2D'}
            for key, candidate in wanted.items():
                obj = objects[(key[1], key[2])]
                assert obj.type.name == 'Texture2D' and sha(obj.get_raw_data()) == candidate['source']['object_sha256']
                assert obj.read().m_Name == candidate['source']['name']
                if origin is None:
                    provenance = apk.provenance(obj)
                else:
                    fields = ('origin', 'url', 'manifest', 'source_manifest', 'apk_manifest', 'apk_sha256', 'apk_entry', 'raw_size', 'raw_sha256')
                    provenance = {k: origin[k] for k in fields if k in origin}
                    provenance.update(bundle=record['name'], bundle_hash=record['hash'], path_id=str(obj.path_id))
                    if origin['origin'] == 'official_cdn':
                        provenance.update(bundle_size=len(raw_input), bundle_sha256=sha(raw_input))
                verified[key] = dict(candidate['source'], **provenance)
            objects.clear()
            env = None
            gc.collect()
    for row in outputs:
        origin = row['source']
        row['source'] = verified[(origin['input'], origin['cab'].lower(), str(origin['path_id']))]
    for name in ('scripts/refresh_current_recovered_textures.py', 'scripts/replace_current_texture_assets.py',
                 'scripts/replace_current_native_images.py', 'scripts/current_native_apk.py', 'scripts/official_apk.py'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        path = ROOT / row['path']
        assert sha(path.read_bytes()) == row['previous_sha256']
        assert sha(Path(str(path) + '.meta').read_bytes()) == row['meta_sha256']
        assert sha((work / 'recovered-textures-staged' / row['path']).read_bytes()) == row['sha256']
    assert outputs
    for row in outputs:
        if row['sha256'] != row['previous_sha256']:
            (ROOT / row['path']).write_bytes((work / 'recovered-textures-staged' / row['path']).read_bytes())
    proof = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs, pending=pending,
        operation='Replace only existing standalone Texture2D assets located by historical bundle and native path ID, with matching native names. Preserve GUID, local file ID, metadata, serialized layout and native texture format; migrate complete current fields and all mip data. Verify actual latest APK/CDN inputs and native object hashes. Same format: direct replacement without runtime validation or conversion of unused resources.')
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode())
    print('Installed existing textures:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    replace(parser.parse_args().work)
