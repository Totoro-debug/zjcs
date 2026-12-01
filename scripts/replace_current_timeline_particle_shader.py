"""Refresh only the existing timeline particle's first USE_MAINTEX pass."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import sha
from convert_current_windows_shaders import extended_body,extended_structure,render_state
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_shader_supplements import encode


def replace(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True,exist_ok=True)
    destination=ROOT/'assets/reference/current-timeline-particle-shader-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    path='unity/Assets/Game/Runtime/Presentation/Combat/Shaders/TimelineParticleMainTex.shader'
    receipt_path='assets/reference/battle-hud/timeline-particles-source-manifest.json'
    receipt_raw=(ROOT/receipt_path).read_bytes();receipt=json.loads(receipt_raw)
    raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
    if receipt['shader_conversion']!=dict(path=path,sha256=sha(raw)):raise ValueError('Existing particle shader changed')
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    if path in dirty or path+'.meta'in dirty:raise ValueError('Concurrent particle shader change')
    source=OfficialSource();cache=source.prepared_path/'native-conversion/all-assets/windows-shaders'
    cache_raw=(cache/'source-manifest.json').read_bytes();converted=json.loads(cache_raw)
    inventory=cache.parent/'inventory.json'
    if converted['manifest']!=source.version or not converted['completed']or converted['unresolved']or sha(inventory.read_bytes())!=converted['inventory_sha256']:raise ValueError('Current shader conversion incomplete')
    shader,=[r for r in converted['shaders']if r['source']['input'].startswith('inputs/DefaultPackage/')and r['source']['path_id']=='-1464726073327024352']
    program,=[r for r in shader['programs']if r['subshader']==0 and r['pass_index']==0 and r['keywords']==['USE_MAINTEX']]
    gpu=(cache/program['path']).read_bytes()
    if sha(gpu)!=program['sha256']:raise ValueError('Current selected original GPU source changed')
    old,=[r for r in receipt['outputs']if r['path'].endswith('/USE_MAINTEX-pass-0.glsl.txt')]
    if sha((ROOT/old['path']).read_bytes())!=old['sha256']or old['sha256']!=program['sha256']:raise ValueError('Existing selected GPU program no longer matches the current source')
    payload=(cache/shader['path']).read_bytes()
    if sha(payload)!=shader['sha256']:raise ValueError('Current complete shader conversion changed')
    property_text=payload.decode().split('Properties {',1)[1].split('SubShader {',1)[0].rsplit('}',1)[0]
    names=re.findall(r'^\s*(\w+)\s*\(',raw.decode().split('SubShader',1)[0],re.M)
    properties=[]
    for name in names:
        line,=[line for line in property_text.splitlines()if re.search(r'\b'+re.escape(name)+r'\s*\(',line)]
        properties.append(line)
    text=gpu.decode();vertex,vu=extended_body(text,True);fragment,fu=extended_body(text,False)
    uniforms={u if u.startswith('struct ')else u.split()[-1]:u for u in sorted(set(vu+fu),key=lambda u:(not u.startswith('struct '),u))}
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        src=shader['source'];obj,=[o for o in apk.objects(src['input'].removeprefix('inputs/DefaultPackage/'))if o.type.name=='Shader'and str(o.path_id)==src['path_id']and o.assets_file.name==src['cab']]
        if sha(obj.get_raw_data())!=src['object_sha256']:raise ValueError('Current source shader differs from the conversion')
        form=obj.read().m_ParsedForm;sub=form.m_SubShaders[0];pass_=sub.m_Passes[0]
        name=re.search(rb'Shader\s+"([^"\r\n]+)"',raw)[1].decode()
        result='Shader '+json.dumps(name)+' {\nProperties {\n'+'\n'.join(properties)+'\n}\nSubShader {\nTags { '+' '.join(json.dumps(k)+'='+json.dumps(v)for k,v in sub.m_Tags.tags)+' }\nPass {\n'+render_state(pass_.m_State)+'\nCGPROGRAM\n#pragma target 4.5\n#pragma vertex vert\n#pragma fragment frag\n#include "UnityCG.cginc"\n'+extended_structure(text)+'\n'+'\n'.join(uniforms.values())+'\n'+vertex+'\n'+fragment+'\nENDCG\n}\n}\n}\n'
        result=result.encode()
        if b'\r\n'in raw:result=result.replace(b'\n',b'\r\n')
        inputs=[dict(path=receipt_path,sha256=sha(receipt_raw)),dict(path=old['path'],sha256=old['sha256']),
            dict(path=(cache/'source-manifest.json').relative_to(ROOT).as_posix(),sha256=sha(cache_raw)),
            dict(path=inventory.relative_to(ROOT).as_posix(),sha256=sha(inventory.read_bytes())),apk.native_union_identity]
        tools=['scripts/replace_current_timeline_particle_shader.py','scripts/convert_current_windows_shaders.py','scripts/prepare_unity_map13_entity_shaders.py','scripts/prepare_unity_map13_environment_shader.py','scripts/prepare_battle_hud_materials.py']
        generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in tools]
        for row in inputs+generators:
            if sha((ROOT/row['path']).read_bytes())!=row['sha256']:raise ValueError('Particle shader input changed')
        if (ROOT/path).read_bytes()!=raw or (ROOT/(path+'.meta')).read_bytes()!=meta:raise ValueError('Concurrent particle output change')
        (work/'current.shader').write_bytes(result);(ROOT/path).write_bytes(result)
        destination.write_bytes(encode(dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,
            inputs=inputs,generators=generators,outputs=[dict(path=path,type='Shader',previous_sha256=sha(raw),sha256=sha(result),meta_sha256=sha(meta),
            source=apk.provenance(obj),cab=obj.assets_file.name,original_sha256=src['object_sha256'],selected_program=dict(subshader=0,pass_index=0,keywords=program['keywords'],sha256=program['sha256']),
            dialect='CGPROGRAM',property_names=names)],operation='Replace the existing first-pass USE_MAINTEX particle port with the current exact native GPU translation, selected current properties and render state. Preserve shader load name, path and metadata GUID. Keep one CGPROGRAM pass and the historical fixed variant scope; do not convert or install the unused second pass or other keyword combinations. Same-format replacement requires no runtime validation.')))
    print('Replaced existing fixed particle shader: one pass, one selected program',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    replace(parser.parse_args().work)
