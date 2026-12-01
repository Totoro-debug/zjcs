"""Replace installed shared NPC data and existing Map13 raw inputs from a current stage."""
import argparse
import copy
import gzip
import json
from pathlib import Path
import struct
import subprocess

from bind_current_map_entity_materials import matching_hash
from bind_current_materials import sha
from official_apk import ROOT
from official_source import OfficialSource
from prepare_native_character_geometry import atlas_regions
from prepare_unity_map13_npc_follower_data import package


DESTINATION='assets/reference/official-map/current-shared-npc-skeleton-data-source-manifest.json'


def string(value):
    raw=value.encode('utf8')
    return struct.pack('<I',len(raw))+raw


def block(raw):
    compressed=gzip.compress(raw,compresslevel=9,mtime=0)
    return struct.pack('<I',len(raw))+bytes.fromhex(sha(raw))+struct.pack('<I',len(compressed))+compressed


def model_fields(skeleton,regions,old):
    result=copy.deepcopy(old)
    attachments,paths={},[]
    slots={row['name']:i for i,row in enumerate(skeleton['slots'])}
    for skin in skeleton['skins']:
        for slot,entries in skin.get('attachments',{}).items():
            for key,attachment in entries.items():
                kind=attachment.get('type','region')
                attachments[kind]=attachments.get(kind,0)+1
                if kind=='path':
                    paths.append(dict(skin=skin['name'],slot=slots[slot],key=key,
                        vertices=attachment['vertexCount'],lengths=attachment['lengths'],
                        closed=attachment.get('closed',False),constantSpeed=attachment.get('constantSpeed',True)))
    result.update(bones=len(skeleton['bones']),slots=len(skeleton['slots']),skins=len(skeleton['skins']),
        animations=len(skeleton['animations']),regions=len(regions),attachments=sum(attachments.values()),
        constraints=sum(len(skeleton.get(kind,[])) for kind in ('ik','transform','path','physics')),
        attachmentTypes=attachments,paths=paths)
    return result


