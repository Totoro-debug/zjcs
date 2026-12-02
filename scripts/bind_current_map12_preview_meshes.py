"""Bind existing lift-preview setup meshes to unchanged current official inputs."""
from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource


HISTORICAL = 'assets/reference/official-map/map12-building-preview-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map12-preview-meshes-source-manifest.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    source = OfficialSource()
    target = ROOT / RECEIPT
    assert not target.exists(), target
    previous_raw = (ROOT / HISTORICAL).read_bytes()
    previous = json.loads(previous_raw)
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    assert HISTORICAL not in dirty
    inputs = {HISTORICAL: sha(previous_raw)}
    bundles = {}
    originals = []
    cache = source.prepared_path / 'native-conversion'
    with CurrentNativeApk(cache, source.version) as apk:
        inventory = json.loads((cache / 'source-manifest.json').read_bytes())
        available = {r['name']: r for r in inventory['inputs'] if r.get('package') == 'DefaultPackage'}
        for part in (1, 2, 3):
            name = f'defaultpackage_assets_appearanceassets_map_map_shengjiangti_b_{part}.bundle'
            rows = [r for r in previous['inputs'] if r.get('source', {}).get('bundle') == name]
            assert len(rows) == 5, (part, len(rows))
            current = available[name]
            for row in rows:
                old = row['source']
                assert current['hash'] == old['bundle_hash']
                assert current['raw_sha256'] == old.get('bundle_sha256', old.get('raw_sha256'))
            apk.load(name)
            objects = {obj.path_id: obj for obj in apk.objects(name)}
            for row in rows:
                obj = objects[int(row['source']['path_id'])]
                provenance = apk.provenance(obj)
                assert provenance.get('bundle_sha256', provenance.get('raw_sha256')) == current['raw_sha256']
                expected = row.get('object_sha256')
                if expected is not None:
                    assert sha(obj.get_raw_data()) == expected
                else:
                    assert obj.type.name == 'TextAsset'
                    raw = obj.read().m_Script.encode('utf-8', 'surrogateescape')
                    assert sha(raw) == row['raw_sha256']
                originals.append(dict(part=part, type=obj.type.name, source=provenance,
                    object_sha256=sha(obj.get_raw_data()), original_record=row))
            bundles[name] = dict(part=part, raw_sha256=current['raw_sha256'], bundle_hash=current['hash'])
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    # The historical installation receipt binds the generated Mesh files to the
    # complete preview model inputs; only Mesh outputs are certified here.
    preview_path = 'unity/Assets/Official/World/Map/12/Source/BuildingPreview/preview.json'
    preview = next(r for r in previous['outputs'] if r['path'] == preview_path)
    preview_raw = (ROOT / preview_path).read_bytes()
    assert preview_path not in dirty and preview['sha256'] in (sha(preview_raw), sha(preview_raw.replace(b'\r\n', b'\n')))
    inputs[preview_path] = sha(preview_raw)
    installed = {r['path']: r['sha256'] for r in previous['nativeBindings']}
    outputs = []
    for part in (1, 2, 3):
        name = f'unity/Assets/Official/World/Map/12/BuildingPreview/Part{part}.mesh.asset'
        assert name not in dirty and name + '.meta' not in dirty
        raw, meta = (ROOT / name).read_bytes(), (ROOT / (name + '.meta')).read_bytes()
        assert installed[name] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))), name
        assert installed[name + '.meta'] in (sha(meta), sha(meta.replace(b'\r\n', b'\n'))), name
        outputs.append(dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), part=part,
            format='Historical generated setup Mesh and metadata bytes retained'))
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, name
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256,
        generator=dict(path='scripts/bind_current_map12_preview_meshes.py', sha256=sha(Path(__file__).read_bytes())),
        inputs=[dict(path=p, sha256=s) for p, s in sorted(inputs.items())], bundles=bundles,
        original_objects=originals, outputs=outputs,
        operation='The three current official lift-model bundles are byte-identical to the historical generation inputs, including each skeleton-data configuration, complete binary skeleton, atlas asset, atlas text and material. Existing preview input and generated Mesh files still match their historical receipts. Retain Mesh bytes, format and metadata without regeneration or runtime validation. This does not certify the changed dialog prefab, textures, shader, preview JSON version or runtime behavior. No new or unused resources are converted.')
    assert not target.exists(), target
    target.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound existing current Map12 preview Mesh payloads:', len(outputs), flush=True)


if __name__ == '__main__':
    bind()
