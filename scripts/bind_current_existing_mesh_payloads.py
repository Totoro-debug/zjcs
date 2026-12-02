"""Bind unchanged, self-contained installed Mesh payloads to current native fields."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT, canonical_bundle_name
from official_source import OfficialSource
from refresh_current_weapon_meshes import documents, same_native_fields


RECEIPT = 'assets/reference/current-existing-mesh-payloads-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def self_contained(value):
    if isinstance(value, dict):
        if 'm_FileID' in value and 'm_PathID' in value:
            assert int(value['m_FileID']) == int(value['m_PathID']) == 0, 'Mesh object reference'
        for key, child in value.items():
            if key in ('m_StreamData', 'm_StreamingInfo'):
                assert int(child.get('size', 0)) == 0 and not child.get('path'), 'External Mesh stream'
            self_contained(child)
    elif isinstance(value, list):
        for child in value:
            self_contained(child)


def normalize_empty_buffers(native, exported, path=()):
    """Accept Unity YAML null only for a proven zero-length native buffer."""
    allowed = path in (('m_BoneNameHashes',), ('m_BakedConvexCollisionMesh',),
        ('m_BakedTriangleCollisionMesh',), ('m_VariableBoneCountWeights', 'm_Data'))
    allowed = allowed or (len(path) == 3 and path[0] == 'm_CompressedMesh' and path[-1] == 'm_Data')
    if allowed and isinstance(native, (list, bytes, bytearray)) and not native and exported == 'null':
        return [] if isinstance(native, list) else ''
    if isinstance(native, dict) and isinstance(exported, dict):
        return {key: normalize_empty_buffers(native[key], value, path + (key,)) if key in native else value
            for key, value in exported.items()}
    if isinstance(native, list) and isinstance(exported, list):
        return [normalize_empty_buffers(n, e, path) for n, e in zip(native, exported)] if len(native) == len(exported) else exported
    return exported


def bind(selection, receipt=RECEIPT):
    source = OfficialSource()
    target = (ROOT / receipt).resolve()
    assert target.is_relative_to((ROOT / 'assets/reference').resolve()) and target.name.endswith('-source-manifest.json')
    assert not target.exists(), target
    rows = json.loads(selection.read_bytes())
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {name: sha((ROOT / name).read_bytes()) for name in (
        'scripts/refresh_current_weapon_meshes.py', 'scripts/current_native_apk.py',
        'scripts/official_apk.py', 'scripts/official_source.py')}
    outputs = []
    seen = set()
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for ordinal, row in enumerate(rows, 1):
            name = row['path']
            assert name.startswith('unity/Assets/') and name.endswith('.asset')
            path = (ROOT / name).resolve()
            assert path.is_relative_to((ROOT / 'unity/Assets').resolve())
            assert name not in seen and name not in dirty and name + '.meta' not in dirty, name
            seen.add(name)
            raw, meta = path.read_bytes(), Path(str(path) + '.meta').read_bytes()
            assert not re.search(rb'guid: [a-f0-9]{32}', raw), ('External exported reference', name)
            graph = documents(raw)
            assert len(graph) == 1
            document = next(iter(graph.values()))
            assert document['__class__'] == 43
            historical = []
            for previous in row['historical']:
                receipt = previous['receipt']
                receipt_raw = (ROOT / receipt).read_bytes()
                values = json.loads(receipt_raw)[previous['section']]
                digest = values.get(name) if isinstance(values, dict) else next(r['sha256'] for r in values if r.get('path') == name)
                assert digest == previous['sha256']
                assert digest in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), name
                inputs[receipt] = sha(receipt_raw)
                historical.append(previous)
            assert historical, name
            # Equal content is the binding here; no historical object identity or
            # consumer mapping is inferred from names or exporter suffixes.
            candidates = sorted(row['current'], key=lambda r: (r['source'].get('origin') != 'official_cdn', r['cab'], r['path_id']))
            current = candidates[0]
            bundle = canonical_bundle_name(apk.cabs[current['cab']], apk.index)
            apk.load(bundle)
            obj = apk.env.get_cab(current['cab']).objects[int(current['path_id'])]
            assert obj.type.name == 'Mesh'
            fields = obj.read_typetree(check_read=True)
            self_contained(fields)
            same_native_fields(fields, normalize_empty_buffers(fields, document['Mesh']))
            provenance = apk.provenance(obj)
            outputs.append(dict(path=name, sha256=sha(raw), meta_sha256=sha(meta),
                local_file_id=document['__id__'], historical=historical,
                current=dict(cab=current['cab'], source=provenance, object_sha256=sha(obj.get_raw_data())),
                format='Existing Unity Mesh class 43 serialization and every native field retained'))
            if ordinal % 50 == 0:
                print('Bound self-contained existing Mesh payloads:', ordinal, '/', len(rows), flush=True)
            if len(apk.loaded) > 100:
                apk.loaded.clear()
                apk.env.files.clear()
                apk.env.cabs.clear()
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
        assert sha((ROOT / (row['path'] + '.meta')).read_bytes()) == row['meta_sha256'], row['path']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/bind_current_existing_mesh_payloads.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=[dict(path=p, sha256=s) for p, s in sorted(inputs.items())], outputs=outputs,
        operation='Bind only existing, historically recorded standalone Mesh payloads whose complete native fields equal a verified current official object. Binary buffers and float32 values are compared in full; YAML null is equivalent only to a proven zero-length native bone, packed or collision buffer. External object references and streamed data are excluded. Equal content is retained with its existing local ID, GUID and bytes; no runtime validation is required. This does not certify consumer prefab identities, generated meshes, changed meshes or the incomplete global exporter. No unused assets are converted or installed.')
    assert not target.exists(), target
    target.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Recorded current existing Mesh payloads:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--selection', required=True, type=Path)
    parser.add_argument('--receipt', default=RECEIPT)
    args = parser.parse_args()
    bind(args.selection, args.receipt)
