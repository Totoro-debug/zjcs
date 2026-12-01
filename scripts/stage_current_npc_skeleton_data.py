"""Stage current data for only the 34 installed shared NPC skeleton packages."""
import argparse
import gzip
import json
from pathlib import Path

from bind_current_materials import sha
from convert_official_skeletons import reader_type,WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from official_apk import Apk,ROOT
from official_manifest import read_asset_manifest
from official_source import OfficialSource
from prepare_unity_map13_entity_skeletons import validate_references
from UnityPy.classes.PPtr import PPtr


def schema_inputs(source):
    code_path=source.prepared_path/'code-manifest.json'
    aot_path=source.prepared_path/'official-code/aot-metadata/source-manifest.json'
    code=json.loads(code_path.read_bytes());aot=json.loads(aot_path.read_bytes())
    for receipt in (code,aot):
        if receipt['manifest']!=source.version or receipt['apk_sha256']!=source.apk_sha256:
            raise ValueError('NPC schema descriptors belong to another official source')
    native={Path(r['path']).name:r['sha256'] for r in aot['outputs']}
    managed=source.prepared_path/'native-conversion/changed-inputs/Managed'
    if not managed.is_dir():managed=source.prepared_path/'native-conversion/inputs/Managed'
    paths=[code_path,aot_path,source.prepared_path/'official-code/global-metadata.dat']
    for name in ('Assembly-CSharp.dll','spine-unity.dll','UnityEngine.CoreModule.dll'):
        path=managed/name
        expected=code['assemblies'][name]['decoded_sha256'] if name in code['assemblies'] else native[name]
        if sha(path.read_bytes())!=expected:raise ValueError('Current NPC schema assembly changed: '+name)
        paths.append(path)
    return [dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p.read_bytes())) for p in paths]


