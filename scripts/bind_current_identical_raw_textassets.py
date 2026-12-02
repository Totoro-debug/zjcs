"""Bind existing raw TextAssets to unanimous, byte-identical current native payloads."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT, canonical_bundle_name
from official_source import OfficialSource
from refresh_current_material_property_maps import pointer


RECEIPT = 'assets/reference/current-existing-raw-textassets-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    plan_raw = (work / 'current-existing-raw-textasset-candidates.json').read_bytes()
    plan = json.loads(plan_raw)
    history = {r['path']: r for r in json.loads((work / 'whole-repository-old-resource-selection.json').read_bytes())['remaining']}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, outputs, pending = {}, [], []

    def read(path):
        assert path not in dirty, ('Concurrent source edit', path)
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    objects = {}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for row in plan['matched']:
            path = row['path']
            if path in dirty or path + '.meta' in dirty:
                pending.append(dict(path=path, reason='Concurrent source edit'))
                continue
            before, meta = read(path), read(path + '.meta')
            assert sha(before) == row['sha256']
            assert Path(path).suffix in ('.bytes', '.txt')
            aliases = {Path(path).stem}
            if path.endswith('.bytes') and not Path(path).stem.endswith('.skel'):
                aliases.add(Path(path).stem + '.skel')
            historical = []
            for original in history[path]['historical']:
                if original['receipt'] in dirty:
                    continue
                receipt = json.loads(read(original['receipt']))
                value = pointer(receipt, original['pointer'])
                assert (value.get('sha256') if isinstance(value, dict) else value) == original['sha256']
                if original['sha256'] == sha(before):
                    historical.append(original)
            if not historical:
                pending.append(dict(path=path, reason='Historical installation snapshot requires recovery'))
                inputs.pop(path)
                continue
            origins = []
            for candidate in row['candidates']:
                name = candidate['name']
                assert name in aliases
                # Every indexed current object with this native name must have
                # the same complete payload; do not choose an old same-name
                # object when a current variant has changed.
                group = plan['current'][name]
                assert group and {r['payload_sha256'] for r in group} == {sha(before)}
                for entry in group:
                    key = entry['cab'].lower(), str(entry['source']['path_id'])
                    if key not in objects:
                        apk.load(canonical_bundle_name(apk.cabs[key[0]], apk.index))
                        obj = apk.env.get_cab(key[0]).objects[int(key[1])]
                        assert obj.type.name == 'TextAsset' and sha(obj.get_raw_data()) == entry['object_sha256']
                        data = obj.read()
                        payload = data.m_Script if isinstance(data.m_Script, bytes) else data.m_Script.encode('utf-8', 'surrogateescape')
                        assert data.m_Name == name and payload == before
                        origin = apk.provenance(obj)
                        assert origin == entry['source']
                        objects[key] = dict(source=origin, cab=obj.assets_file.name, name=name,
                            object_sha256=sha(obj.get_raw_data()), payload_sha256=sha(payload), bytes=len(payload))
                    origins.append(objects[key])
            unique = {(r['cab'].lower(), r['source']['path_id']): r for r in origins}
            assert unique
            committed_meta = subprocess.check_output(['git', 'show', 'HEAD:' + path + '.meta'], cwd=ROOT)
            assert committed_meta.replace(b'\r\n', b'\n') == meta.replace(b'\r\n', b'\n')
            outputs.append(dict(path=path, previous_sha256=sha(before), sha256=sha(before), meta_sha256=sha(meta),
                historical=historical, sources=list(unique.values()),
                format='Existing complete raw TextAsset payload, extension, bytes and metadata retained',
                identity='Content binding: all current indexed objects of each matching native name have the same full payload; no unique historical object mapping is invented'))
            inputs.pop(path)
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    read('scripts/bind_current_identical_raw_textassets.py')
    read('scripts/current_native_apk.py')
    read('scripts/official_apk.py')
    read('scripts/refresh_current_material_property_maps.py')
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256']
    assert outputs
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs,
        selection_sha256=sha(plan_raw), outputs=outputs, pending=pending,
        operation='Bind only existing raw TextAsset files whose complete bytes match unanimous current native-name candidate payloads, with historical installed snapshots and unchanged metadata. Source objects are read in full from the selected current APK/CDN union. Same bytes and format: retain existing files without runtime validation. No unused resources are converted; changed or ambiguous content remains outside this receipt.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode())
    print('Retained complete current raw TextAssets:', len(outputs), 'pending:', len(pending), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, required=True)
    bind(parser.parse_args().work)
