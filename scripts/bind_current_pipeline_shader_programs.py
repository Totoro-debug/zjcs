"""Bind existing engine HLSL to unchanged current selected native programs."""
import json
from pathlib import Path
import subprocess

import attrs
from bind_current_materials import sha,pointers
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_shader_supplements import encode


def bind():
    destination=ROOT/'assets/reference/current-pipeline-shader-programs-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    source=OfficialSource();inputs={}
    def read(name):
        raw=(ROOT/name).read_bytes();inputs[name]=sha(raw);return json.loads(raw)
    native=read('assets/reference/official-map/map13-native-pipeline-source-manifest.json')
    proof=read(native['shader_proof']['path'])
    cases=read(proof['cases']['path'])
    if inputs[native['shader_proof']['path']]!=native['shader_proof']['sha256']or inputs[proof['cases']['path']]!=proof['cases']['sha256']:raise ValueError('Historical engine equivalence proof changed')
    cache=source.prepared_path/'native-conversion/all-assets/windows-shaders'
    converted=read((cache/'source-manifest.json').relative_to(ROOT).as_posix())
    inventory=cache.parent/'inventory.json'
    if converted['manifest']!=source.version or not converted['completed']or converted['unresolved']or sha(inventory.read_bytes())!=converted['inventory_sha256']:raise ValueError('Current shader conversion is incomplete')
    inputs[inventory.relative_to(ROOT).as_posix()]=sha(inventory.read_bytes())
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    outputs=[]
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        apk.load_builtin('assets/bin/Data/data.unity3d');file=apk.env.get_cab('globalgamemanagers.assets')
        for engine in native['engine_shaders']:
            path=engine['path']
            if not path.endswith(('OriginalBokehDepthOfField.shader','OriginalFinalPost.shader')):continue
            if path in dirty or path+'.meta'in dirty:raise ValueError('Concurrent engine shader change')
            raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if sha(raw)!=engine['sha256']:raise ValueError('Installed selected engine shader changed')
            old,=[r for r in cases['shaders']if r['path_id']==engine['path_id']]
            verified,=[r for r in proof['shaders']if r['path_id']==engine['path_id']]
            if not verified['executable_equivalent']or sha((ROOT/old['baseline_path']).read_bytes())!=old['baseline_sha256']or verified['baseline_sha256']!=old['baseline_sha256']:raise ValueError('Historical HLSL baseline identity changed')
            inputs[old['baseline_path']]=old['baseline_sha256']
            current,=[r for r in converted['shaders']if r['source']['input']=='inputs/data.unity3d'and r['source']['cab']==file.name and r['source']['path_id']==str(engine['path_id'])]
            obj=file.objects[engine['path_id']];shader=obj.read();si=engine['original_subshader_index']
            if obj.type.name!='Shader'or sha(obj.get_raw_data())!=current['source']['object_sha256']or shader.m_ParsedForm.m_Name!=old['name']:raise ValueError('Current builtin shader identity changed')
            if list(pointers(obj.read_typetree(check_read=True))):raise ValueError('Bind engine shader dependencies separately')
            if sha(encode(attrs.asdict(shader.m_ParsedForm.m_PropInfo)))!=verified['properties_sha256']:raise ValueError('Current engine shader properties changed')
            states=[]
            for pi,pass_ in enumerate(shader.m_ParsedForm.m_SubShaders[si].m_Passes):
                state=attrs.asdict(pass_.m_State);state.pop('gpuProgramID')
                states.append(dict(subshader_index=si,pass_index=pi,state_sha256=sha(encode(state))))
            if states!=[r for r in verified['pass_states']if r['subshader_index']==si]:raise ValueError('Current selected pass render state changed')
            before={(r['pass_index'],tuple(r['keywords'])):r for r in old['cases']if r['subshader_index']==si}
            after={(r['pass_index'],tuple(r['keywords'])):r for r in current['programs']if r['subshader']==si}
            if before.keys()!=after.keys():raise ValueError('Selected engine program domain changed')
            for key,row in before.items():
                actual=after[key]
                if row['sha256']!=actual['sha256']or sha((ROOT/row['path']).read_bytes())!=row['sha256']or sha((cache/actual['path']).read_bytes())!=actual['sha256']:raise ValueError('Selected current native GPU program changed')
                for stage,field in [('Vertex','vertex_sha256'),('Fragment','fragment_sha256')]:
                    result,=[r for r in proof['executable_stages']if r['path_id']==old['path_id']and r['subshader_index']==si and r['pass_index']==row['pass_index']and r['index']==row['index']and r['stage']==stage]
                    if not result['success']or result['expected_sha256']!=row[field]or result['actual_sha256']!=row[field]or result['keywords']!=row['keywords']:raise ValueError('Historical HLSL executable proof changed')
            outputs.append(dict(path=path,type='Shader',sha256=sha(raw),meta_sha256=sha(meta),source=apk.provenance(obj),cab=file.name,
                original_sha256=current['source']['object_sha256'],name=old['name'],original_subshader_index=si,
                selected_programs=[dict(pass_index=k[0],keywords=list(k[1]),sha256=r['sha256'])for k,r in after.items()],
                pass_states=states,baseline_path=old['baseline_path'],baseline_sha256=old['baseline_sha256'],
                operation='Retain existing native Windows HLSL: every selected current original GLES program, property and pass state equals its recorded engine-source equivalence proof. Additional unused subshader programs are outside this existing resource scope.'))
        inputs[apk.native_union_identity['path']]=apk.native_union_identity['sha256']
    if len(outputs)!=2:raise ValueError('Selected engine shader scope changed')
    for name,digest in inputs.items():
        if sha((ROOT/name).read_bytes())!=digest:raise ValueError('Engine binding input changed')
    destination.write_bytes(encode(dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,
        inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes())),
        outputs=outputs,operation='Bind only the already used engine post-processing shader selections to exact current original programs and unchanged render states. Keep existing files, metadata, Windows platform branches and loading bindings; no unused resource conversion or runtime validation.')))
    print('Bound unchanged selected engine shaders:',len(outputs),flush=True)


if __name__=='__main__':bind()
