"""Refresh installed legacy partner atlas copies from their actual current objects."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from current_native_apk import CurrentNativeApk
from official_source import ROOT, OfficialSource
from refresh_current_battle_bgm_assets import sha, encode
from replace_current_native_images import serialization_format
from replace_current_texture_assets import retain_editor_defaults, retain_version_layout


BASIS = 'assets/reference/current-existing-sprites-source-manifest.json'
RECEIPT = 'assets/reference/current-partner-atlas-duplicates-source-manifest.json'


def refresh(work, selection):
    work = work.resolve()
    assert work.parent == ROOT / 'output/validation' and (work / '.zjcs-validation.json').is_file()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending, staged = {}, [], [], {}

    def read(path):
        assert path not in dirty, ('Concurrent atlas input', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    basis = json.loads(read(BASIS))
    assert basis['manifest'] == source.version and basis['apk_sha256'] == source.apk_sha256
    conversion_path = source.prepared_path / 'native-conversion/all-assets/windows-textures/source-manifest.json'
    conversion = json.loads(read(conversion_path.relative_to(ROOT).as_posix()))
    assert conversion['manifest'] == source.version and conversion['completed']
    rows = {r['source']['object_sha256']: r for r in conversion['textures']}
    selection_rows = json.loads(selection.read_bytes())
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        read(apk.native_union_identity['path'])
        for item in selection_rows:
            path, history_path, identity = item['path'], item['receipt'], item['identity']
            assert path.startswith('unity/Assets/Official/Partners/UI/') and path.endswith('.asset')
            history = json.loads(read(history_path))
            record = history['objects'][identity]
            assert record['type'] == 'Texture2D' and path.endswith(record['output'])
            raw, meta = read(path), read(path + '.meta')
            expected = history['installed_output_sha256'][path]
            assert expected in {sha(raw), sha(raw.replace(b'\r\n', b'\n'))}, path
            assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == record['guid']
            origin = record['source']
            obj, = [o for o in apk.objects(origin['bundle']) if str(o.path_id) == origin['path_id']]
            assert obj.type.name == 'Texture2D'
            native = apk.provenance(obj)
            object_sha = sha(obj.get_raw_data())
            proofs = [r for r in basis['textures'] if r['source'] == native and r['object_sha256'] == object_sha]
            if not proofs:
                pending.append(dict(path=path, reason='Current actual sprite-to-texture binding requires recovery'))
                continue
            for proof in proofs:
                assert sha(read(proof['path'])) == proof['sha256']
                assert sha(read(proof['path'] + '.meta')) == proof['meta_sha256']
            row = rows[object_sha]
            assert str(row['source']['path_id']) == origin['path_id']
            assert Path(row['source']['input']).name == origin['bundle']
            converted, = [r for r in row['outputs'] if r['path'].endswith('.asset')]
            cached_path = conversion_path.parent / converted['path']
            payload = cached_path.read_bytes()
            assert sha(payload) == converted['sha256']
            inputs[cached_path.relative_to(ROOT).as_posix()] = sha(payload)
            before_name = re.search(rb'(?m)^  m_Name: (.+)\r?$', raw)[1].decode().strip()
            current_name = obj.peek_name()
            base = lambda name: re.sub(r'-[a-f0-9]{8}$', '', name)
            if base(before_name) != base(current_name):
                pending.append(dict(path=path, reason='Current atlas name or dimensions changed; module validation required', previous_name=before_name, current_name=current_name))
                continue
            local_id = re.search(rb'(?m)^--- !u!28 &(-?\d+)', raw)[1]
            payload, count = re.subn(rb'(?m)^--- !u!28 &-?\d+', b'--- !u!28 &' + local_id, payload)
            assert count == 1
            payload = retain_version_layout(raw, retain_editor_defaults(raw, payload))
            if serialization_format(raw) != serialization_format(payload):
                pending.append(dict(path=path, reason='Changed format requires Unity verification'))
                continue
            if b'\r\n' in raw:
                payload = payload.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            destination = work / 'staged' / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(payload)
            staged[path] = payload
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta),
                source=native, object_sha256=object_sha, historical=dict(receipt=history_path, identity=identity),
                current_sprite_binding_proofs=proofs, cached_output=converted, pixels_sha256=row['pixels_sha256'],
                previous_name=before_name, current_name=current_name,
                format='Complete current RGBA32 mip payload and sampling; retain installed serialization schema, GUID and local object ID'))
    read('scripts/refresh_current_partner_atlas_duplicates.py')
    read('scripts/replace_current_texture_assets.py')
    read('scripts/replace_current_native_images.py')
    for path, expected in inputs.items():
        assert sha((ROOT / path).read_bytes()) == expected, ('Input changed', path)
    for row in outputs:
        backup = work / 'preimages' / row['path']
        backup.parent.mkdir(parents=True, exist_ok=True)
        backup.write_bytes(read(row['path']))
        assert sha(backup.read_bytes()) == row['previous_sha256']
    backup = work / 'preimages'
    backup.mkdir(exist_ok=True)
    (backup / 'completed.json').write_bytes(encode(dict(outputs=outputs)))
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == inputs.pop(row['path'])
        (ROOT / row['path']).write_bytes(staged[row['path']])
    assert outputs
    (ROOT / RECEIPT).write_bytes(encode(dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=inputs, outputs=outputs, pending=pending,
        operation='Replace only selected installed historical partner atlas texture copies. Resolve current objects by the recorded bundle and PathID and confirm the exact current sprite-to-texture provenance, raw native hash and independently installed current texture proof. Allow only the generated atlas content-hash suffix to change, preserve complete current mip/sampling data, existing local IDs/GUIDs and identical resource schema. Existing current sprites retain their own canonical texture bindings. No unused texture conversion and no runtime validation for identical formats.')))
    print('Current partner atlas copies:', len(outputs), 'changed:', sum(r['sha256'] != r['previous_sha256'] for r in outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--selection', type=Path, required=True)
    args = parser.parse_args()
    refresh(args.work, args.selection)
