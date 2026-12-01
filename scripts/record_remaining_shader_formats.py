"""Record exact installed shader payloads after changed-format GPU validation."""
import argparse
import json
from pathlib import Path
import re
import subprocess

from bind_current_materials import sha
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_source import OfficialSource
from replace_current_map_native_shaders import containers,encode


def record(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve())or not(work/'.zjcs-validation.json').is_file():raise ValueError('Use an owned validation workspace')
    destination=ROOT/'assets/reference/current-remaining-changed-shaders-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    installed=json.loads((work/'installed-changed-shaders.json').read_bytes())
    rendering=json.loads((work/'shader-render-result.json').read_bytes());compilation=json.loads((work/'shader-compile-result.json').read_bytes())
    if not rendering['passed']or not compilation['passed']:raise ValueError('Changed shader validation did not pass')
    source=OfficialSource()
    if installed['manifest']!=source.version or installed['apk_sha256']!=source.apk_sha256:raise ValueError('Wrong installed shader source')
    cache=source.prepared_path/'native-conversion/all-assets/windows-shaders'
    cache_path=cache/'source-manifest.json';cache_raw=cache_path.read_bytes();converted=json.loads(cache_raw)
    if converted['manifest']!=source.version or not converted['completed']or converted['unresolved']:raise ValueError('Current shader conversion incomplete')
    bypath={r['path']:r for r in converted['shaders']}
    cases=json.loads((work/'shader-cases.json').read_bytes())['cases'];compile_cases=json.loads((work/'shader-compile-cases.json').read_bytes())['cases']
    if len(cases)!=2 or len(installed['outputs'])!=2:raise ValueError('Changed-format shader scope changed')
    inputs={cache_path.relative_to(ROOT).as_posix():sha(cache_raw)};outputs=[];expected_stages=0
    before_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT).decode().strip()
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version)as apk:
        for current in installed['outputs']:
            path=current['path'];case,=[r for r in cases if r['path']==path]
            native=bypath[case['converted_path']];src=native['source'];bundle=src['input'].removeprefix('inputs/DefaultPackage/')
            obj,=[o for o in apk.objects(bundle)if o.type.name=='Shader'and str(o.path_id)==src['path_id']and o.assets_file.name==src['cab']]
            if sha(obj.get_raw_data())!=current['original_sha256']or current['original_sha256']!=src['object_sha256']:raise ValueError('Installed shader native identity changed')
            raw=(ROOT/path).read_bytes();meta=(ROOT/(path+'.meta')).read_bytes()
            if sha(raw)!=current['sha256']or sha(meta)!=current['meta_sha256']:raise ValueError('Validated main shader payload/metadata changed')
            if (work/'unity-project'/path.removeprefix('unity/')).read_bytes()!=raw:raise ValueError('Rendered shader differs from installed main payload')
            baseline=subprocess.check_output(['git','show',before_revision+':'+path],cwd=ROOT)
            if current['previous_sha256']not in {sha(baseline),sha(baseline.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))}:raise ValueError('Original shader changed outside this replacement')
            old_name=re.search(rb'\bShader\s+"([^"\r\n]+)"',baseline)[1]
            payload=(cache/native['path']).read_bytes()
            if sha(payload)!=native['sha256']:raise ValueError('Verified Windows shader cache changed')
            expected=re.sub(rb'\bShader\s+"[^"\r\n]+"',lambda _:b'Shader "'+old_name+b'"',payload,count=1)
            if raw!=expected:raise ValueError('Installed shader has changes beyond the verified load-name adaptation')
            old_render=(work/'unity-project'/case['baseline']).read_bytes()
            restored=re.sub(rb'\bShader\s+"[^"\r\n]+"',lambda _:b'Shader "'+old_name+b'"',old_render,count=1)
            if sha(restored)!=current['previous_sha256']or restored.replace(b'\r\n',b'\n')!=baseline.replace(b'\r\n',b'\n'):raise ValueError('Rendered baseline differs from original installed shader')
            expected_programs={(p['pass_index'],tuple(p['keywords']))for p in native['programs']if p['pass_index']not in native['stripped_passes']}
            actual,=[r for r in compile_cases if r['path']==path.removeprefix('unity/')]
            if {(p['pass_index'],tuple(p['keywords']))for p in actual['programs']}!=expected_programs:raise ValueError('New shader programs were not all compiled')
            expected_stages+=len(expected_programs)*2
            for p in native['programs']:
                if sha((cache/p['path']).read_bytes())!=p['sha256']:raise ValueError('Current official GPU source changed')
            material=case['material'];main=(ROOT/'unity'/material).read_bytes()
            if (work/'unity-project'/material).read_bytes()!=main:raise ValueError('Rendered material differs from production material')
            inputs['unity/'+material]=sha(main)
            outputs.append(dict(current,type='Shader',previous_revision=before_revision,previous_committed_sha256=sha(baseline),
                previous_dialects=[p.decode()for p in containers(baseline)],dialects=[p.decode()for p in containers(raw)]))
        inputs[apk.native_union_identity['path']]=apk.native_union_identity['sha256']
    if compilation['compiled_gpu_stages']!=expected_stages:raise ValueError('Windows shader compilation coverage differs')
    if rendering['rendered_cases']!=4 or len(rendering['samples'])!=4:raise ValueError('Actual material render coverage incomplete')
    image_pairs=[]
    for sample in rendering['samples']:
        current=work/sample['image'];baseline=work/sample['image'].replace('-current.png','-baseline.png')
        if sample['visible_pixels']<100:raise ValueError('Current material did not draw')
        if sample.get('ui'):
            if sample['outside_mask_pixels']!=0:raise ValueError('Current UI shader ignored actual rectangular clipping')
        elif current.read_bytes()!=baseline.read_bytes()or sample['mean_difference']!=0:raise ValueError('Current sprite primary pass changed')
        image_pairs.append(dict(shader=sample['shader'],png_sha256=sha(current.read_bytes()),visible_pixels=sample['visible_pixels'],mean_difference=sample['mean_difference'],ui=sample.get('ui',False),outside_mask_pixels=sample.get('outside_mask_pixels',0)))
    fixtures=[('scripts/fixtures/current_remaining_shader_render_validation.cs','RemainingShaderFormatValidation.cs'),('scripts/fixtures/current_changed_shader_compiler_validation.cs','ChangedShaderCompilerValidation.cs')]
    for path,name in fixtures:
        if (ROOT/path).read_bytes()!=(work/'unity-project/Assets/Editor'/name).read_bytes():raise ValueError('Executed validation fixture changed')
        inputs[path]=sha((ROOT/path).read_bytes())
    texture=(work/'sprite-texture-path.txt').read_text().strip();texture_raw=(ROOT/'unity'/texture).read_bytes()
    if (work/'unity-project'/texture).read_bytes()!=texture_raw:raise ValueError('Rendered official texture changed')
    inputs['unity/'+texture]=sha(texture_raw)
    for name in ('ProjectVersion.txt','GraphicsSettings.asset','QualitySettings.asset','ProjectSettings.asset'):
        file='unity/ProjectSettings/'+name
        if (ROOT/file).read_bytes()!=(work/'unity-project/ProjectSettings'/name).read_bytes():raise ValueError('Validation project settings differ from actual source')
        inputs[file]=sha((ROOT/file).read_bytes())
    for path in ('scripts/unity_internal_display.ps1','unity-tools.json'):inputs[path]=sha((ROOT/path).read_bytes())
    for row in installed['historical_inputs']+[installed['native_union'],installed['generator']]:inputs[row['path']]=row['sha256']
    production_assets=[]
    for file in (work/'unity-project/Assets').rglob('*'):
        if not file.is_file():continue
        if file.suffix=='.meta'and b'folderAsset: yes'in file.read_bytes():continue
        relative=file.relative_to(work/'unity-project').as_posix();main=ROOT/'unity'/relative
        if not main.is_file():continue
        if file.read_bytes()!=main.read_bytes():raise ValueError('Rendered production asset differs: '+relative)
        inputs['unity/'+relative]=sha(main.read_bytes());production_assets.append('unity/'+relative)
    if any(len({r['png_sha256']for r in image_pairs if r['shader']==case['path']})!=2 for case in cases):raise ValueError('Material tint state did not change the rendered image')
    for path,digest in inputs.items():
        if sha((ROOT/path).read_bytes())!=digest:raise ValueError('Shader validation input changed')
    proof=dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,
        inputs=[dict(path=p,sha256=s)for p,s in inputs.items()],generators=[dict(path=Path(__file__).relative_to(ROOT).as_posix(),sha256=sha(Path(__file__).read_bytes()))],outputs=outputs,
        validation=dict(editor=json.loads((ROOT/'unity-tools.json').read_bytes())['editorVersion'],backend='Windows D3D11',compiled_gpu_stages=expected_stages,play_mode=True,
            actual_material_render_states=4,rendered_images=image_pairs,production_assets=production_assets,
            coverage='Actual timeline material renders through SpriteRenderer with unchanged primary-pass pixels. Actual dungeon UI material and texture render through RawImage and RectMask2D with zero pixels outside the mask; white/tinted images differ. Every current vertex/fragment variant compiles for Windows D3D11. Full dungeon/timeline gameplay remains separate.'),
        operation='Replace only the two existing changed-format shaders from verified current Windows conversions. Preserve installed load names, paths and metadata GUIDs. Record successful post-replacement import, complete Windows program compilation and actual material Play Mode rendering.')
    destination.write_bytes(encode(proof));print('Recorded changed shader formats:',len(outputs),'Windows GPU stages:',expected_stages,'render states: 4',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True);record(parser.parse_args().work)
