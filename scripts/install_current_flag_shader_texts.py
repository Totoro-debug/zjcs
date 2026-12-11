"""Reinstall only existing flag GLSL texts from current cached shader programs."""
import argparse
import json
from pathlib import Path

from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_source import OfficialSource
from official_platform_shader_programs import gles3_programs
from replace_current_map_shader_sources import program_key, text_format


RECEIPT = 'assets/reference/official-map/current-flag-shader-texts-source-manifest.json'
LIGHT_RECEIPT = 'assets/reference/official-map/current-lightshape-shader-texts-source-manifest.json'


def stage_builtin(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / LIGHT_RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    history = json.loads(historical(removal['head'], 'assets/reference/official-map/map13-light-shader-source-manifest.json'))
    inputs, staged, outputs = {}, {}, []
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        inputs[union['path']] = sha((ROOT / union['path']).read_bytes())
        loaded = apk.load_builtin('assets/bin/Data/data.unity3d')
        obj, = [o for asset in loaded.files.values() if hasattr(asset, 'objects') for o in asset.objects.values()
            if o.type.name == 'Shader' and o.read().m_ParsedForm.m_Name == 'Hidden/Light2D-Shape']
        shader = obj.read()
        assert len(shader.m_ParsedForm.m_SubShaders) == len(shader.m_ParsedForm.m_SubShaders[0].m_Passes) == 1
        programs = gles3_programs(shader, with_keywords=True)
        for previous in history['programs']:
            path = previous['path']
            assert deleted[path]['kind'] == 'obsolete_payload'
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != deleted[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == deleted[path]['sha256']
            program, = [p for p in programs if sorted(p['keywords']) == sorted(previous['keywords'])]
            payload = program['source'].encode('utf-8')
            assert text_format(old)[0] and text_format(old) == text_format(payload)
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                subshader=0, pass_index=0, keywords=program['keywords'], index=program['index'],
                shader_source=apk.provenance(obj), shader_object_sha256=sha(obj.get_raw_data()),
                format='Same GLSL version and vertex/fragment text sections; direct replacement'))
        assert len(outputs) == 32
        staged[LIGHT_RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
            inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
            operation='Reinstall only the thirty-two existing LightShape GLSL source texts from the latest configured APK builtin shader; match its single native pass and original keyword choices, preserve text format and asset GUIDs. Runtime Windows shaders remain independently maintained'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(texts=len(outputs), work=str(work))))


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    history = json.loads(historical(removal['head'], 'assets/reference/official-map/map13-native-flags-source-manifest.json'))['shader']
    inputs, staged, outputs = {}, {}, []

    def read(path):
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw), path
        inputs[path] = sha(raw)
        return raw

    cache = source.prepared_path / 'native-conversion/all-assets/windows-shaders'
    converted_raw = read((cache / 'source-manifest.json').relative_to(ROOT).as_posix())
    converted = json.loads(converted_raw)
    inventory_raw = read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())
    inventory = json.loads(inventory_raw)
    union_raw = read((cache.parent.parent / 'source-manifest.json').relative_to(ROOT).as_posix())
    union = json.loads(union_raw)
    assert converted['manifest'] == inventory['manifest'] == union['manifest'] == source.version
    assert union['apk_sha256'] == source.apk_sha256
    assert converted['completed'] and not converted['unresolved'] and inventory['completed']
    assert converted['inventory_sha256'] == sha(inventory_raw) and inventory['input_manifest_sha256'] == sha(union_raw)
    native, = [r for r in converted['shaders'] if r['source']['input'] == 'inputs/DefaultPackage/defaultpackage_unityshaders.bundle'
        and r['source']['path_id'] == history['source']['path_id']]
    assert native['source']['subshaders'] == 1 and native['source']['passes'] == 2
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        assert apk.native_union_identity['sha256'] == sha(union_raw)
        obj, = [o for o in apk.objects('defaultpackage_unityshaders.bundle') if str(o.path_id) == native['source']['path_id']]
        assert obj.type.name == 'Shader' and sha(obj.get_raw_data()) == native['source']['object_sha256']
        assert obj.read().m_ParsedForm.m_Name == native['source']['name']
        current_source = apk.provenance(obj)
        for previous in history['programs']:
            path = previous['path']
            assert deleted[path]['kind'] == 'obsolete_payload'
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != deleted[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == deleted[path]['sha256']
            program, = [r for r in native['programs'] if program_key(r) == program_key(previous)]
            payload = read((cache / program['path']).relative_to(ROOT).as_posix())
            assert sha(payload) == program['sha256']
            assert text_format(old)[0] and text_format(old) == text_format(payload)
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                subshader=program.get('subshader', 0), pass_index=program['pass_index'], keywords=program['keywords'],
                shader_source=current_source, shader_object_sha256=sha(obj.get_raw_data()),
                cached_source=dict(path=(cache / program['path']).relative_to(ROOT).as_posix(), sha256=program['sha256']),
                format='Same GLSL version and vertex/fragment text sections; direct replacement'))
    assert len(outputs) == 18
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        operation='Reinstall only the eighteen previously used flag GLSL source texts by current native shader identity, subshader, pass and keyword selection. Preserve original asset paths and GUIDs; runtime Windows shader assets retain their own source records'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(texts=len(outputs), work=str(work))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('stage', 'install'))
    parser.add_argument('--work', type=Path, required=True)
    parser.add_argument('--removal-plan', type=Path)
    parser.add_argument('--builtin-lightshape', action='store_true')
    args = parser.parse_args()
    if args.action == 'stage':
        (stage_builtin if args.builtin_lightshape else stage)(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
