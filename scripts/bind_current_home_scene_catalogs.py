"""Bind existing home environment, backdrop and story catalogs to current sources."""
import argparse
import struct
import hashlib
import requests
from official_apk import Apk, UnityPy
from collections import Counter
from bind_current_unchanged_map14_prefab_graphs import graph
from bind_current_884_shifted_ui_prefabs import canonical
import json
from pathlib import Path
import re
import subprocess

import yaml
from official_source import ROOT, OfficialSource
from official_manifest import read_asset_manifest
from inventory_resource_source_versions import records, sha
from current_native_apk import CurrentNativeApk
from current_component_schemas import CurrentSchemas
from prepare_current_partner_native import documents, pointer
from prepare_home_story_furniture_collider import named_child, chain
from types import SimpleNamespace
from bind_current_reindexed_control_subtrees import exact_numbers

RECEIPT = 'assets/reference/current-home-scene-catalogs-source-manifest.json'
TARGETS = {
    'Home/HomeNativeBackdropAssets': 'Root Clip Additional',
    'Home/HomeNativeEnvironmentAssets': 'Day Night DayClip NightClip Duration Moons',
    'Home/HomeStoryDialogAssets': 'OptionTalkDialog InvisibleMask StorySource Voices',
    'Home/HomeStoryFurnitureColliderAssets': 'DiningTableUnrepairedTouch DiningTableWorldPosition',
}
AUDIO = 'assets/reference/current-existing-native-audio-source-manifest.json'