def replace(work):
    work=work.resolve()
    if not work.is_relative_to((ROOT/'output/validation').resolve()):
        raise ValueError('Use an isolated validation directory')
    destination=ROOT/DESTINATION
    if destination.exists():raise FileExistsError(destination)
    stage_path=work/'current-npc-skeleton-data.json'
    stage_raw=stage_path.read_bytes();stage=json.loads(stage_raw)
    source=OfficialSource()
    if stage['manifest']!=source.version or stage['apk_sha256']!=source.apk_sha256:
        raise ValueError('Current NPC stage belongs to a different selected input')
    if stage['generator_sha256']!=sha((ROOT/'scripts/stage_current_npc_skeleton_data.py').read_bytes()):
        raise ValueError('NPC stage generator changed')
    for r in stage['outputs']+stage['schema_inputs']+[stage['selection']]:
        if sha((ROOT/r['path']).read_bytes())!=r['sha256']:raise ValueError('NPC staged input changed: '+r['path'])
    selection=json.loads((ROOT/stage['selection']['path']).read_bytes())
    old_by_identity={r['identity']:r for r in selection['skeletons']}
    if set(old_by_identity)!={r['identity'] for r in stage['skeletons']}:raise ValueError('NPC replacement scope changed')
    dirty=set(subprocess.check_output(['git','diff','--name-only','-z','HEAD'],cwd=ROOT).decode().split('\0'))
    tracked=set(subprocess.check_output(['git','ls-files','-z','unity'],cwd=ROOT).decode().split('\0'))
    receipts={}
    for name in ('map12-team-npc-skeletons','map12-team-npc-data','map13-entity-skeletons'):
        path=ROOT/f'assets/reference/official-map/{name}-source-manifest.json'
        raw=path.read_bytes();receipts[name]=(json.loads(raw),dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(raw)))
    plans={}

    def install(output,payload,origin):
        name=output['path'];target=ROOT/name
        if name not in tracked or name+'.meta'not in tracked:raise ValueError('Only replace existing tracked NPC resources: '+name)
        if name in dirty or name+'.meta'in dirty:raise ValueError('Concurrent NPC resource edits: '+name)
        before,meta=target.read_bytes(),Path(str(target)+'.meta').read_bytes()
        if name.endswith(('.json','.txt')):
            valid=matching_hash(before,output['sha256'])
            if b'\r\n'in before:payload=payload.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        else:valid=sha(before)==output['sha256']
        if not valid:raise ValueError('Installed NPC resource differs from its original source receipt: '+name)
        if output.get('meta_sha256') and not matching_hash(meta,output['meta_sha256']):
            raise ValueError('Installed NPC metadata changed: '+name)
        if name in plans and plans[name]['payload']!=payload:raise ValueError('Conflicting NPC replacements')
        plans[name]=dict(before=before,meta=meta,payload=payload,
            record=dict(path=name,sha256=sha(payload),meta_sha256=sha(meta),previous_sha256=sha(before),source=origin))

    def read(row):return (ROOT/row['path']).read_bytes()

    data_outputs={r['path']:r for r in receipts['map12-team-npc-data'][0]['outputs']}
    catalogs=[]
    for path in ('unity/Assets/Official/World/Map/12/NativeTeamNpcData/Resources/Map12/TeamNpcSkeletons/catalog.json',
                 'unity/Assets/Game/Resources/Map12/Native/TeamNpcBattle/catalog.json'):
        row=data_outputs[path];raw=(ROOT/path).read_bytes()
        if not matching_hash(raw,row['sha256']):raise ValueError('NPC catalog changed')
        catalog=json.loads(raw)
        if catalog['manifest']!='871_156598' or len(catalog['models'])!=34:raise ValueError('Unexpected existing NPC catalog')
        catalogs.append((row,catalog))
    result_models=[]
    for item in stage['skeletons']:
        old=old_by_identity[item['identity']]
        payload=read(item['decoded']);skeleton=json.loads(payload)
        if len(item['atlases'])!=1 or len(old['atlases'])!=1:raise ValueError('Bind additional NPC atlas dependencies explicitly')
        atlas_raw=read(item['atlases'][0]['output'])
        regions=atlas_regions(atlas_raw.decode('utf-8-sig'))
        atlas=json.dumps(regions,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        scale=item['source']['fields']['scale']
        packed=b'ZJCSNPCS'+struct.pack('<I',1)+string(source.version)+string(item['name'])+struct.pack('<f',scale)+block(payload)+block(atlas)
        old_skeleton=json.loads(gzip.decompress((ROOT/old['decoded']['path']).read_bytes()))
        if old_skeleton.get('skeleton',{}).get('spine')!=skeleton.get('skeleton',{}).get('spine'):
            raise ValueError('NPC Spine version changed; validation required: '+item['name'])
        for row,catalog in catalogs:
            model,=[m for m in catalog['models']if m['identity']==item['identity']]
            installed=ROOT/('unity/Assets/'+('Game/Resources/' if row['path'].startswith('unity/Assets/Game/')else'Official/World/Map/12/NativeTeamNpcData/Resources/')+model['resource']+'.bytes')
            manifest,name,old_scale,old_data,old_regions=package(installed)
            if manifest!=catalog['manifest']or name!=item['name']or old_scale!=model['scale']:
                raise ValueError('Installed NPC package identity changed')
            if old_data!=old_skeleton:raise ValueError('Installed NPC package differs from the retained decoded source')
            updated=model_fields(skeleton,regions,model)
            updated.update(sha256=sha(packed),skeletonHash=sha(payload),atlasHash=sha(atlas),scale=scale)
            for animation in updated['startingAnimations']:
                if animation not in skeleton['animations']:raise ValueError('Current NPC starting animation is absent')
            catalog['models'][catalog['models'].index(model)]=updated
            name=installed.relative_to(ROOT).as_posix()
            install(data_outputs[name],packed,dict(identity=item['identity'],kind='NPC package version 1'))
        install(old['decoded'],read(item['compressed']),dict(identity=item['identity'],kind='existing gzip JSON skeleton'))
        install(old['atlases'][0]['output'],atlas_raw,dict(identity=item['identity'],kind='existing atlas text'))
        result_models.append(dict(identity=item['identity'],name=item['name'],source=item['source'],
            original_source=item['original_source'],atlases=[dict(source=a['source'],text_source=a['text_source'])for a in item['atlases']],
            lazy_loader=item['lazy_loader'],selected_splits=[dict(name=s['name'],asset=s['asset'],source=s['source'])for s in item['splits']],
            source_format=item['format'],native_format='ZJCSNPCS version 1'))
    for row,catalog in catalogs:
        # Renderer bindings retain their separate historical prefab provenance.
        catalog.update(renderer_manifest=catalog['manifest'],manifest=source.version,current_data_source=DESTINATION)
        install(row,(json.dumps(catalog,ensure_ascii=False,sort_keys=True,indent=2)+'\n').encode(),dict(kind='current NPC data catalog; retained renderer bindings'))
    map13_path=ROOT/'unity/Assets/Official/World/Map/13/Source/native-entity-skeletons.json'
    map13_raw=map13_path.read_bytes();map13=json.loads(map13_raw)
    by_name={s['name']:s for s in stage['skeletons']}
    for old in map13['skeletons']:
        if old['name']not in ('npc_middle_model_SkeletonData','npc_big_model_SkeletonData'):continue
        item=by_name[old['name']]
        install(old['original'],read(item['original']),dict(identity=item['identity'],kind='existing Map13 original binary'))
        install(old['decoded'],read(item['decoded'])+b'\n',dict(identity=item['identity'],kind='existing Map13 decoded JSON'))
        install(old['atlases'][0]['output'],read(item['atlases'][0]['output']),dict(identity=item['identity'],kind='existing Map13 atlas text'))
        splits={r['name']:r for r in item['splits']}
        if set(splits)!={r['name']for r in old['split_animations']}:raise ValueError('Map13 and shared NPC selected animation scope differs')
        for split in old['split_animations']:
            install(split['output'],read(splits[split['name']]['output']),dict(identity=item['identity'],animation=split['name'],kind='existing Map13 split binary'))
    for name,plan in plans.items():
        if (ROOT/name).read_bytes()!=plan['before']or Path(str(ROOT/name)+'.meta').read_bytes()!=plan['meta']:
            raise ValueError('Concurrent NPC resource edit before installation: '+name)
    changed=[]
    for name,plan in plans.items():
        if plan['payload']!=plan['before']:
            (ROOT/name).write_bytes(plan['payload']);changed.append(name)
    proof=dict(format=1,manifest=source.version,apk_manifest=source.apk_version,apk_sha256=source.apk_sha256,
        inputs=[stage['selection']]+[r[1]for r in receipts.values()]+[
            dict(path=map13_path.relative_to(ROOT).as_posix(),sha256=sha(map13_raw))]+stage['schema_inputs'],
        source_extraction=dict(asset_manifest_sha256=stage['asset_manifest_sha256'],schemas=stage['schemas'],
            decoder_wheel_sha256=stage['decoder_wheel_sha256'],staged_plan_sha256=sha(stage_raw)),
        tools=[dict(path=p,sha256=sha((ROOT/p).read_bytes()))for p in
            ('scripts/stage_current_npc_skeleton_data.py','scripts/replace_current_npc_skeleton_data.py',
             'scripts/current_component_schemas.py','scripts/convert_official_skeletons.py','scripts/prepare_native_character_geometry.py')],
        skeletons=result_models,outputs=[p['record']for p in plans.values()],
        operation='Replace only existing shared NPC version-1 packages, decoded skeletons, atlas texts and existing Map13 raw/split data. Resolve each existing split by the current lazy table and asset GUID, use its current string table and consume all bytes. Preserve GUIDs and load paths.',
        scope='NPC skeleton/atlas data only. Renderer and prefab bindings keep their separate original provenance. New lazy animation assets outside the installed selection are not converted. Materials, textures and other dependent resources retain their own current-source receipts.')
    destination.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
    own=changed+[DESTINATION,'scripts/stage_current_npc_skeleton_data.py','scripts/replace_current_npc_skeleton_data.py','scripts/current_component_schemas.py']
    (work/'own-paths.nul').write_bytes(('\0'.join(own)+'\0').encode())
    print(json.dumps(dict(skeletons=len(result_models),outputs=len(plans),changed=len(changed))))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    replace(parser.parse_args().work)
