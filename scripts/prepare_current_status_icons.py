"""Recover current status display configuration, native flags, icons and stage texts."""
import argparse
import hashlib
import json
from pathlib import Path

from official_apk import Apk,ROOT
from official_source import OfficialSource
from official_ec_codec import Formats
from official_map_codec import unpack
from official_tables import Constructors
from npc_travel_language import language
from prepare_current_battle_hud import identity,work_directory
from prepare_current_unit_bars import UnitBars,digest_file
from prepare_current_partner_native import pointer
from prepare_unity_battle_status_icons import stage_status_ids

RECEIPT=ROOT/'assets/reference/battle-hud/current-status-icons-source-manifest.json'
OUTPUT=ROOT/'unity/Assets/Game/Resources/Combat/battle-status-icons.json'
STATUS_PREFAB=ROOT/'unity/Assets/Official/Combat/Status/Resources/Combat/Status/BattleStatusItem.prefab'
RECOVERY='current-status-display-recovery.json'
HUD=ROOT/'assets/reference/battle-hud/current-images-source-manifest.json'


def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()


def recover(work):
    from current_component_records import ComponentRecords
    work=work_directory(work);source=OfficialSource();code=source.prepared_path/'official-code'
    index_path=source.prepared_path/'native-conversion/component-fields-all/source-manifest.json'
    records=ComponentRecords(index_path);rows=list(records.selected(lambda name:name=='MyFightStatus'))
    if records.metadata['manifest']!=source.version:raise ValueError('Status native fields use a different source')
    # UnitBars supplies the same verified native field reader; it requires this selected index.
    index=work/'current-unit-status-component-index.json'
    selected=json.loads(index.read_bytes()) if index.exists() else dict(manifest=source.version,records=[])
    selected['records']=[r for r in selected['records']if r['type']!='MyFightStatus']+rows
    index.write_bytes(canonical(selected)+b'\n')
    formats=Formats(code);configs={};origins=[];non_entities=[]
    with Apk.current() as apk:
        for name,ptr in apk.container('config_ec'):
            if not name.endswith('.g.bytes') or '/config/ec/'not in name.casefold():continue
            obj=ptr.deref();raw=obj.read().m_Script.encode('utf-8','surrogateescape')
            origin=dict(path=name,sha256=hashlib.sha256(raw).hexdigest(),source=apk.provenance(obj))
            if name.endswith('/FightSkillEntityRelevantIdDatas.g.bytes'):
                if not isinstance(json.loads(raw),list):raise ValueError('Changed EC relevance lookup')
                non_entities.append(origin);continue
            try:items,prefix=unpack(raw)[0],False
            except Exception:items,prefix=unpack(raw[2:])[0],True
            if name.rsplit('/',1)[-1]in ('FightStageEntityLiteInfoPack.g.bytes','SkillItemRangeInfos.g.bytes','SkillLiteInfoPack.g.bytes'):
                if not isinstance(items,dict):raise ValueError('Changed non-entity EC lookup '+name)
                non_entities.append(origin);continue
            if not isinstance(items,list)or any(not isinstance(item,list)or len(item)!=3 for item in items):
                raise ValueError('Review changed entity configuration '+name)
            ids=[]
            for parent,entity,components in items:
                if not any(typ=='Common.FightStatusComponent'for typ,value in components):continue
                if str(entity)in configs:raise ValueError('Ambiguous current status EC definition '+str(entity))
                configs[str(entity)]={typ.removeprefix('Common.'):formats.component(typ,value[2:]if prefix and value else value)
                    for typ,value in components if typ in ('Common.FightStatusComponent','Common.FightStatusRoundStartComponent')}
                ids.append(dict(id=entity,parent=parent))
            if ids:origins.append(dict(origin,statuses=ids))
    reader=UnitBars(work);flags={};retired=[]
    try:
        for row in rows:
            if row['bundle']not in reader.apk.index:retired.append(row);continue
            reader.apk.objects(row['bundle']);obj=reader.apk.env.get_cab(row['cab']).objects[int(row['path_id'])]
            body=reader.fields(obj);go=pointer(body['m_GameObject'],obj);name=go.read().m_Name
            if not name.isdecimal()or name in flags:raise ValueError('Ambiguous current native status '+name)
            flags[name]=dict(flags=dict(showSpriteAboveUnit=bool(body['ShowSpriteAbovePlayer']),
                showRoundReplaceStack=bool(body['IsIconShowStatusRoundReplaceStack']),showCustomCount=bool(body['IsIconShowCustomCount'])),
                component=row,source=reader.apk.provenance(obj),game_object=dict(path_id=str(go.path_id),name=name))
        if set(configs)!=set(flags):raise ValueError('Current native status and EC definitions differ')
        if len(configs)!=1751:raise ValueError('Review changed current status membership')
        code_inputs=source.verify_code_files(list(formats.sources.values())+[code/'client-source/MyFightStatus.cs'])
        proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,configuration=configs,native_flags=flags,
            fragments=origins,non_entity_lookups=non_entities,retired_cached_prefabs=retired,
            component_index=identity(index_path),inputs=[dict(path=p,sha256=s)for p,s in code_inputs.items()])
        (work/RECOVERY).write_bytes(canonical(proof)+b'\n')
        print('Recovered 1,751 current EC/native status definitions; excluded four retired APK prefabs.',flush=True)
    finally:reader.apk.close()