def stage(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    work.mkdir(parents=True,exist_ok=True)
    selection=ROOT/'unity/Assets/Official/World/Map/12/Source/team-npc-skeletons.json'
    selection_raw=selection.read_bytes()
    previous=json.loads(selection_raw)
    if len(previous['skeletons'])!=34:raise ValueError('Installed NPC scope changed')
    schema_proof=schema_inputs(OfficialSource())
    schemas=CurrentSchemas()
    reader_class,binary_input=reader_type()
    records,outputs,selected=[],[],[]

    def save(name,raw):
        path=work/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(raw)
        record=dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(raw))
        outputs.append(record)
        return record

    with Apk.current() as apk:
        asset_manifest=apk.source.manifest_bytes('DefaultPackage',apk.archive)
        assets={}
        for row in read_asset_manifest(asset_manifest):
            if row['guid']:
                if row['guid']in assets:raise ValueError('Duplicate current asset GUID')
                assets[row['guid']]=row

        def record(obj):
            result=dict(source=apk.provenance(obj),cab=obj.assets_file.name,
                path_id=str(obj.path_id),type=obj.type.name,raw_sha256=sha(obj.get_raw_data()))
            records.append(result)
            return result

        def pointer(obj,value):
            return PPtr(**value,assetsfile=obj.assets_file).deref()

        def text(obj):
            if obj.type.name!='TextAsset':raise ValueError('NPC data is not an official TextAsset')
            return obj.read().m_Script.encode('utf8','surrogateescape')

        for ordinal,old in enumerate(previous['skeletons'],1):
            bundle=old['original']['source']['bundle']
            objects={str(o.path_id):o for o in apk.objects(bundle)}
            obj=objects[old['original']['source']['path_id']]
            fields=schemas.read(obj)
            if fields['m_Name']!=old['original']['name']:
                raise ValueError('Current shared NPC identity changed')
            base=pointer(obj,fields['skeletonJSON'])
            raw=text(base)
            key=sha(old['identity'].encode())[:24]
            binary=save(key+'/original.skel.bytes',raw)
            if raw.lstrip().startswith(b'{'):
                decoded=json.loads(raw);strings=[];source_format='json'
            else:
                reader=reader_class();decoded=reader.convert(raw)
                if reader.inp.index!=len(raw):raise ValueError('NPC skeleton binary not fully consumed')
                strings=list(reader.inp.strings);source_format='binary'
            if source_format!=old['format']:raise ValueError('NPC format changed; validate separately')
            embedded=list(decoded.get('animations',{}))
            source=record(obj);source['fields']=fields
            base_source=record(base)
            splits=[];loader_source=None
            if old['lazyLoaderAccepted']:
                loader=next(o for o in apk.objects(old['lazyLoader']['source']['bundle'])
                    if str(o.path_id)==old['lazyLoader']['source']['path_id'])
                table=schemas.read(loader)
                loader_source=record(loader);loader_source['fields']=table
                if strings!=table['StringArray']:raise ValueError('Current NPC lazy string table differs')
                declared={r['ContentName']:r for r in table['ListAnimationContent']}
                if len(declared)!=len(table['ListAnimationContent']):raise ValueError('Duplicate current animation name')
                for split in old['splitAnimations']:
                    name=split['name'];row=declared[name];asset=assets[row['TextAsset']['mAssetGuid']]
                    matches={str(p.deref().path_id):p.deref() for path,p in apk.container(asset['bundle'])
                        if path.casefold()==asset['path'].casefold()}
                    if len(matches)!=1:raise ValueError('Current NPC split animation is ambiguous')
                    animation_obj=next(iter(matches.values()));split_raw=text(animation_obj)
                    reader.inp=binary_input(split_raw);reader.inp.strings=strings
                    if reader.inp.read_string()!=name:raise ValueError('Current split animation name changed')
                    animation=reader._read_animation()
                    if reader.inp.index!=len(split_raw):raise ValueError('NPC split binary not fully consumed')
                    if name in decoded.setdefault('animations',{})and decoded['animations'][name]!=animation:
                        raise ValueError('Current split conflicts with an embedded animation')
                    decoded['animations'][name]=animation
                    splits.append(dict(name=name,asset=asset,source=record(animation_obj),
                        output=save(key+'/Split/'+sha(name.encode())+'.bytes',split_raw)))
            validate_references(decoded)
            atlases=[]
            for index,ptr in enumerate(fields['atlasAssets']):
                atlas=pointer(obj,ptr);atlas_fields=schemas.read(atlas)
                atlas_source=record(atlas);atlas_source['fields']=atlas_fields
                atlas_text=pointer(atlas,atlas_fields['atlasFile']);atlas_raw=text(atlas_text)
                materials=[]
                for material in atlas_fields['materials']:
                    mat=pointer(atlas,material);tree=mat.read_typetree()
                    mat_source=record(mat);mat_source['fields']=tree
                    textures=[]
                    for property_name,values in tree['m_SavedProperties']['m_TexEnvs']:
                        if not values['m_Texture']['m_PathID']:continue
                        tex=pointer(mat,values['m_Texture']);tex_data=tex.read(check_read=False)
                        texture_source=record(tex)
                        texture_source.update(name=tex_data.m_Name,pixels_sha256=sha(tex_data.get_image_data()))
                        textures.append(dict(property=property_name,source=texture_source))
                    materials.append(dict(source=mat_source,textures=textures))
                atlases.append(dict(source=atlas_source,text_source=record(atlas_text),materials=materials,
                    output=save(key+'/atlas-'+str(index)+'.txt',atlas_raw)))
            payload=json.dumps(decoded,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
            selected.append(dict(identity=old['identity'],name=fields['m_Name'],source=source,
                original=binary,original_source=base_source,decoded=save(key+'/skeleton.json',payload),
                compressed=save(key+'/skeleton.json.gz.bytes',gzip.compress(payload,compresslevel=9,mtime=0)),
                format=source_format,embedded_animations=embedded,lazy_loader=loader_source,
                splits=splits,atlases=atlases))
            print('Staged current shared NPC',ordinal,'/ 34',fields['m_Name'],'splits',len(splits),flush=True)
        result=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,
            selection=dict(path=selection.relative_to(ROOT).as_posix(),sha256=sha(selection_raw)),
            asset_manifest_sha256=sha(asset_manifest),decoder_wheel_sha256=WHEEL_SHA256,
            generator_sha256=sha(Path(__file__).read_bytes()),schemas=schemas.records,schema_inputs=schema_proof,
            records=records,skeletons=selected,outputs=outputs,
            operation='Stage current full data for existing installed NPC skeletons and only their existing selected split animations. No additional lazy animation assets are converted.')
        (work/'current-npc-skeleton-data.json').write_bytes((json.dumps(result,ensure_ascii=False,indent=2)+'\n').encode())
        print('Staged',len(selected),'shared current NPC skeletons; outputs',len(outputs),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    stage(parser.parse_args().work)
