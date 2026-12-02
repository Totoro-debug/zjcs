"""Bind the existing minimap Material and its unchanged official built-in Shader mapping."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import UnityPy
from UnityPy.classes.PPtr import PPtr

from bind_current_material_fields import compare
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_existing_sprites import pointer
from refresh_current_material_property_maps import normalized_material, normalize_values


MATERIAL = 'unity/Assets/Official/World/Map/13/NativeMiniMapNonMaskable/Materials/Minimap/MiniMapRenderTexture.mat'
HISTORICAL = 'assets/reference/official-map/mainline-current-minimap-renderer-source-manifest.json'
RECEIPT = 'assets/reference/current-minimap-material-source-manifest.json'
BUILTIN = dict(fileID=10750, guid='0000000000000000f000000000000000', type=0)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind(work, unity_builtins):
    source = OfficialSource()
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, docs = {}, {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    raw, meta = read(MATERIAL), read(MATERIAL + '.meta')
    history = next(r for r in json.loads((work / 'existing-material-history-selection.json').read_bytes())['selected'] if r['path'] == MATERIAL)
    assert sha(raw) == history['previous_sha256'] and sha(meta) == history['meta_sha256']
    for previous in history['historical']:
        if previous['receipt'] not in docs:
            docs[previous['receipt']] = json.loads(read(previous['receipt']))
        digest = pointer(docs[previous['receipt']], previous['pointer'])
        assert digest == previous['sha256'] and digest in (sha(raw), sha(raw.replace(b'\r\n', b'\n')))
    old = json.loads(read(HISTORICAL))['builtin_references'][BUILTIN['guid'] + ':' + str(BUILTIN['fileID'])]
    assert old['native'] == BUILTIN and old['type'] == 'Shader'
    choice = next(r for r in json.loads((work / 'pending-material-rebinding-selection.json').read_bytes()) if r['path'] == MATERIAL)
    assert len(choice['candidates']) == 1
    current = choice['candidates'][0]['current']
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        apk.load(current['source']['bundle'])
        obj = apk.env.get_cab(current['cab'].lower()).objects[int(current['path_id'])]
        assert obj.type.name == 'Material' and sha(obj.get_raw_data()) == current['object_sha256']
        fields = obj.read_typetree(check_read=True)
        shader = PPtr(**fields['m_Shader'], assetsfile=obj.assets_file).deref()
        origin = apk.provenance(shader)
        assert shader.type.name == 'Shader' and sha(shader.get_raw_data()) == old['original_sha256']
        assert (origin['bundle'], origin['path_id']) == (old['source']['bundle'], old['source']['path_id'])
        name = shader.read().m_ParsedForm.m_Name
        builtin_raw = read(unity_builtins.resolve().as_posix())
        env = UnityPy.load(builtin_raw)
        engine, = [o for o in env.objects if o.path_id == BUILTIN['fileID']]
        assert engine.type.name == 'Shader' and engine.read().m_ParsedForm.m_Name == name == 'Unlit/Transparent'
        installed = normalized_material(raw)
        assert installed['m_Shader'] == BUILTIN
        references = []
        compare(fields, normalize_values(fields, installed), obj, apk, {BUILTIN['guid']: dict(source=origin)}, references, 'Material')
        assert len(references) == 1 and references[0]['field'] == 'Material/m_Shader'
        output = dict(path=MATERIAL, sha256=sha(raw), meta_sha256=sha(meta), source=apk.provenance(obj),
            object_sha256=sha(obj.get_raw_data()), cab=obj.assets_file.name, historical=history['historical'],
            shader=dict(source=origin, object_sha256=sha(shader.get_raw_data()), pointer=BUILTIN,
                name=name, historical_receipt=HISTORICAL, historical_binding=old,
                unity_builtin_path=unity_builtins.resolve().as_posix(), unity_builtin_object_sha256=sha(engine.get_raw_data())),
            format='Original Material v8 and builtin Shader pointer retained; complete current fields and Float32 values agree')
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    for path in ('scripts/bind_current_minimap_material.py', 'scripts/bind_current_material_fields.py',
                 'scripts/bind_current_weapon_materials.py', 'scripts/refresh_current_material_property_maps.py'):
        read(path)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=[output],
        operation='Retain the existing minimap Material after complete current native field, Float32 and null-reference comparison. Its official Shader object is byte-identical to the historically recorded builtin mapping; verify the installed Unity builtin object ID and parsed Shader name. Preserve builtin pointer, original bytes, GUID and serialization format. No new Shader or same-format runtime validation.')
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current minimap Material and unchanged builtin Shader mapping', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--unity-builtins', required=True, type=Path)
    args = parser.parse_args()
    bind(args.work, args.unity_builtins)
