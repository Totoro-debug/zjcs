"""Rebuild only the two previously installed player skeleton packets."""
import argparse
import gzip
import json
from pathlib import Path
import struct

from convert_official_skeletons import reader_type, TOOL_ROOT, WHEEL_SHA256
from current_component_schemas import CurrentSchemas
from current_native_apk import CurrentNativeApk
from install_current_map_scene_tiles import historical, sha, encode
from official_apk import ROOT
from official_source import OfficialSource
from prepare_current_partner_native import pointer
from prepare_native_character_geometry import atlas_regions
from replace_current_partner_detail_packets import spine_schema
from stage_current_npc_skeleton_data import schema_inputs


BASE = 'unity/Assets/Official/ProfessionUI/NativeSkeletonData/Resources/ProfessionUI/NativeSkeletons/'
RECEIPT = 'assets/reference/profession-ui/current-player-skeleton-packets-source-manifest.json'


def string(value):
    raw = value.encode()
    return struct.pack('<I', len(raw)) + raw


def block(value):
    raw = json.dumps(value, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode()
    compressed = gzip.compress(raw, compresslevel=9, mtime=0)
    return struct.pack('<I',len(raw)) + bytes.fromhex(sha(raw)) + struct.pack('<I',len(compressed)) + compressed


def unpack(raw):
    assert raw[:8] == b'ZJCSPROF' and struct.unpack_from('<I',raw,8)[0] == 1
    offset=12
    def text():
        nonlocal offset
        length,=struct.unpack_from('<I',raw,offset);offset+=4
        value=raw[offset:offset+length].decode();offset+=length
        return value
    manifest,sex=text(),text()
    scale,=struct.unpack_from('<f',raw,offset);offset+=4
    blocks=[]
    for _ in range(2):
        length,=struct.unpack_from('<I',raw,offset)
        digest=raw[offset+4:offset+36].hex()
        size,=struct.unpack_from('<I',raw,offset+36)
        payload=gzip.decompress(raw[offset+40:offset+40+size]);offset+=40+size
        assert len(payload)==length and sha(payload)==digest
        blocks.append(json.loads(payload))
    assert offset==len(raw)
    return manifest,sex,scale,blocks


def stage(work,removal_path):
    assert work.resolve().parent==(ROOT/'output/validation').resolve()
    work.mkdir(exist_ok=True)
    assert not (ROOT/RECEIPT).exists()
    source=OfficialSource()
    removal=json.loads(removal_path.read_bytes())
    targets={row['path']:row for row in removal['removal']}
    inputs,outputs,staged,sources={ },[],{},{}
    def read(path):
        raw=(ROOT/path).read_bytes()
        assert path not in inputs or inputs[path]==sha(raw),path
        inputs[path]=sha(raw)
        return raw
    wheel=(TOOL_ROOT/'skeltojson-1.0.1-py3-none-any.whl').relative_to(ROOT).as_posix()
    assert sha(read(wheel))==WHEEL_SHA256
    for row in schema_inputs(source):
        assert sha(read(row['path']))==row['sha256']
    Reader,BinaryInput=reader_type()
    schemas=CurrentSchemas()
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version) as apk:
        union=apk.native_union_identity
        def record(obj):
            key=obj.assets_file.name.lower()+':'+str(obj.path_id)
            sources[key]=dict(type=obj.type.name,source=apk.provenance(obj),object_sha256=sha(obj.get_raw_data()))
            return key
        def linked(owner,field):
            obj=pointer(field,owner);record(obj);return obj
        for sex in ('male','female'):
            path=BASE+sex+'.bytes'
            assert path in targets and not (ROOT/path).exists() and not (ROOT/(path+'.meta')).exists()
            old=historical(removal['head'],path)
            assert sha(old)==targets[path]['sha256']
            meta=historical(removal['head'],path+'.meta')
            _,old_sex,old_scale,old_blocks=unpack(old)
            assert old_sex==sex
            bundle='defaultpackage_assets_appearanceassets_character_model_'+sex+'_1.bundle'
            obj,=[o for o in apk.objects(bundle) if o.type.name=='MonoBehaviour' and o.read(check_read=False).m_Name=='character_'+sex.title()+'_1_SkeletonData']
            native_script=obj.read(check_read=False).m_Script.read()
            assert (native_script.m_Namespace,native_script.m_ClassName)==('Spine.Unity','SkeletonDataAsset')
            fields=schemas.read(obj)
            assert len(fields['atlasAssets'])==1 and fields['scale']==old_scale
            binary_obj=linked(obj,fields['skeletonJSON'])
            binary=binary_obj.read().m_Script.encode('utf-8','surrogateescape')
            reader=Reader();skeleton=reader.convert(binary)
            assert reader.inp.index==len(binary)
            split_obj,=[o for o in apk.objects(bundle) if o.type.name=='MonoBehaviour'
                        and o.read(check_read=False).m_Script.read().m_ClassName=='SpineAnimationSplitBinarySO']
            split=schemas.read(split_obj)
            wanted=set(old_blocks[0]['animations'])-set(skeleton['animations'])
            removed=sorted(wanted-{entry['ContentName'] for entry in split['ListAnimationContent']})
            wanted&={entry['ContentName'] for entry in split['ListAnimationContent']}
            selected=[entry for entry in split['ListAnimationContent'] if entry['ContentName'] in wanted]
            assert {entry['ContentName'] for entry in selected}==wanted, sorted(wanted-{entry['ContentName'] for entry in selected})
            from official_manifest import read_asset_manifest
            locations={r['guid']:r for r in read_asset_manifest(source.manifest_bytes('DefaultPackage',apk.archive)) if r['guid']}
            split_inputs=[]
            for entry in selected:
                location=locations[entry['TextAsset']['mAssetGuid']]
                animation_obj=apk.asset(location['bundle'],location['path'])
                animation=animation_obj.read().m_Script.encode('utf-8','surrogateescape')
                reader.inp=BinaryInput(animation);reader.inp.strings=split['StringArray']
                assert reader.inp.read_string()==entry['ContentName']
                skeleton['animations'][entry['ContentName']]=reader._read_animation()
                assert reader.inp.index==len(animation)
                split_inputs.append(dict(identity=record(animation_obj),payload_sha256=sha(animation),asset=location,content=entry))
            assert set(skeleton['animations'])<=set(old_blocks[0]['animations']), 'Only existing animations belong in these packets'
            atlas_obj=linked(obj,fields['atlasAssets'][0]);atlas_fields=schemas.read(atlas_obj)
            text_obj=linked(atlas_obj,atlas_fields['atlasFile'])
            text=text_obj.read().m_Script.encode('utf-8','surrogateescape')
            regions=atlas_regions(text.decode('utf-8-sig'))
            assert old_blocks[0]['skeleton']['spine']==skeleton['skeleton']['spine'], 'Spine binary version changed'
            changes=[]
            for label,before,after in zip(('skeleton','atlas'),old_blocks,(skeleton,regions)):
                a,b=spine_schema(before),spine_schema(after)
                if a!=b:
                    changes.append(dict(block=label,added=sorted(b-a),removed=sorted(a-b)))
            payload=b'ZJCSPROF'+struct.pack('<I',1)+string(source.version)+string(sex)+struct.pack('<f',fields['scale'])+block(skeleton)+block(regions)
            assert unpack(payload)==(source.version,sex,fields['scale'],[skeleton,regions])
            staged[path],staged[path+'.meta']=payload,meta
            outputs.append(dict(path=path,sha256=sha(payload),meta_sha256=sha(meta),sex=sex,scale=fields['scale'],
                skeleton_data=dict(identity=record(obj),fields=fields),
                skeleton=dict(identity=record(binary_obj),payload_sha256=sha(binary)),
                atlas=dict(identity=record(atlas_obj),fields=atlas_fields,text_identity=record(text_obj),payload_sha256=sha(text)),
                split_animations=dict(identity=record(split_obj),inputs=split_inputs),
                absent_current_animation_names=removed,
                format_changes=changes,
                format='Player packet and Spine versions retained; changed fields require validation' if changes else 'Identical complete packet field schema; direct replacement'))
            print('Prepared current player skeleton:',sex,flush=True)
    staged[RECEIPT]=encode(dict(manifest=source.version,apk_sha256=source.apk_sha256,native_inputs=union,
        inputs=[dict(path=p,sha256=h) for p,h in sorted(inputs.items())],native=sources,outputs=outputs,
        operation='Replace the existing two player skeleton packets with complete current skeleton and atlas region data'))
    for path,raw in staged.items():
        target=work/'staged'/path;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    (work/'install-plan.json').write_bytes(encode(dict(inputs=inputs,outputs={p:sha(raw) for p,raw in staged.items()},
        requires_validation=any(row['format_changes'] for row in outputs))))
    print(json.dumps(dict(packets=len(outputs),work=str(work))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=('stage','install'))
    parser.add_argument('--work',required=True,type=Path)
    parser.add_argument('--removal-plan',type=Path)
    args=parser.parse_args()
    if args.action=='stage':stage(args.work.resolve(),args.removal_plan.resolve())
    else:
        plan=json.loads((args.work/'install-plan.json').read_bytes())
        if plan['requires_validation']:
            result=json.loads((args.work/'player-skeleton-validation-result.json').read_bytes())
            assert result['passed'] and result['plan_sha256']==sha((args.work/'install-plan.json').read_bytes())
            preparation=json.loads((args.work/'player-skeleton-validation-inputs.json').read_bytes())
            runtime=[]
            for path,digest in preparation['installed'].items():
                if path.startswith('Assets/Game/Runtime/') and path.endswith(('.cs','.asmdef')):
                    assert sha((ROOT/'unity'/path).read_bytes())==digest, ('Validation source changed',path)
                    runtime.append(dict(path='unity/'+path,sha256=digest))
            assert len(runtime)>100
        from install_current_map_scene_tiles import install
        install(args.work.resolve())
        if plan['requires_validation']:
            validation='assets/reference/profession-ui/current-player-skeleton-format-source-manifest.json'
            assert not (ROOT/validation).exists()
            receipt=json.loads((ROOT/RECEIPT).read_bytes())
            (ROOT/validation).write_bytes(encode(dict(manifest=OfficialSource().version,
                resource_receipt=dict(path=RECEIPT,sha256=sha((ROOT/RECEIPT).read_bytes())),
                outputs=[{key:row[key] for key in ('path','sha256','meta_sha256')} for row in receipt['outputs']],
                runtime=runtime,fixture=dict(path='scripts/fixtures/current_player_skeleton_validation.cs',
                    sha256=sha((ROOT/'scripts/fixtures/current_player_skeleton_validation.cs').read_bytes())),
                validation=dict(passed=True,observations=result['observations'],
                    scope='Isolated Unity import/compile and Play Mode: all existing animation names, every current skin setup, scale/shear physics, body mesh rendering, cached and fresh packet decoding. Complete avatar/UI/save flows are separate.'))))
