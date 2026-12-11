"""Reinstall previously used APK/Windows builtin shader text projections."""
import argparse
import json
from pathlib import Path

from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from official_apk import UnityPy
from official_engine_shader_equivalence import executable_cases
from official_source import OfficialSource
from replace_current_map_shader_sources import text_format


RECEIPT = 'assets/reference/official-map/current-engine-shader-texts-source-manifest.json'
WINDOWS = Path('D:/Tool/Unity/Editor/Data/Resources/unity default resources')


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    plans = []
    receipt = json.loads(historical(removal['head'], 'assets/reference/official-map/map13-entity-shader-bindings-source-manifest.json'))
    for shader in receipt['engine']:
        for program in shader['programs']:
            for role in ('apk', 'windows'):
                plans.append(dict(shader_name=shader['original']['name'], role=role,
                    key=(program['subshader'], program['pass_index'], tuple(sorted(program['keywords']))),
                    path=program[role + '_source']['path']))
    receipt = json.loads(historical(removal['head'], 'assets/reference/official-map/map13-entity-material-shaders-source-manifest.json'))
    for shader in receipt['inputs']:
        for program in shader['programs']:
            for role, row in program['sources'].items():
                plans.append(dict(shader_name=shader['original']['name'], role=role,
                    key=(program['subshader'], program['pass_index'], tuple(sorted(program['keywords']))), path=row['path']))
    # Current-covered files were already preserved during removal; only replace
    # the existing obsolete files selected by that immutable original scope.
    plans = [r for r in plans if r['path'] in deleted and deleted[r['path']]['kind'] == 'obsolete_payload'
        and not (ROOT / r['path']).exists()]
    assert len(plans) == len({r['path'] for r in plans})
    inputs, staged, outputs = {WINDOWS.as_posix(): sha(WINDOWS.read_bytes())}, {}, []
    native_windows = UnityPy.load(str(WINDOWS))
    windows_objects = {obj.read().m_ParsedForm.m_Name: obj for obj in native_windows.objects if obj.type.name == 'Shader'}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        inputs[union['path']] = sha((ROOT / union['path']).read_bytes())
        loaded = apk.load_builtin('assets/bin/Data/unity default resources')
        files = [loaded] if hasattr(loaded, 'objects') else [f for f in loaded.files.values() if hasattr(f, 'objects')]
        apk_objects = {obj.read().m_ParsedForm.m_Name: obj for file in files for obj in file.objects.values() if obj.type.name == 'Shader'}
        cache = {}
        for plan in plans:
            path = plan['path']
            assert not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != deleted[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == deleted[path]['sha256']
            role, name = plan['role'], plan['shader_name']
            obj = (apk_objects if role == 'apk' else windows_objects)[name]
            if (role, name) not in cache:
                cache[role, name] = executable_cases(obj.read())
            program = cache[role, name][plan['key']]
            payload = program['source'].encode('utf-8')
            assert text_format(old)[0] and text_format(old) == text_format(payload), path
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            origin = apk.provenance(obj) if role == 'apk' else dict(path=WINDOWS.as_posix(),
                sha256=inputs[WINDOWS.as_posix()], path_id=str(obj.path_id), unity_version=obj.assets_file.unity_version)
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta), shader=name, role=role,
                source=origin, object_sha256=sha(obj.get_raw_data()), subshader=plan['key'][0], pass_index=plan['key'][1],
                keywords=list(plan['key'][2]), program_index=program['index'],
                format='Same GLSL version and combined vertex/fragment text sections; direct replacement'))
    assert len(outputs) == 29
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        operation='Reinstall only the twenty-nine existing obsolete builtin shader source texts from the latest configured APK and the current installed Unity Windows engine counterpart. Match shader name, subshader, pass and keywords; preserve paths, GUIDs and text format. Runtime shader bindings and state projections are separate resources'))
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
    args = parser.parse_args()
    if args.action == 'stage':
        stage(args.work.resolve(), args.removal_plan.resolve())
    else:
        install(args.work.resolve())