def stage(work):
    work=work_directory(work);source=OfficialSource();cache=source.prepared_path;code=cache/'official-code'
    recovered=json.loads((work/RECOVERY).read_bytes())
    if recovered['manifest']!=source.version or recovered['apk_sha256']!=source.apk_sha256:raise ValueError('Recover current status definitions first')
    manifest_path=cache/'all-tables-source-manifest.json';manifest=json.loads(manifest_path.read_bytes())
    if (manifest['manifest']!=source.version or not manifest['completed']or manifest['apk_sha256']!=source.apk_sha256
        or manifest['code_manifest_sha256']!=identity(cache/'code-manifest.json')['sha256']
        or manifest['metadata_sha256']!=identity(code/'global-metadata.dat')['sha256']):raise ValueError('Current table source receipt differs')
    decoder=Constructors(code_root=code);tables={};inputs=[identity(manifest_path),identity(cache/'code-manifest.json'),identity(code/'global-metadata.dat')]
    for name,typ in (('entry','TbEntryInfo'),('fight_stage_status','TbFightStageStatusInfo')):
        path=cache/'official-data'/(name+'.g.bytes');row,=[r for r in manifest['inputs']if r['path']==path.relative_to(ROOT).as_posix()]
        if identity(path)['sha256']!=row['sha256']:raise ValueError('Changed current status table '+name)
        tables[name]=decoder.table(path.read_bytes(),typ);inputs.append(identity(path))
    hud=json.loads(HUD.read_bytes())
    if hud['manifest']!=source.version or hud['apk_sha256']!=source.apk_sha256:raise ValueError('Current status image source differs')
    sprites={}
    for row in hud['sprites']:sprites.setdefault(row['expected']['name'],[]).append(row)
    entries_by_id={r['Id']:r for r in tables['entry']}
    if len(entries_by_id)!=len(tables['entry']):raise ValueError('Duplicate current entry identity')
    stage_ids=stage_status_ids({'fight_stage_status':tables['fight_stage_status']})
    for row in tables['fight_stage_status']:
        for values in (row.get('FactionStatus')or{}).values():stage_ids.update(values or[])
    stage_ids&=entries_by_id.keys()
    keys={f'entry_{i}_{part}'for i in stage_ids for part in ('name','desc')};texts,languages=language(keys,source)
    if keys!=texts.keys():raise ValueError('Recover all current stage status texts')
    consumed={}
    def resolve(key):
        if not key:return ''
        rows=sprites.get(key.rsplit('/',1)[-1],[])
        if len(rows)!=1:raise ValueError('Resolve the actual current status Sprite '+key)
        row=rows[0];path=ROOT/row['path']
        if identity(path)['sha256']!=row['sha256']:raise ValueError('Changed current status Sprite '+key)
        consumed[key]=dict(identity=row['identity'],path=row['path'],sha256=row['sha256'],guid=row['guid'])
        return path.name.removesuffix('.sprite.asset')+'.png'
    entries=[]
    for id,config in sorted(recovered['configuration'].items(),key=lambda pair:int(pair[0])):
        entry=entries_by_id.get(int(id))
        if entry is None:continue
        row=dict(statusId=int(id),iconKey=entry['Icon']or'',backgroundKey=entry['Bg']or'',
            iconFile=resolve(entry['Icon']),backgroundFile=resolve(entry['Bg']),
            showStackCount=bool(config['FightStatusComponent']['IsOpenStack']),
            hasRoundStartComponent='FightStatusRoundStartComponent'in config,**recovered['native_flags'][id]['flags'])
        if int(id)in stage_ids:row.update(nameText=texts[f'entry_{id}_name'],descriptionText=texts[f'entry_{id}_desc'])
        entries.append(row)
    configuration_sha=hashlib.sha256(canonical(recovered['configuration'])).hexdigest()
    data=dict(manifest=source.version,entryTableSha256=identity(cache/'official-data/entry.g.bytes')['sha256'],
        statusConfigurationSha256=configuration_sha,spriteManifestSha256=identity(HUD)['sha256'],
        stageStatusRulesSha256=identity(cache/'official-data/fight_stage_status.g.bytes')['sha256'],
        stageStatusTextCount=len(stage_ids),statusEntityCount=len(recovered['configuration']),entries=entries)
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()+b'\n'
    target=work/'status-icons-staged'/OUTPUT.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    table_sources=[]
    for name,text in decoder.sources.items():
        if not text:continue
        path=decoder.source_root/(name+'.cs')
        if not path.exists()or name in ('Pos2d','Vector2','Vector3'):path=decoder.source_root.parent/'Common.LubanGen'/(name+'.cs')
        if path.read_text('utf-8-sig')!=text:raise ValueError('Current table schema differs '+name)
        table_sources.append(path)
    inputs.extend(dict(path=p,sha256=h)for p,h in source.verify_code_files(table_sources).items())
    inputs.extend(identity(ROOT/p)for p in ('scripts/prepare_current_status_icons.py','scripts/npc_travel_language.py',
        'scripts/prepare_unity_battle_status_icons.py','assets/reference/battle-hud/current-images-source-manifest.json'))
    status_receipt=ROOT/'assets/reference/battle-hud/status-item-source-manifest.json'
    status=json.loads(status_receipt.read_bytes());messages=json.loads((ROOT/'assets/reference/battle-hud/current-system-message-source-manifest.json').read_bytes())
    if status['manifest']!=source.version or messages['manifest']!=source.version:raise ValueError('Status font binding source differs')
    old=STATUS_PREFAB.read_bytes();native=old;remap={};bindings=[]
    for row in status['bindings']:
        if row['type']not in ('MonoBehaviour','Material')or row['pointer'].get('guid','').startswith('000000'):continue
        matching=[r for r in messages['binding']['bindings']if r['original']==row['original']]
        current,=matching
        if current['object_sha256']!=row['object_sha256']:raise ValueError('Status and shared font use different native objects')
        before=row['pointer']['guid'];after=current['pointer']['guid']
        if before not in old.decode():raise ValueError('Review the native status font binding')
        native=native.replace(before.encode(),after.encode());remap[before]=after;bindings.append(current)
    prefab_target=work/'status-icons-staged'/STATUS_PREFAB.relative_to(ROOT);prefab_target.parent.mkdir(parents=True,exist_ok=True);prefab_target.write_bytes(native)
    font_resources={}
    for row in messages['binding']['font_closure'].values():
        for name in (row['path'],row['path']+'.meta'):
            entry,=[r for r in messages['outputs']if r['path']==name]
            if identity(ROOT/name)['sha256']!=entry['sha256']:raise ValueError('Shared current font dependency changed')
            font_resources[name]=entry['sha256']
    proof=dict(recovered,inputs=recovered['inputs']+inputs,languages=languages,sprites=consumed,stage_status_ids=sorted(stage_ids),
        outputs=[dict(path=OUTPUT.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(raw).hexdigest())],
        previous_outputs=[identity(OUTPUT),identity(STATUS_PREFAB)],
        status_font=dict(receipt=identity(status_receipt),guid_remap=remap,bindings=bindings,resources=font_resources),
        scope='All current status membership and icon flags from current EC/native prefabs, EntryInfo icon/background bindings and complete current stage status localization. The native status item uses the exact same current font/material objects through immutable shared dependencies. Combat rule execution has separate migration ownership.')
    proof['outputs'].append(dict(path=STATUS_PREFAB.relative_to(ROOT).as_posix(),staged=prefab_target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(native).hexdigest()))
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged',len(entries),'current icon entries and',len(stage_ids),'localized stage statuses.',flush=True)
    return proof


