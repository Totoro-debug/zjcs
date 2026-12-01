"""Refresh the already installed shared weapon skeleton and its carrier config."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess

from bind_current_materials import sha
from convert_official_skeletons import reader_type,WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from official_apk import ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_native_character_geometry import atlas_regions
from prepare_unity_profession_skeleton_data import string,block
from replace_current_shader_supplements import encode
from UnityPy.classes.PPtr import PPtr


def unpack(raw):
    if raw[:12]!=b'ZJCSPROF'+struct.pack('<I',1):raise ValueError('Existing native model format changed')
    at=12;strings=[]
    for _ in range(2):
        count,=struct.unpack_from('<I',raw,at);at+=4;strings.append(raw[at:at+count].decode());at+=count
    scale,=struct.unpack_from('<f',raw,at);at+=4;parts=[]
    for _ in range(2):
        count,=struct.unpack_from('<I',raw,at);at+=4;digest=raw[at:at+32];at+=32
        size,=struct.unpack_from('<I',raw,at);at+=4;value=gzip.decompress(raw[at:at+size]);at+=size
        if len(value)!=count or hashlib.sha256(value).digest()!=digest:raise ValueError('Native model block identity differs')
        parts.append(json.loads(value))
    if at!=len(raw):raise ValueError('Trailing native model data')
    return strings,scale,parts


def stage(work):
    work.mkdir(parents=True,exist_ok=True);selected=OfficialSource();schemas=CurrentSchemas()
    root='unity/Assets/Official/ProfessionUI/WeaponResources/'
    names=[root+'primary-weapon.bytes',root+'primary-weapon-original-metadata.json',root+'primary-weapon-skeleton.asset']
    dirty=set(subprocess.check_output(['git','diff','HEAD','--name-only','-z'],cwd=ROOT).decode().split('\0'))
    if any(p in dirty or p+'.meta'in dirty for p in names):raise ValueError('Concurrent shared weapon resource edit')
    before={p:(ROOT/p).read_bytes()for p in names};metas={p:sha((ROOT/(p+'.meta')).read_bytes())for p in names}
    identity,scale,old_parts=unpack(before[names[0]])
    if identity[1]!='primary-weapon':raise ValueError('Expected the existing shared weapon model')
    prior_path='assets/reference/profession-ui/weapon-resources-source-manifest.json';prior_raw=(ROOT/prior_path).read_bytes();prior=json.loads(prior_raw)
    expected={r['path']:r['sha256']for r in prior['outputs']}
    if any(sha(before[p])!=expected[p]for p in names):raise ValueError('Existing shared model differs from its recorded conversion')
    inputs=[dict(path=prior_path,sha256=sha(prior_raw))];originals=[]
    with CurrentNativeApk(selected.prepared_path/'native-conversion',selected.version)as apk:
        manifest=apk.source.manifest_bytes('DefaultPackage',apk.archive)
        routes=read_asset_manifest(manifest)
        route,=[r for r in routes if r['path']=='Assets/AppearanceAssets/Character/pWeapon/primaryWeapon_SkeletonData.asset']
        model_obj=apk.asset(route['bundle'],route['path']);model=schemas.read(model_obj)
        if len(model['atlasAssets'])!=1:raise ValueError('Recover current multi-atlas weapon carrier binding')
        raw_obj=PPtr(**model['skeletonJSON'],assetsfile=model_obj.assets_file).deref()
        raw=raw_obj.read().m_Script.encode('utf-8','surrogateescape')
        reader=reader_type()[0]();skeleton=reader.convert(raw)
        if reader.inp.index!=len(raw):raise ValueError('Current official skeleton was not completely decoded')
        old_version=old_parts[0]['skeleton']['spine'];new_version=skeleton['skeleton']['spine']
        if old_version.split('.')[:2]!=new_version.split('.')[:2]:raise ValueError('Skeleton format changed; separate validation required')
        atlas_proxy=PPtr(**model['atlasAssets'][0],assetsfile=model_obj.assets_file).deref();proxy=schemas.read(atlas_proxy)
        script=atlas_proxy.read(check_read=False).m_Script.read()
        if script.m_Namespace+'.'+script.m_ClassName!='AppearanceSystem.Runtime.AppearanceAtlasAsset':raise ValueError('Recover current official atlas proxy type')
        if proxy['mSourceAtlasAsset']['ContainerSource']!={'m_FileID':0,'m_PathID':0}:raise ValueError('Recover atlas container source')
        source_route,=[r for r in routes if r['guid']==proxy['mSourceAtlasAsset']['mAssetGuid']]
        atlas_obj=apk.asset(source_route['bundle'],source_route['path']);atlas=schemas.read(atlas_obj)
        atlas_text_obj=PPtr(**atlas['atlasFile'],assetsfile=atlas_obj.assets_file).deref()
        atlas_text=atlas_text_obj.read().m_Script;regions=atlas_regions(atlas_text)
        for obj in (model_obj,raw_obj,atlas_proxy,atlas_obj,atlas_text_obj):
            originals.append(dict(type=obj.type.name,cab=obj.assets_file.name,source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data())))
        skeleton_bytes=json.dumps(skeleton,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        atlas_bytes=json.dumps(regions,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        payload=b'ZJCSPROF'+struct.pack('<I',1)+string(selected.version)+string('primary-weapon')+struct.pack('<f',model['scale'])+block(skeleton_bytes)+block(atlas_bytes)
        carrier=before[names[2]]
        for field,value in [('sourcePath',route['path']),('sourceGuid',route['guid'])]:
            carrier,count=re.subn(rb'(?m)^(  '+field.encode()+rb': )[^\r\n]+',lambda m:m[1]+value.encode(),carrier)
            if count!=1:raise ValueError('Existing carrier source binding differs')
        if b'  sourceManifest:'in carrier:raise ValueError('Explicit model source already configured')
        carrier,count=re.subn(rb'(?m)^(  sex: primary-weapon)(\r?\n)',lambda m:m[1]+m[2]+b'  sourceManifest: '+selected.version.encode()+m[2],carrier)
        if count!=1:raise ValueError('Existing carrier model identity differs')
        metadata=(json.dumps(model,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
        values={names[0]:payload,names[1]:metadata,names[2]:carrier}
        outputs=[]
        for path,value in values.items():
            target=work/'staged'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(value)
            outputs.append(dict(path=path,type='TextAsset'if not path.endswith('.asset')else'MonoBehaviour',previous_sha256=sha(before[path]),sha256=sha(value),meta_sha256=metas[path]))
        inputs.append(apk.native_union_identity)
    for path in [selected.prepared_path/'code-manifest.json',selected.prepared_path/'official-code/global-metadata.dat',ROOT/'.tools/skeltojson-1.0.1/skeltojson-1.0.1-py3-none-any.whl']:
        inputs.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(path.read_bytes())))
    tools=['scripts/refresh_current_weapon_shared_model.py','scripts/convert_official_skeletons.py','scripts/prepare_native_character_geometry.py','scripts/prepare_unity_profession_skeleton_data.py','scripts/current_component_schemas.py','scripts/official_unity_schema.py']
    runtime=['unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSkeletonAsset.cs','unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeSkeletonData.cs','unity/Assets/Game/Runtime/Offline/ProfessionUI/ProfessionNativeAppearanceSkeleton.cs']
    proof=dict(format=1,manifest=selected.version,apk_manifest=selected.apk_version,apk_sha256=selected.apk_sha256,asset_table_sha256=sha(manifest),inputs=inputs,
        generators=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in tools],runtime=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in runtime],
        originals=originals,outputs=outputs,format_binding=dict(container='ZJCSPROF',version=1,previous_spine=old_version,spine=new_version,decoder_wheel_sha256=WHEEL_SHA256,
            changed_dependency='AppearanceSystem.Runtime.AppearanceAtlasAsset',atlas_source_guid=source_route['guid'],atlas_source_path=source_route['path'],validation_required=True),
        decoded=dict(skeleton_sha256=sha(skeleton_bytes),atlas_sha256=sha(atlas_bytes),original_skeleton_bytes=len(raw),consumed_bytes=reader.inp.index,
            counts={k:len(skeleton.get(k,[]))for k in ('bones','slots','skins','animations','ik','transform','path','physics')},atlas_regions=len(regions)),
        operation='Replace only the already installed shared weapon model payload, original metadata and carrier configuration. Keep the existing version-1 native container, skeleton format family, resource paths and metadata GUIDs; retain complete current model/atlas data without installing unused texture pages or prefabs. The carrier explicitly selects the new source identity; other carriers keep their existing source defaults.')
    (work/'shared-model-plan.json').write_bytes(encode(proof))
    print('Staged shared weapon model:',proof['decoded']['counts'],'same native container and Spine format family',flush=True)


def record_validation(work):
    plan_path=work/'shared-model-plan.json';proof=json.loads(plan_path.read_bytes())
    result=json.loads((work/'shared-model-validation.json').read_bytes());staged=json.loads((work/'shared-model-validation-inputs.json').read_bytes())
    if not result['passed']or not result['previous_source_supported']or result['manifest']!=proof['manifest']:raise ValueError('Current carrier/dependency validation failed')
    if result['skeleton_sha256']!=proof['decoded']['skeleton_sha256']or result['atlas_sha256']!=proof['decoded']['atlas_sha256']or result['frames']!=proof['decoded']['counts']['animations']*4:raise ValueError('Validated model or animation coverage differs')
    if len(result['images'])!=2 or any(r['visible_pixels']<=2000 or r['vertices']<=0 for r in result['images'])or result['attachment_samples']<=0:raise ValueError('Current default weapon rendering or attachment boundary coverage incomplete')
    project=ROOT/staged['project'];outputs={r['path']:r for r in proof['outputs']}
    for row in staged['runtime_files']:
        if sha((ROOT/row['path']).read_bytes())!=row['sha256']or sha((project/'Assets/Editor/WeaponRuntime'/Path(row['path']).name).read_bytes())!=row['sha256']:raise ValueError('Executed native runtime source differs: '+row['path'])
    for row in staged['assets']:
        expected=outputs.get(row['path'],row)['sha256']
        if row['sha256']!=expected or sha((project/row['path'].removeprefix('unity/')).read_bytes())!=expected:raise ValueError('Rendered asset differs from the staged current resource')
        if row['path']not in outputs and sha((ROOT/row['path']).read_bytes())!=expected:raise ValueError('Production material/texture dependency changed')
    fixture=staged['fixture']
    if sha((ROOT/fixture['path']).read_bytes())!=fixture['sha256']or sha((project/'Assets/Editor/CurrentWeaponSharedModelValidation.cs').read_bytes())!=fixture['sha256']:raise ValueError('Executed current model fixture differs')
    proof['inputs'].extend(r for r in staged['runtime_files']+staged['assets']+[fixture]if r['path']not in outputs)
    proof['generators'].append(dict(path='scripts/prepare_current_weapon_shared_model_validation.py',sha256=sha((ROOT/'scripts/prepare_current_weapon_shared_model_validation.py').read_bytes())))
    proof['validation']=dict(passed=True,play_mode=True,backend='Windows D3D11',frames=result['frames'],attachment_samples=result['attachment_samples'],previous_source_supported=True,
        images=[dict(skin=r['skin'],visible_pixels=r['visible_pixels'],vertices=r['vertices'],png_sha256=sha((work/r['file']).read_bytes()))for r in result['images']],
        scope='Actual staged carrier/catalog loads the current complete native model and atlas projection through the explicit source identity. Existing source defaults still load. Both existing default sword/staff skins evaluate every current inline animation and render with their actual installed page materials and textures; no user input or save data is used.')
    plan_path.write_bytes(encode(proof));print('Recorded actual current shared model rendering and source-identity compatibility',flush=True)


def install(work):
    destination=ROOT/'assets/reference/current-weapon-shared-model-source-manifest.json'
    if destination.exists():raise FileExistsError(destination)
    proof=json.loads((work/'shared-model-plan.json').read_bytes())
    if proof['format_binding']['validation_required']and not proof.get('validation',{}).get('passed'):raise ValueError('Validate the changed atlas dependency and explicit carrier source first')
    for row in proof['inputs']+proof['generators']+proof['runtime']:
        if sha((ROOT/row['path']).read_bytes())!=row['sha256']:raise ValueError('Shared weapon input changed: '+row['path'])
    for row in proof['outputs']:
        if sha((ROOT/row['path']).read_bytes())!=row['previous_sha256']or sha((ROOT/(row['path']+'.meta')).read_bytes())!=row['meta_sha256']or sha((work/'staged'/row['path']).read_bytes())!=row['sha256']:raise ValueError('Concurrent shared weapon output change')
    for row in proof['outputs']:(ROOT/row['path']).write_bytes((work/'staged'/row['path']).read_bytes())
    destination.write_bytes(encode(proof));print('Installed current shared weapon model resources:',len(proof['outputs']),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    action=parser.add_mutually_exclusive_group();action.add_argument('--install',action='store_true');action.add_argument('--record-validation',action='store_true')
    args=parser.parse_args();work=args.work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):raise ValueError('Use an isolated validation directory')
    if args.install:install(work)
    elif args.record_validation:record_validation(work)
    else:stage(work)
