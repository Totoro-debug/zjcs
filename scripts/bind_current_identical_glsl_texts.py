"""Bind existing archived GLSL text whose complete contents occur in current shaders."""
import argparse
from copy import copy
import json
from pathlib import Path
import subprocess

from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from current_shader_programs import programs as original_programs
from official_platform_shader_programs import platform_shader
from official_source import OfficialSource
from refresh_current_battle_bgm_assets import encode, sha
from refresh_current_material_property_maps import pointer


RECEIPT = 'assets/reference/current-existing-identical-glsl-texts-source-manifest.json'


def bind(work):
    assert work.resolve().is_relative_to((ROOT / 'output/validation').resolve())
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    cache = source.prepared_path / 'native-conversion/all-assets/windows-shaders'
    inputs, outputs, objects = {}, [], {}
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z']).decode().split('\0'))

    def read(path):
        assert path not in dirty, path
        raw = (ROOT / path).read_bytes()
        assert path not in inputs or inputs[path] == sha(raw)
        inputs[path] = sha(raw)
        return raw

    converted = json.loads(read((cache / 'source-manifest.json').relative_to(ROOT).as_posix()))
    inventory_raw = read((cache.parent / 'inventory.json').relative_to(ROOT).as_posix())
    union_raw = read((cache.parent.parent / 'source-manifest.json').relative_to(ROOT).as_posix())
    inventory, union = json.loads(inventory_raw), json.loads(union_raw)
    assert converted['manifest'] == inventory['manifest'] == union['manifest'] == source.version
    assert converted['completed'] and not converted['unresolved'] and inventory['completed']
    assert converted['inventory_sha256'] == sha(inventory_raw)
    assert inventory['input_manifest_sha256'] == sha(union_raw) and union['apk_sha256'] == source.apk_sha256
    current = {}
    for shader in converted['shaders']:
        if shader['source']['input'] not in ('inputs/DefaultPackage/defaultpackage_unityshaders.bundle',
                'inputs/unity default resources'):
            continue
        for program in shader['programs']:
            current.setdefault(program['sha256'], []).append((shader, program))
    selection = json.loads((work / 'whole-repository-old-resource-selection.json').read_bytes())
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        for row in selection['remaining']:
            path = row['path']
            if not path.endswith('.glsl.txt') or path in dirty or path + '.meta' in dirty:
                continue
            raw = (ROOT / path).read_bytes()
            normalized = raw.replace(b'\r\n', b'\n')
            candidates = current.get(sha(normalized), [])
            if not candidates:
                continue
            historical = []
            for origin in row['historical']:
                if origin['receipt'] in dirty:
                    continue
                old = json.loads(read(origin['receipt']))
                value = pointer(old, origin['pointer'])
                digest = value['sha256'] if isinstance(value, dict) else value
                assert digest == origin['sha256']
                if digest in (sha(raw), sha(normalized)):
                    historical.append(origin)
            assert historical, path
            sources = []
            for shader, program in candidates:
                identity = shader['source']
                key = identity['cab'].lower() + ':' + str(identity['path_id'])
                if key not in objects:
                    if identity['input'] == 'inputs/unity default resources':
                        apk.load_builtin('assets/bin/Data/unity default resources')
                        obj = apk.env.get_cab(identity['cab'].lower()).objects[int(identity['path_id'])]
                    else:
                        obj, = [obj for obj in apk.objects('defaultpackage_unityshaders.bundle')
                            if str(obj.path_id) == str(identity['path_id']) and obj.assets_file.name.lower() == identity['cab'].lower()]
                    assert obj.type.name == 'Shader' and sha(obj.get_raw_data()) == identity['object_sha256']
                    data = obj.read()
                    assert data.m_ParsedForm.m_Name == identity['name']
                    objects[key] = (dict(source=apk.provenance(obj), object_sha256=sha(obj.get_raw_data()),
                        cab=obj.assets_file.name, name=identity['name']), data)
                origin, data = objects[key]
                sub = copy(data.m_ParsedForm.m_SubShaders[program['subshader']])
                sub.m_Passes = [sub.m_Passes[program['pass_index']]]
                form = copy(data.m_ParsedForm)
                form.m_SubShaders = [sub]
                selected = copy(data)
                selected.m_ParsedForm = form
                programs = original_programs(platform_shader(selected, 9, {2, 3, 4}))
                actual, = [entry for entry in programs if entry['index'] == program['index']]
                assert actual['keywords'] == program['keywords'] and actual['gpu_type'] == program['gpu_type']
                assert actual['source'].encode() == normalized
                cached = read((cache / program['path']).relative_to(ROOT).as_posix())
                assert cached == normalized and sha(cached) == program['sha256']
                sources.append(dict(origin, program=program))
            meta = read(path + '.meta')
            outputs.append(dict(path=path, previous_sha256=sha(raw), sha256=sha(raw), meta_sha256=sha(meta),
                normalized_sha256=sha(normalized), historical=historical, current_programs=sources,
                format='Existing complete UTF-8 GLSL text, line endings, path and metadata retained',
                identity='Complete content binding to every matching current DefaultPackage or latest-APK builtin program; the old filename/index is not asserted to identify a current pass or keyword variant'))
        read(apk.native_union_identity['path'])
        assert inputs[apk.native_union_identity['path']] == apk.native_union_identity['sha256']
    for path in ('scripts/bind_current_identical_glsl_texts.py', 'scripts/current_shader_programs.py',
            'scripts/official_platform_shader_programs.py', 'scripts/official_shader_programs.py',
            'scripts/current_native_apk.py', 'scripts/official_apk.py', 'scripts/refresh_current_material_property_maps.py'):
        read(path)
    assert outputs
    for path, digest in inputs.items():
        assert sha((ROOT / path).read_bytes()) == digest, path
    for row in outputs:
        assert sha((ROOT / row['path']).read_bytes()) == row['sha256'], row['path']
    result = dict(format=1, manifest=source.version, apk_sha256=source.apk_sha256, inputs=inputs, outputs=outputs,
        operation='Retain only existing archived source texts whose complete normalized bytes are independently recovered from current authenticated native Shader program tables. Verify historical installation hashes and the complete current conversion inventory. Preserve original bytes and GUIDs. This certifies text contents only; old archive filenames do not establish current shader/pass/keyword bindings, and Windows shader assets and consuming material graphs retain their own source records. Same contents and format require no runtime verification; no unused resources are converted.')
    (ROOT / RECEIPT).write_bytes(encode(result))
    print('Bound current identical complete GLSL texts:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work.resolve())