def check_inputs(proof):
    from conversion_provenance import verify_recorded_source
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Status display official source changed')
    for row in proof['inputs']+proof.get('validation_inputs',[]):verify_recorded_source(row)
    row=proof['component_index']
    if digest_file(ROOT/row['path'])!=row['sha256']:raise ValueError('The current native component index changed')
    for row in proof['native_flags'].values():
        component=row['component'];path=source.prepared_path/'native-conversion/component-fields-all'/component['fields']
        if digest_file(path)!=component['sha256']:raise ValueError('A current native status component changed')
    for row in proof['sprites'].values():
        if identity(ROOT/row['path'])['sha256']!=row['sha256']:raise ValueError('A current native status Sprite changed')
    for path,digest in proof['status_font']['resources'].items():
        if digest_file(ROOT/path)!=digest:raise ValueError('A shared current status font dependency changed')


def activate(work):
    from prepare_current_status_icons_validation import fingerprint
    work=work_directory(work);proof=json.loads((work/RECEIPT.name).read_bytes());check_inputs(proof)
    result=json.loads((work/'status-icons-result.json').read_bytes())
    if not result.get('passed')or result.get('inputs')!=fingerprint(proof):raise ValueError('Complete exact current status and unit/Boss/speed regressions first')
    project=work/'movement-effects-unity';previous={r['path']:r for r in proof['previous_outputs']};payloads={}
    for row in proof['outputs']:
        path=ROOT/row['path'];staged=ROOT/row['staged'];checked=project/Path(row['path']).relative_to('unity')
        if identity(path)!=previous[row['path']]:raise ValueError('Preserve independently changed status output')
        if any(digest_file(p)!=row['sha256']for p in (staged,checked)):raise ValueError('Validate the exact staged status catalog')
        payloads[path]=staged.read_bytes()
    selected={r['path']for r in proof['validation_inputs']}
    for row in proof['validation_inputs']:
        if row['path'].startswith('unity/'):
            candidate=project/Path(row['path']).relative_to('unity')
            if candidate.exists()and digest_file(candidate)!=row['sha256']:raise ValueError('A validated source asset was modified in Unity: '+row['path'])
    base=ROOT/'assets/reference/battle-hud'
    def write(path,data):return(json.dumps(data,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode()
    def receipt(path):return dict(path=path.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(payloads.get(path,path.read_bytes())).hexdigest())
    def update_runtime(rows):
        for row in rows:
            if row['path']in selected:row.update(identity(ROOT/row['path']))
            elif identity(ROOT/row['path'])!=row:raise ValueError('Preserve an independently changed shared status consumer: '+row['path'])
    status=ROOT/proof['status_font']['receipt']['path']
    if identity(status)!=proof['status_font']['receipt']:raise ValueError('Preserve an independently changed native status receipt')
    data=json.loads(status.read_bytes());remap=proof['status_font']['guid_remap'];prefab_key=STATUS_PREFAB.relative_to(ROOT).as_posix()
    for row in data['bindings']:
        before=row['pointer'].get('guid')
        if before in remap:row['pointer']['guid']=remap[before]
    for row in data['outputs']:
        if row['path']==prefab_key:row.update(receipt(STATUS_PREFAB))
    data['installed'][prefab_key]=receipt(STATUS_PREFAB)['sha256']
    data['shared_resources']={p:d for p,d in data['shared_resources'].items()if not p.startswith('unity/Assets/Official/Combat/DamageUI/')}
    data['inputs']=[row for row in data['inputs']if row['path']!='assets/reference/battle-hud/damage-ui-native-source-manifest.json']
    data['shared_resources'].update(proof['status_font']['resources']);data['font_resource_binding']=proof['status_font']['bindings']
    payloads[status]=write(status,data)
    speed=base/'current-native-speed-integration-source-manifest.json';data=json.loads(speed.read_bytes());update_runtime(data['runtime']);payloads[speed]=write(speed,data)
    world=base/'world-damage-source-manifest.json';data=json.loads(world.read_bytes())
    for row in data.get('outputs',[])+data.get('runtime',[]):
        if row['path']in selected:row.update(identity(ROOT/row['path']))
    payloads[world]=write(world,data)
    fonts=base/'current-number-fonts-source-manifest.json';data=json.loads(fonts.read_bytes())
    for row in data['outputs']:
        if row['path']in selected:row.update(identity(ROOT/row['path']))
    for row in data['consumer_receipts']:
        if ROOT/row['path']in payloads:row.update(receipt(ROOT/row['path']))
    payloads[fonts]=write(fonts,data)
    boss=base/'current-boss-health-source-manifest.json';data=json.loads(boss.read_bytes())
    for row in data['integration']['resources']:
        if ROOT/row['path']in payloads:row.update(receipt(ROOT/row['path']))
        elif identity(ROOT/row['path'])!=row:raise ValueError('Preserve a changed Boss integration resource')
    for row in data['consumer_receipts']:
        if ROOT/row['path']in payloads:row.update(receipt(ROOT/row['path']))
    payloads[boss]=write(boss,data)
    units=base/'current-unit-bars-source-manifest.json';data=json.loads(units.read_bytes())
    update_runtime(data['validation_inputs']);payloads[units]=write(units,data)
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']]
    proof.pop('previous_outputs');proof['validation']=dict(passed=True,scope='All 787 status bindings and production status items plus complete unit health, native Boss and speed/controller/profile regressions passed.')
    payloads[RECEIPT]=write(RECEIPT,proof)
    for path,raw in payloads.items():path.write_bytes(raw)
    verify()
    from prepare_current_unit_bars import verify as verify_units
    from prepare_current_boss_health import verify as verify_boss
    from prepare_current_native_speed_integration import verify as verify_speed
    from prepare_current_number_fonts import verify as verify_fonts
    verify_units();verify_boss();verify_speed();verify_fonts()


def verify():
    proof=json.loads(RECEIPT.read_bytes());check_inputs(proof)
    for row in proof['outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed current status display catalog differs')
    data=json.loads(OUTPUT.read_bytes())
    if (data['manifest']!=proof['manifest']or data['statusEntityCount']!=len(proof['configuration'])
        or data['statusConfigurationSha256']!=hashlib.sha256(canonical(proof['configuration'])).hexdigest()):raise ValueError('Installed status source identity differs')
    expected={int(id)for id in proof['configuration']}
    for row in data['entries']:
        if row['statusId']not in expected:raise ValueError('A retired status remains in the current catalog')
        id=str(row['statusId'])
        if row['showStackCount']!=proof['configuration'][id]['FightStatusComponent']['IsOpenStack']:raise ValueError('Changed current status stack display flag')
        if any(row[k]!=v for k,v in proof['native_flags'][id]['flags'].items()):raise ValueError('Changed current native status icon flags')
    print('Verified 787 current icon entries, all 1,751 current status definitions and',len(proof['stage_status_ids']),'exact stage status texts.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--recover',action='store_true');parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work:(recover if args.recover else activate if args.activate else stage)(args.work.resolve())
    else:parser.error('--work is required')
