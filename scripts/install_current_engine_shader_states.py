"""Reinstall two existing builtin shader state JSON projections."""
import argparse
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path

from current_native_apk import CurrentNativeApk
from install_current_map13_flag_data import clean_yaml
from install_current_map_scene_tiles import ROOT, encode, historical, install, sha
from install_current_engine_shader_texts import WINDOWS
from official_apk import UnityPy
from official_engine_shader_equivalence import project_original
from official_source import OfficialSource
from refresh_current_minimap_resource_configuration import layout


RECEIPT = 'assets/reference/official-map/current-engine-shader-states-source-manifest.json'


def stage(work, removal_path):
    assert work.parent == (ROOT / 'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    removal = json.loads(removal_path.read_bytes())
    assert removal['manifest'] == source.version
    deleted = {r['path']: r for r in removal['removal']}
    inputs, staged, outputs = {WINDOWS.as_posix(): sha(WINDOWS.read_bytes())}, {}, []
    windows = {o.read().m_ParsedForm.m_Name: o for o in UnityPy.load(str(WINDOWS)).objects if o.type.name == 'Shader'}
    with CurrentNativeApk(source.prepared_path / 'native-conversion', source.version) as apk:
        union = apk.native_union_identity
        inputs[union['path']] = sha((ROOT / union['path']).read_bytes())
        loaded = apk.load_builtin('assets/bin/Data/unity default resources')
        files = [loaded] if hasattr(loaded, 'objects') else [f for f in loaded.files.values() if hasattr(f, 'objects')]
        objects = {o.read().m_ParsedForm.m_Name: o for file in files for o in file.objects.values() if o.type.name == 'Shader'}
        for identity, name in [(10101, 'GUI/Text Shader'), (10755, 'Hidden/FrameDebuggerRenderTargetDisplay')]:
            path = f'unity/Assets/Official/World/Map/13/Source/EntityMaterialShaders/{identity}-state.json'
            assert deleted[path]['kind'] == 'obsolete_payload'
            assert not (ROOT / path).exists() and not (ROOT / (path + '.meta')).exists()
            old = historical(removal['head'], path)
            if sha(old) != deleted[path]['sha256']:
                old = old.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            assert sha(old) == deleted[path]['sha256']
            previous = json.loads(old)
            original = objects[name].read_typetree()['m_ParsedForm']
            counterpart = windows[name].read_typetree()['m_ParsedForm']
            adjusted = deepcopy(counterpart)
            adaptations = []
            if identity == 10101:
                before = original['m_SubShaders'][0]['m_Passes'][0]['m_NameIndices']
                after = adjusted['m_SubShaders'][0]['m_Passes'][0]['m_NameIndices']
                assert before == [] and after == [('_MainTex', 0)]
                adjusted['m_SubShaders'][0]['m_Passes'][0]['m_NameIndices'] = []
                adaptations.append(dict(field='m_SubShaders[0].m_Passes[0].m_NameIndices', original=[], windows=[['_MainTex', 0]],
                    meaning='Windows backend texture-name index; same _MainTex property, sampler and program use'))
            projection = project_original(original, adjusted)
            value = dict(original=original, windows=counterpart, checked_projection=projection,
                backend_metadata_adaptations=adaptations)
            payload = encode(value)
            before, after = defaultdict(set), defaultdict(set)
            layout(previous, before)
            layout(json.loads(payload), after)
            assert before == after, ('Shader state JSON format changed', path)
            meta = clean_yaml(historical(removal['head'], path + '.meta'))
            staged[path], staged[path + '.meta'] = payload, meta
            outputs.append(dict(path=path, sha256=sha(payload), meta_sha256=sha(meta),
                source=apk.provenance(objects[name]), object_sha256=sha(objects[name].get_raw_data()),
                counterpart=dict(path=WINDOWS.as_posix(), sha256=inputs[WINDOWS.as_posix()],
                    path_id=str(windows[name].path_id), object_sha256=sha(windows[name].get_raw_data())),
                format='Same original/Windows state JSON field and type layout; direct replacement'))
    staged[RECEIPT] = encode(dict(manifest=source.version, apk_sha256=source.apk_sha256, native_inputs=union,
        inputs=[dict(path=p, sha256=h) for p, h in sorted(inputs.items())], outputs=outputs,
        operation='Rebuild only the two existing engine material shader state JSONs from the latest APK builtin objects and current Unity Windows counterparts; preserve original projection layout and the established Windows-only texture-name index normalization. Runtime shaders and materials are independent resources'))
    for path, raw in staged.items():
        target = work / 'staged' / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    (work / 'install-plan.json').write_bytes(encode(dict(inputs=inputs, outputs={p: sha(raw) for p, raw in staged.items()})))
    print(json.dumps(dict(states=len(outputs), work=str(work))))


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