def bind(work):
    assert work.resolve().parent == (ROOT / 'output/validation').resolve()
    assert not (ROOT / RECEIPT).exists()
    source = OfficialSource()
    dirty = set(subprocess.check_output(['git', 'diff', 'HEAD', '--name-only', '-z'], cwd=ROOT).decode().split('\0'))
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0'))
    inputs, cache = {}, {}

    def read(name):
        raw = (ROOT / name).read_bytes()
        assert name not in dirty, ('Concurrent edit', name)
        inputs[name] = sha(raw)
        return raw

    selection = json.loads((work / 'resource-source-selection.json').read_bytes())
    assert selection['manifest'] == source.version
    covered = {r['path']: r['proofs'] for r in selection['covered']}
    remaining = {r['path']: r for r in selection['remaining']}
    lookup = json.loads((work / 'guid-paths.json').read_bytes())
    audio = json.loads(read(AUDIO))
    assert audio['manifest'] == source.version and audio['apk_sha256'] == source.apk_sha256
    asset_raw = source.manifest_bytes('DefaultPackage')
    assets = {r['guid']: r for r in read_asset_manifest(asset_raw)}
    dependencies, outputs = {}, []

    inline_mask=None

    def dependency(ref):
        assert set(ref) == {'fileID', 'guid', 'type'} and ref['fileID']
        name, = lookup[ref['guid']]
        assert name in tracked and name + '.meta' in tracked
        raw, meta = read(name), read(name + '.meta')
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', meta)[1].decode() == ref['guid']
        if inline_mask is not None and name==inline_mask['path']:
            assert sha(raw)==inline_mask['sha256'] and sha(meta)==inline_mask['meta_sha256']
            dependencies[name]=dict(path=name,sha256=sha(raw),meta_sha256=sha(meta),proof=dict(receipt=RECEIPT,pointer='/outputs/0',inline_current_native=True))
            return name
        selected = None
        for row in covered[name]:
            if row['manifest'] != source.version or row['sha256'] not in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))):
                continue
            owner = row['receipt']
            if owner not in cache:
                proof_raw = read(owner)
                assert sha(proof_raw) == selection['receipts'][owner]
                cache[owner] = set(records(json.loads(proof_raw)))
            if (name, row['sha256'], source.version, row['pointer'], row.get('meta_sha256')) in cache[owner]:
                selected = row
                break
        assert selected, ('No complete current output proof', name)
        if selected.get('meta_sha256'):
            assert selected['meta_sha256'] == sha(meta)
        if raw.startswith(b'%YAML'):
            assert re.search(rb'(?m)^--- !u!\d+ &' + str(ref['fileID']).encode() + rb'\r?$', raw)
        else:
            assert (ref['fileID'] == 4900000 and name.endswith(('.json', '.txt', '.bytes'))) or (ref['fileID'] == 8300000 and name.endswith(('.wav', '.ogg')))
        dependencies[name] = dict(path=name, sha256=sha(raw), meta_sha256=sha(meta), proof=selected)
        return name

    def sound(event, ref):
        path = dependency(ref)
        matches = [dict(module=i, binding=j) for i, module in enumerate(audio['modules'])
                   for j, row in enumerate(module['bindings']) if row['event_id'] == event and path in row['outputs']]
        assert matches, ('Current audio event/output mapping absent', event, path)
        return dict(event_id=event, path=path, proof=AUDIO, matches=matches)

    time_path='unity/Assets/Game/Resources/Home/home-environment-time.json'
    time=json.loads(read(time_path));time_receipt='assets/reference/current-home-environment-time-configuration-source-manifest.json'
    assert time['manifest']==source.version
    assert any(path==time_path and digest==sha(read(time_path)) and version==source.version for path,digest,version,_,_ in records(json.loads(read(time_receipt))))
    moon=time['configuration']['MoonConfig']
    voice_path='unity/Assets/Official/Home/FurnitureStoryAudio/Resources/Home/FurnitureStoryAudio/voices.json'
    voice=json.loads(read(voice_path));voice_receipt='assets/reference/current-furniture-story-audio-source-manifest.json'
    assert voice['manifest']==source.version
    assert any(path==voice_path and digest==sha(read(voice_path)) and version==source.version for path,digest,version,_,_ in records(json.loads(read(voice_receipt))))
    voice_owner=json.loads(read(voice_receipt));conversion=voice_owner['conversion']
    conversion_raw=read(conversion['path']);assert sha(conversion_raw)==conversion['sha256']
    old_voice=json.loads(conversion_raw)
    assert voice_owner['format_comparison']['source_package_byte_identical']
    placements=[]
    history=json.loads(read('assets/reference/home-story-furniture-collider-source-manifest.json'))
    code=json.loads(read((source.prepared_path/'code-manifest.json').relative_to(ROOT).as_posix()))
    assert code['manifest']==source.version and code['apk_sha256']==source.apk_sha256
    managed=source.prepared_path/'native-conversion/inputs/Managed'
    for name,row in code['assemblies'].items():assert sha(read((managed/name).relative_to(ROOT).as_posix()))==row['decoded_sha256']
    schemas=CurrentSchemas(managed)
    with CurrentNativeApk(source.prepared_path/'native-conversion',source.version) as apk:
        assert sha(read(apk.native_union_identity['path']))==apk.native_union_identity['sha256']
        # The existing story mask is a detached native subtree with no art payload.
        mask_path='unity/Assets/Official/Home/StoryDialogUI/InvisibleMask.prefab'
        mask_history_name='assets/reference/home-story-mask-native-source-manifest.json'
        mask_history=json.loads(read(mask_history_name));mask_raw=read(mask_path);mask_meta=read(mask_path+'.meta')
        assert mask_history['installed_output_sha256'][mask_path]==sha(mask_raw)
        record,=mask_history['recovery']['prefabs'];origin=record['originalSource']
        old_path=work/(origin['bundle_hash']+'.bundle')
        if not old_path.exists():
            response=requests.get(origin['url'],timeout=(15,60));response.raise_for_status();old_path.write_bytes(response.content)
        old_bytes=old_path.read_bytes()
        assert sha(old_bytes)==origin['bundle_sha256'] and hashlib.md5(old_bytes).hexdigest()==origin['bundle_hash'] and len(old_bytes)==origin['bundle_size']
        old_env=UnityPy.load(Apk.decode(old_bytes));small=work/'mask-raw-only';small.mkdir(exist_ok=True);old_env.path=str(small)
        cab,pid=record['originalRoot'].split(':');previous,=[obj for obj in old_env.objects if obj.assets_file.name.lower()==cab.lower() and str(obj.path_id)==pid]
        ui=apk.objects(origin['bundle'])
        container,=[obj for obj in ui if obj.type.name=='MonoBehaviour' and obj.read(check_read=False).m_Script.read().m_ClassName=='WindowContainer' and schemas.read(obj)['mContainerType']==0]
        masks=[pointer(value,container) for value in schemas.read(container)['MaskList']]
        selected,=[obj for obj in masks if schemas.read(obj)['mMaskType']==2]
        current=pointer(schemas.read(selected)['m_GameObject'],selected)
        local=documents(mask_raw.decode('utf-8-sig'));old_map={};new_map={}
        def visit(a,b,key):
            left,right=a.read(),b.read();body=local[key]['GameObject']
            assert left.m_Name==right.m_Name==body['m_Name'];old_map[str(a.path_id)]=key;new_map[str(b.path_id)]=key
            ac=[p.component.deref() for p in left.m_Component];bc=[p.component.deref() for p in right.m_Component];installed=[p['component']['fileID'] for p in body['m_Component']]
            assert len(ac)==len(bc)==len(installed)
            for x,y,z in zip(ac,bc,installed):
                assert x.type.name==y.type.name==next(iter(local[z]));old_map[str(x.path_id)]=z;new_map[str(y.path_id)]=z
            at,bt=ac[0].read(),bc[0].read();lc=local[installed[0]][ac[0].type.name]['m_Children']
            assert len(at.m_Children)==len(bt.m_Children)==len(lc)
            for x,y,z in zip(at.m_Children,bt.m_Children,lc):visit(x.read().m_GameObject.deref(),y.read().m_GameObject.deref(),next(iter(local[z['fileID']].values()))['m_GameObject']['fileID'])
        visit(previous,current,mask_history['root']['fileID']);assert len(old_map)==len(new_map)==len(local)==8
        def hierarchy(obj):
            result=[]
            while obj is not None:
                data=obj.read();result.append(data.m_GameObject.read().m_Name);obj=data.m_Father.deref() if data.m_Father.path_id else None
            return list(reversed(result))
        def normalize(value,owner,mapping,field=None):
            if isinstance(value,dict):
                if set(value)=={'m_FileID','m_PathID'}:
                    if value['m_PathID']==0:return None
                    if value['m_FileID']==0 and str(value['m_PathID']) in mapping:return dict(local=mapping[str(value['m_PathID'])])
                    if field=='m_Script':return dict(script_identity=canonical(value,[row.path for row in owner.assets_file.externals]))
                    target=UnityPy.classes.PPtr(**value,assetsfile=owner.assets_file).deref()
                    if target.type.name=='MonoScript':return dict(script=target.read_typetree(check_read=True))
                    assert target.type.name in {'Transform','RectTransform'},target.type.name
                    return dict(context=hierarchy(target))
                return {k:normalize(v,owner,mapping,k) for k,v in value.items()}
            if isinstance(value,list):return [normalize(x,owner,mapping) for x in value]
            return value
        native=[]
        old_by_local={value:key for key,value in old_map.items()};new_by_local={value:key for key,value in new_map.items()}
        for key in sorted(local):
            a=previous.assets_file.objects[int(old_by_local[key])];b=current.assets_file.objects[int(new_by_local[key])]
            if a.type.name=='MonoBehaviour':
                script=b.read(check_read=False).m_Script.read();full=(script.m_Namespace+'.' if script.m_Namespace else '')+script.m_ClassName
                bound=[name for name,binding in mask_history['script_bindings'].items() if binding['pointer']['guid']==local[key]['MonoBehaviour']['m_Script']['guid']]
                assert full in bound,('Current mask script type changed',full,bound)
                left=schemas.read(SimpleNamespace(assets_file=a.assets_file,read=b.read,read_typetree=a.read_typetree));right=schemas.read(b)
            else:left=a.read_typetree(check_read=True);right=b.read_typetree(check_read=True)
            old_fields=exact_numbers(normalize(left,a,old_map));new_fields=exact_numbers(normalize(right,b,new_map))
            assert old_fields==new_fields,('Current mask field changed',key)
            native.append(dict(local_id=key,type=b.type.name,previous_source_id=str(a.path_id),source_id=str(b.path_id),previous_sha256=sha(a.get_raw_data()),sha256=sha(b.get_raw_data()),fields_sha256=sha(json.dumps(new_fields,sort_keys=True).encode())))
        inline_mask=dict(path=mask_path,sha256=sha(mask_raw),meta_sha256=sha(mask_meta),historical_receipt=mask_history_name,historical_bundle=origin,current_source=apk.provenance(current),native_objects=native,mask_type=2,original_binding=mask_history['root'])
        def root(bundle,name):
            obj,=[o for o in apk.objects(bundle) if o.type.name=='GameObject' and o.read().m_Name==name and not o.read().m_Component[0].component.read().m_Father.path_id]
            return obj
        furniture=root('defaultpackage_assets_prefabs_home_dynamic_furniture_diningtable.bundle','DiningTable')
        transform=furniture.read().m_Component[0].component.deref()
        touch=named_child(named_child(transform,'unrepaired'),'touch')
        def descendants(transform):
            yield transform
            for child in transform.read().m_Children:yield from descendants(child.deref())
        house=root('defaultpackage_assets_prefabs_home_dynamic_theme_house.bundle','House')
        slot,=[o for o in descendants(house.read().m_Component[0].component.deref()) if o.read().m_GameObject.read().m_Name=='DiningTableSlot']
        scene=apk.objects('defaultpackage_assets_scenes_main.bundle')
        manager,=[o for o in scene if o.type.name=='MonoBehaviour' and o.read(check_read=False).m_Script.read().m_ClassName=='HomeEntityManagerMono']
        fields=schemas.read(manager)
        row,=[r for r in fields['HomeThemeSlotDict']['mSerializeBuffer'] if r['Key']==1]
        current_chains=dict(furniture=chain(touch,SimpleNamespace(apk=apk)),slot=chain(slot,SimpleNamespace(apk=apk)),house=chain(pointer(row['Value'],manager),SimpleNamespace(apk=apk)))
        for label,rows in current_chains.items():
            previous=history['chain'][label]
            assert [r['name'] for r in rows]==[r['name'] for r in previous]
            for new,old in zip(rows,previous):
                assert all(exact_numbers(new[k])==exact_numbers(old[k]) for k in ('position','scale','rotation')),(label,new['name'])
                assert new['scale']==[1,1,1] and new['rotation']==[0,0,0,1]
        root_components=[p.component.deref() for p in furniture.read().m_Component if p.component.type.name=='MonoBehaviour']
        script_names=[obj.read(check_read=False).m_Script.read().m_ClassName for obj in root_components]
        assert script_names==[row['name'] for row in history['rootScripts']]
        creator_code=source.prepared_path/'official-code/client-source/BaseHomeEntityCreator.cs'
        inputs.update(source.verify_code_files([creator_code]))
        creator_text=read(creator_code.relative_to(ROOT).as_posix()).decode('utf-8-sig')
        assert 'TryGetComponent<HomeEntityCreateData>' in creator_text and 'transform.localPosition += homeEntityCreateData.LocalPosOffset;' in creator_text
        offset_components=[]
        for obj in root_components:
            fields=schemas.read(obj)
            if 'mLocalPosOffset' in fields:offset_components.append((obj,fields['mLocalPosOffset']))
        assert not offset_components,'Bind the current original entity creation offset explicitly.'
        creation_proof=dict(optional_offset_component_absent=True,root_scripts=script_names,original_creator_code=creator_code.relative_to(ROOT).as_posix())
        position=dict(zip(('x','y','z'),[sum(row['position'][i] for rows in current_chains.values() for row in rows) for i in range(3)]))
        placements.append(dict(chains=current_chains,world_position=position,entity_creation=creation_proof,theme_slot_manager=dict(source=apk.provenance(manager),object_sha256=sha(manager.get_raw_data()),slot=row)))
    outputs.append(inline_mask)
    plans = {}
    for key, schema in TARGETS.items():
        target = 'unity/Assets/Game/Resources/' + key + '.asset'
        raw, meta = read(target), read(target + '.meta')
        historical = remaining[target]['historical']
        assert any(r['manifest'] == '884_156692' and r['sha256'] in (sha(raw), sha(raw.replace(b'\r\n', b'\n'))) for r in historical)
        for row in historical:
            document = json.loads(read(row['receipt']))
            assert (target, row['sha256'], row['manifest'], row['pointer'], row.get('meta_sha256')) in set(records(document))
        assert raw.count(b'--- !u!') == 1
        data = yaml.load(raw.split(b'\n', 3)[3], Loader=yaml.CSafeLoader)['MonoBehaviour']
        script, = lookup[data['m_Script']['guid']]
        assert script.startswith('unity/Assets/Game/Runtime/') and script.endswith('.cs')
        read(script)
        assert re.search(rb'(?m)^guid: ([a-f0-9]{32})', read(script + '.meta'))[1].decode() == data['m_Script']['guid']
        fields = {k: v for k, v in data.items() if not k.startswith('m_')}
        assert set(fields) == set(schema.split())
        sounds, aliases = [], []
        def clip(ref):
            path=dependency(ref);return next(iter(documents(read(path).decode('utf-8-sig')).values()))['AnimationClip']
        for field,value in fields.items():
            if field=='Duration':
                assert value==time['configuration']['HoursPerDay']
                assert all(clip(fields[name])['m_AnimationClipSettings']['m_StopTime']==value for name in ('DayClip','NightClip'))
                aliases.append(dict(duration=value,current_time_config=time_path))
            elif field=='Additional':
                for entry in value:
                    assert set(entry)=={'Name','Root','Clip'}
                    assert clip(entry['Clip'])['m_Name']==entry['Name']+'_Common'
                    dependency(entry['Root']);aliases.append(dict(name=entry['Name'],clip=dependency(entry['Clip'])))
            elif field=='Moons':
                assert [row['Index'] for row in value]==list(range(1,moon['DayCycle']//moon['DayDuration']+1))
                for entry in value:
                    assert set(entry)=={'Index','Moon','Outline','Glow'}
                    for name,suffix in [('Moon',''),('Outline','_Outline'),('Glow','_Glow')]:
                        path=dependency(entry[name]);native=next(iter(documents(read(path).decode('utf-8-sig')).values()))['Sprite']
                        expected='Moon_'+str(entry['Index'])+suffix
                        assert native['m_Name']==expected
                        asset,=[r for r in assets.values() if r['path']=='Assets/Image/Home/Dynamic/Moon/'+expected+'.png']
                        aliases.append(dict(phase=entry['Index'],role=name,current_asset=asset,path=path))
            elif field=='Voices':
                for entry in value:
                    assert set(entry)=={'EventKey','Clip'}
                    row,=[r for r in voice['events'] if r['eventKey']==entry['EventKey']]
                    original,=[r for r in old_voice['entries'] if r['eventKey']==entry['EventKey']]
                    assert row['clip']==original['clip'] and row['sha256']==original['wav_sha256']
                    path=dependency(entry['Clip'])
                    assert path.endswith('/Resources/'+row['clip']+'.wav')
                    assert sha(read(path))==row['sha256']
                    aliases.append(dict(event_key=entry['EventKey'],event_id=original['event']['eventId'],media_id=original['media_id'],path=path,current_voice_catalog=voice_path))
            elif field=='DiningTableWorldPosition':
                assert exact_numbers(value)==exact_numbers(position)
                aliases.append(dict(world_position=position,current_placement_chain=0))
            else:dependency(value)
        payload=raw
        plans[target] = payload
        outputs.append(dict(path=target, sha256=sha(payload), previous_sha256=sha(raw), meta_sha256=sha(meta),
                            historical=historical, script=script, sounds=sounds, aliases=aliases))
    read('official-source.json')
    generator = Path(__file__).relative_to(ROOT).as_posix()
    inputs[generator] = sha(Path(__file__).read_bytes())
    for name, digest in inputs.items():
        assert sha((ROOT / name).read_bytes()) == digest, ('Concurrent change', name)
    proof = dict(manifest=source.version, apk_sha256=source.apk_sha256, format_changed=False,
                 current_asset_manifest_sha256=sha(asset_raw), inputs=inputs, dependencies=list(dependencies.values()), outputs=outputs, placement=placements, component_schemas=schemas.records,
                 operation='Only existing home environment, backdrop, story-window and furniture-collider catalogs. Verify all actual pointers against complete current output proofs, the cycle duration against current time configuration and both clips, moon indices/roles against current configuration and exact official addresses, background names against current clips, and voice event/media/PCM mappings against the current voice catalog. Reconstruct the dining-table slot and all parent transforms from current native inputs; verify unchanged exact values and the original absent-optional-offset branch before retaining the installed world position. The detached eight-object invisible story mask is also matched through the current default window container, full typed fields, exact serialized script identities and parent hierarchy. All catalog and mask bytes, fields, GUIDs and ordered references remain unchanged, so no additional runtime validation. Full scene rendering and runtime behavior retain separate scope; no unused conversion.')
    for name, payload in plans.items():
        (ROOT / name).write_bytes(payload)
    (ROOT / RECEIPT).write_bytes((json.dumps(proof, ensure_ascii=False, indent=2) + '\n').encode('utf-8'))
    print('Bound current home scene catalogs:', len(outputs), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    bind(parser.parse_args().work)
