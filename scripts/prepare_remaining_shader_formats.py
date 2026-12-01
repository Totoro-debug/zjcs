"""Replace the two remaining existing shaders and reuse an owned GPU project."""
import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess

from bind_current_materials import sha
from bind_current_map_entity_materials import matching_hash
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_hud_images_validation import copy_asset_closure
from replace_current_shader_supplements import encode


def prepare(work):
    work=work.resolve();project=work/'unity-project'
    if not work.is_relative_to((ROOT/'output/validation').resolve())or not(work/'.zjcs-validation.json').is_file()or not project.is_dir():raise ValueError('Reuse an owned isolated Unity project')
    if (ROOT/'assets/reference/current-remaining-changed-shaders-source-manifest.json').exists():raise FileExistsError('Current remaining shader receipt already installed')
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    source=OfficialSource();cache=source.prepared_path/'native-conversion/all-assets/windows-shaders'
    converted=json.loads((cache/'source-manifest.json').read_bytes())
    if converted['manifest']!=source.version or not converted['completed']or converted['unresolved']:raise ValueError('Current shader conversion incomplete')
    timeline_path='assets/reference/battle-hud/timeline-source-manifest.json';timeline=json.loads((ROOT/timeline_path).read_bytes())
    ui_path='assets/reference/dungeon-ui/prefab-binding-source-manifest.json';ui=json.loads((ROOT/ui_path).read_bytes())
    rows=[dict(path='unity/Assets/Game/Runtime/Presentation/Combat/Shaders/TimelineSprite.shader',pid='4053925350041733874',
        material='Assets/Official/Combat/Timeline/Native/Materials/Sprite-Unlit-Default.mat',ui=False,
        historical=next(r for r in timeline['shader_conversions']if r['path'].endswith('/TimelineSprite.shader'))),
        dict(path='unity/Assets/Official/Dungeons/Shaders/UIEffect/UIEffectDistort.shader',pid='-1287703601585291557',
        material='Assets/Official/Dungeons/UIEffect/Material/GameMatch_Circle2.mat',ui=True,
        historical=next(r for r in ui['native_route_dependencies']['assets']if r['path'].endswith('/UIEffectDistort.shader')))]
    cases=[];outputs=[];compile_cases=[];prepared=[]
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        for i,row in enumerate(rows):
            path=row['path'];raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if path in dirty or path+'.meta'in dirty or not matching_hash(raw,row['historical']['sha256']):raise ValueError('Existing selected shader changed')
            native,=[r for r in converted['shaders']if r['source']['input'].startswith('inputs/DefaultPackage/')and r['source']['path_id']==row['pid']]
            src=native['source'];obj,=[o for o in apk.objects(src['input'].removeprefix('inputs/DefaultPackage/'))if o.type.name=='Shader'and str(o.path_id)==src['path_id']and o.assets_file.name==src['cab']]
            if sha(obj.get_raw_data())!=src['object_sha256']:raise ValueError('Current native shader changed')
            payload=(cache/native['path']).read_bytes()
            if sha(payload)!=native['sha256']:raise ValueError('Current converted shader changed')
            for program in native['programs']:
                if sha((cache/program['path']).read_bytes())!=program['sha256']:raise ValueError('Current GPU source changed')
            name=re.search(rb'Shader\s+"([^"\r\n]+)"',raw)[1]
            if row['ui']and name.decode()!=src['name']:raise ValueError('Declared original UI shader name changed')
            payload=re.sub(rb'\bShader\s+"[^"\r\n]+"',lambda _:b'Shader "'+name+b'"',payload,count=1)
            baseline='Assets/ValidationBaselines/Remaining-'+str(i)+'.shader'
            target=project/baseline;target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(re.sub(rb'\bShader\s+"[^"\r\n]+"',('Shader "Zjcs/Validation/RemainingBaseline'+str(i)+'"').encode(),raw,count=1))
            cases.append(dict(path=path,current=src,converted_path=native['path'],material=row['material'],baseline=baseline,ui=row['ui']))
            compile_cases.append(dict(path=path.removeprefix('unity/'),programs=[dict(pass_index=p['pass_index'],keywords=p['keywords'])for p in native['programs']]))
            outputs.append(dict(path=path,previous_sha256=sha(raw),sha256=sha(payload),meta_sha256=sha(meta),source=apk.provenance(obj),cab=obj.assets_file.name,original_sha256=src['object_sha256']))
            prepared.append((ROOT/path,raw,payload))
        union=apk.native_union_identity
    for path,previous,payload in prepared:
        if path.read_bytes()!=previous:raise ValueError('Concurrent selected shader edit')
    for path,previous,payload in prepared:path.write_bytes(payload)
    copied=copy_asset_closure(project,[ROOT/'unity'/r['material']for r in rows])
    for source_name,target_name in [('scripts/fixtures/current_remaining_shader_render_validation.cs','RemainingShaderFormatValidation.cs'),('scripts/fixtures/current_changed_shader_compiler_validation.cs','ChangedShaderCompilerValidation.cs')]:
        shutil.copyfile(ROOT/source_name,project/'Assets/Editor'/target_name)
    for name,data in [('shader-cases.json',dict(cases=cases)),('shader-compile-cases.json',dict(cases=compile_cases)),
        ('installed-changed-shaders.json',dict(manifest=source.version,apk_sha256=source.apk_sha256,outputs=outputs,
            historical_inputs=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in (timeline_path,ui_path)],native_union=union,
            generator=dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes()))))]:
        (work/name).write_bytes(encode(data))
    print('Replaced changed-format shaders:',len(outputs),'actual asset dependencies:',len(copied),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    prepare(parser.parse_args().work)
