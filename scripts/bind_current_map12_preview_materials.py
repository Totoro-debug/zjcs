"""Bind the three existing generated lift-preview materials to current inputs."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml

from UnityPy.classes.PPtr import PPtr

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from refresh_current_material_property_maps import original_material, material_format
from prepare_unity_profession_reward_sprites import Dumper


HISTORY = 'assets/reference/official-map/map12-building-preview-source-manifest.json'
SHADERS = 'assets/reference/current-ui-shader-catalogs-source-manifest.json'
RECEIPT = 'assets/reference/official-map/current-map12-preview-materials-source-manifest.json'
PREVIEW = 'unity/Assets/Official/World/Map/12/Source/BuildingPreview/preview.json'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def bind():
    source = OfficialSource()
    assert not (ROOT / RECEIPT).exists()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    inputs = {}

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        inputs[path] = sha(raw)
        return raw

    old = json.loads(read(HISTORY))
    preview_raw = read(PREVIEW)
    expected = next(r['sha256'] for r in old['outputs'] if r['path'] == PREVIEW)
    assert expected in (sha(preview_raw), sha(preview_raw.replace(b'\r\n', b'\n')))
    preview = json.loads(preview_raw)
    models = preview['models']
    shader_path = 'unity/Assets/Game/Runtime/Offline/World/Map12/BuildingPreview.shader'
    shader, = [r for r in json.loads(read(SHADERS))['outputs'] if r['path'] == shader_path]
    assert sha(read(shader_path)) == shader['sha256']
    shader_meta = read(shader_path + '.meta')
    assert sha(shader_meta) == shader['meta_sha256']
    shader_guid = re.search(rb'(?m)^guid: ([a-f0-9]{32})', shader_meta)[1].decode()
    installed = {r['path']: r['sha256'] for r in old['nativeBindings']}
    rows = [r for r in old['inputs'] if r.get('object_sha256') == 'cf51da2b35b9e3be98a079d9ddccbf764db2d7831fa613645113fad431dbc216']
    assert len(rows) == 3 and len({(r['source']['bundle'], r['source']['path_id']) for r in rows}) == 1
    outputs, replacements = [], []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        native_source = rows[0]['source']
        apk.load(native_source['bundle'])
        obj, = [o for o in apk.objects(native_source['bundle']) if str(o.path_id) == native_source['path_id']]
        assert obj.type.name == 'Material' and sha(obj.get_raw_data()) == rows[0]['object_sha256']
        value = obj.read_typetree(check_read=True)
        target = PPtr(**value['m_Shader'], assetsfile=obj.assets_file).deref()
        actual_shader = apk.provenance(target)
        assert actual_shader['bundle'] == shader['source']['bundle'] and actual_shader['path_id'] == shader['source']['path_id']
        assert actual_shader['manifest'] == source.version
        for model in models:
            original = model['material']
            # The historical converter read the legacy keyword string and
            # dropped the newer valid/invalid arrays despite identical inputs.
            assert original['keywords'] == []
            assert {r['name']: r['value'] for r in original['floats']} == dict(value['m_SavedProperties']['m_Floats'])
            assert {r['name']: {k: r[k] for k in ('r', 'g', 'b', 'a')} for r in original['colors']} == dict(value['m_SavedProperties']['m_Colors'])
            path = 'unity/Assets/Official/World/Map/12/BuildingPreview/' + model['name'] + '.mat'
            raw, meta = read(path), read(path + '.meta')
            for name, payload in ((path, raw), (path + '.meta', meta)):
                assert installed[name] in (sha(payload), sha(payload.replace(b'\r\n', b'\n'))), name
            material = original_material(raw)
            assert material['m_Shader'] == dict(fileID=4800000, guid=shader_guid, type=3)
            assert material['m_ValidKeywords'] == original['keywords'] and not material['m_InvalidKeywords']
            for key, source_values in (('m_Floats', dict(value['m_SavedProperties']['m_Floats'])), ('m_Colors', dict(value['m_SavedProperties']['m_Colors']))):
                for row in material['m_SavedProperties'][key]:
                    for name, content in row.items():
                        assert content == source_values[name], (path, name)
            material['m_ValidKeywords'] = value['m_ValidKeywords']
            material['m_InvalidKeywords'] = value['m_InvalidKeywords']
            body = yaml.dump(dict(Material=material), Dumper=Dumper, allow_unicode=True, sort_keys=False, width=1000000)
            payload = ('%YAML 1.1\n%TAG !u! tag:unity3d.com,2011:\n--- !u!21 &2100000\n' + body).encode()
            if b'\r\n' in raw:
                payload = payload.replace(b'\n', b'\r\n')
            assert material_format(raw) == material_format(payload)
            original['keywords'] = value['m_ValidKeywords'] + value['m_InvalidKeywords']
            replacements.append((path, payload))
            inputs.pop(path)
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(payload), meta_sha256=sha(meta), source=apk.provenance(obj),
                cab=obj.assets_file.name, object_sha256=sha(obj.get_raw_data()), historical_receipt=HISTORY,
                shader=dict(path=shader_path, source=actual_shader, receipt=SHADERS),
                format='Existing generated Material version 8, property arrays and metadata retained'))
        inputs[apk.native_union_identity['path']] = apk.native_union_identity['sha256']
    preview_payload = (json.dumps(preview, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    if b'\r\n' in preview_raw:
        preview_payload = preview_payload.replace(b'\n', b'\r\n')
    replacements.append((PREVIEW, preview_payload))
    inputs.pop(PREVIEW)
    outputs.append(dict(path=PREVIEW, previous_sha256=sha(preview_raw), sha256=sha(preview_payload),
        meta_sha256=sha(read(PREVIEW + '.meta')), changed_fields=['models/*/material/keywords']))
    for name in ('scripts/bind_current_map12_preview_materials.py', 'scripts/prepare_unity_map12_building_preview.py',
                 'unity/Assets/Game/Editor/OfficialMap12BuildingPreviewTools.cs'):
        read(name)
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        operation='Update only the three existing generated lift-preview Materials and their keyword configuration. The complete original native Material is byte-identical in the current source, but the historical generator dropped its valid/invalid keyword arrays by reading a legacy empty string. Restore both native keyword arrays and persist their combined generation input. Supported numeric properties and actual current Shader reference agree; preserve GUIDs, metadata, Material format and all other preview configuration. This does not certify the texture, geometry, dialog prefab or preview configuration version. No new resources or same-format runtime validation.')
    for path, payload in replacements:
        (ROOT / path).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current generated preview materials:', len(outputs), flush=True)


if __name__ == '__main__':
    bind()
