"""Recover current dungeon configuration and exact battle-scene dependencies."""
import argparse
import hashlib
import json
from pathlib import Path
import re

from official_apk import Apk,ROOT
from official_source import OfficialSource
from official_tables import Constructors
from official_ec_codec import Formats,Reader
from official_map_codec import unpack
from prepare_current_battle_hud import identity,work_directory

TABLES=('daily_dungeon_battle','daily_dungeon_map_group','daily_dungeon_room','conditions',
    'stage','stage_monster_array','reward_rule','level_number','random_reward','equip','item','game_settings','achievement')


def entry_bindings(apk,tables,formats):
    definitions={row['DungeonBattleId']:row['EntryMapClassId']for row in tables['daily_dungeon_battle']}
    components={};fragments=[]
    for name,pointer in apk.container('config_ec'):
        if '_part'not in name or '/Fight'in name or '/Action'in name:continue
        obj=pointer.deref();raw=obj.read().m_Script.encode('utf-8','surrogateescape')
        try:rows,prefix=unpack(raw)[0],False
        except Exception:rows,prefix=unpack(raw[2:])[0],True
        if not isinstance(rows,list):continue
        matched=[]
        for parent,entity,fields in rows:
            for kind,value in fields:
                if kind not in ('Common.StageBehStageDailyDungeonComponent','Common.StageBehStageDailyDungeonPrivateMapComponent'):continue
                if parent:raise ValueError('Resolve current dungeon entry inheritance: '+str(entity))
                body=formats.component(kind,value[2:]if prefix and value else value)
                stages=body.get('StageInfoList')or[body.get('StageBehInfo')]
                for stage in stages:
                    if stage:components.setdefault(entity,set()).add(stage['DungeonBattleId'])
                matched.append(dict(entity=entity,type=kind,fields=body))
        if matched:fragments.append(dict(address=name,source=apk.provenance(obj),payload_sha256=hashlib.sha256(raw).hexdigest(),components=matched))
    locations={};maps=[]
    for mid in sorted(set(definitions.values())):
        address='/mapinfowrap_'+str(mid)+'.g.bytes';obj=apk.asset('config_mapinfowrap',address)
        raw=obj.read().m_Script.encode('utf-8','surrogateescape');reader=Reader(raw);decoded=formats.read(reader,'MapInfoWrap')
        if reader.pos!=len(raw)or decoded['ClassId']!=mid:raise ValueError('Current dungeon map placement schema differs')
        maps.append(dict(map_id=mid,address=address,source=apk.provenance(obj),payload_sha256=hashlib.sha256(raw).hexdigest()))
        for region,rows in decoded['RegionInfos'].items():
            for row in rows:
                entity=row['DefSpawnEntityInfo']['ClassId']
                for did in components.get(entity,set()):
                    if definitions.get(did)!=mid:continue
                    if str(did)in locations:raise ValueError('Resolve multiple placed dungeon entrances: '+str(did))
                    locations[str(did)]=dict(entity=row['LoEntityId'],region=int(region),source_entity=entity,placement=row)
    return locations,fragments,maps


def recover(work):
    work=work_directory(work);source=OfficialSource();code=source.prepared_path/'official-code'
    prepared=ROOT/'assets/reference/official-map/current-resource-preparation-source-manifest.json'
    preparation=json.loads(prepared.read_bytes());table_path=source.prepared_path/'official-data/tables.json'
    raw=table_path.read_bytes()
    if preparation['manifest']!=source.version or preparation['apk_sha256']!=source.apk_sha256:
        raise ValueError('Current dungeon table preparation source differs')
    if hashlib.sha256(raw).hexdigest()!=preparation['table_payload']['sha256']or preparation['unresolved_tables']:
        raise ValueError('Complete the current table cache before migrating dungeon data')
    cache=json.loads(raw);tables={name:cache[name]for name in TABLES};del cache
    recorded={Path(row['path']).name:row for row in preparation['luban_inputs']};inputs=[identity(prepared),identity(table_path)]
    constructors=Constructors(code);mapping={m[2]:m[1]for m in re.finditer(r'new (Tb\w+)\(loader\("([^"]+)"\)\)',constructors.source('Tables'))}
    for name in TABLES:
        path=source.prepared_path/'official-data'/(name+'.g.bytes');row=recorded[path.name]
        if identity(path)['sha256']!=row['sha256']:raise ValueError('Current dungeon table bytes differ: '+name)
        decoded=constructors.table(path.read_bytes(),mapping[name])
        if json.loads(json.dumps(decoded))!=tables[name]:raise ValueError('Current constructor and decoded table cache differ: '+name)
        inputs.append(identity(path))
        print('Recovered current dungeon table',name,flush=True)
    stage_ids={row['StageId']for row in tables['daily_dungeon_room']if row['StageId']>0}
    stages={row['Id']:row for row in tables['stage']if row['Id']in stage_ids}
    if stages.keys()!=stage_ids:raise ValueError('A current dungeon room references a missing stage')
    game_ids={row['GameId']for row in stages.values()};formats=Formats(code);scenes={};fragments=[]
    with Apk.current()as apk:
        for name,pointer in apk.container('config_ec'):
            if not re.search(r'/FightStage_part\d+\.g\.bytes$',name):continue
            obj=pointer.deref();payload=obj.read().m_Script.encode('utf-8','surrogateescape')
            try:entities,prefix=unpack(payload)[0],False
            except Exception:entities,prefix=unpack(payload[2:])[0],True
            selected=[]
            for parent,entity,components in entities:
                if entity not in game_ids:continue
                if parent or str(entity)in scenes:raise ValueError('Resolve a current dungeon scene parent/duplicate: '+str(entity))
                scenes[str(entity)]={kind.removeprefix('Common.'):formats.component(kind,value[2:]if prefix and value else value)
                    for kind,value in components}
                selected.append(entity)
            if selected:fragments.append(dict(address=name,source=apk.provenance(obj),payload_sha256=hashlib.sha256(payload).hexdigest(),game_ids=selected))
        if game_ids!={int(key)for key in scenes}:raise ValueError('Recover missing current dungeon battle scenes: '+str(sorted(game_ids-{int(key)for key in scenes})))
        locations,entry_fragments,map_inputs=entry_bindings(apk,tables,formats)
    from npc_travel_language import language
    title_keys=['ui_daily_dungeon_item_title_without_difficulty_'+str(row['DungeonBattleId'])for row in tables['daily_dungeon_battle']]
    titles,language_inputs=language(title_keys,source=source)
    missing_titles=[key for key in title_keys if key not in titles]
    for row in tables['daily_dungeon_battle']:
        key='ui_daily_dungeon_item_title_without_difficulty_'+str(row['DungeonBattleId'])
        if key not in titles and any(value<50 for value in row['DifficultyList']):
            raise ValueError('Find the actual current public dungeon title: '+key)
    # Private route definitions have no entry-list title in the official raw
    # language files. Preserve that absence; never manufacture a translated name.
    titles={key:titles.get(key,'')for key in title_keys}
    code_paths=set(formats.sources.values())
    code_paths.add(code/'common-source/Common/LanguageUtils.cs')
    for name,text in constructors.sources.items():
        paths=[path for folder in ('Common','Common.LubanGen')if(path:=code/'common-source'/folder/(name+'.cs')).is_file()]
        matching=[path for path in paths if path.read_text('utf-8-sig')==text]
        if not matching:raise ValueError('Resolve the current constructor source: '+name)
        code_paths.add(matching[0])
    source.verify_code_files(sorted(code_paths))
    destination=work/'current-dungeon-data';destination.mkdir(parents=True,exist_ok=True)
    data=destination/'tables-and-scenes.json';data.write_text(json.dumps(dict(manifest=source.version,tables=tables,scenes=scenes,
        locations=locations,texts=titles),ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=inputs,official_code=[identity(path)for path in sorted(code_paths)],
        scene_fragments=fragments,entry_fragments=entry_fragments,map_inputs=map_inputs,language_inputs=language_inputs,
        missing_private_title_keys=missing_titles,unplaced_definitions=sorted({row['DungeonBattleId']for row in tables['daily_dungeon_battle']}-{int(key)for key in locations}),
        output=identity(data),generator=identity(Path(__file__).resolve()),
        scope='Current raw tables independently decoded with verified current constructors; exact EC scene fields, placed entrance identities and original language strings. Runtime mapping, rule compatibility, installation and gameplay validation remain pending.')
    (destination/'source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Recovered current dungeon inputs:',len(tables['daily_dungeon_battle']),'dungeons,',len(stage_ids),'stages and',len(scenes),'exact battle scenes.',flush=True)
    return proof


def verify(work):
    from conversion_provenance import verify_recorded_source
    work=work_directory(work);folder=work/'current-dungeon-data';proof=json.loads((folder/'source-manifest.json').read_bytes())
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Recovered dungeon source differs')
    verify_recorded_source(proof['generator'])
    for row in proof['inputs']+proof['official_code']+[proof['output']]:
        if identity(ROOT/row['path'])!=row:raise ValueError('Recovered dungeon input changed: '+row['path'])
    source.verify_code_files([ROOT/row['path']for row in proof['official_code']])
    with Apk.current()as apk:
        for row in proof['scene_fragments']:
            obj=apk.asset('config_ec',row['address']);raw=obj.read().m_Script.encode('utf-8','surrogateescape')
            if hashlib.sha256(raw).hexdigest()!=row['payload_sha256']or apk.provenance(obj)!=row['source']:
                raise ValueError('Current dungeon scene fragment differs')
        for row in proof.get('entry_fragments',[])+proof.get('map_inputs',[]):
            obj=apk.asset('config_mapinfowrap'if 'map_id'in row else'config_ec',row['address']);raw=obj.read().m_Script.encode('utf-8','surrogateescape')
            if hashlib.sha256(raw).hexdigest()!=row['payload_sha256']or apk.provenance(obj)!=row['source']:
                raise ValueError('Current dungeon entrance source differs')
        for name,row in proof.get('language_inputs',{}).items():
            raw=apk.reader.read('WwiseBnk',name).data
            if raw is None or hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Current dungeon language source differs')
    print('Verified current dungeon tables, constructor inputs and exact EC scene payloads.',flush=True)
    return proof


def stage(work):
    from prepare_dungeons_runtime import build_payload
    work=work_directory(work);folder=work/'current-dungeon-data';proof=verify(work)
    source=json.loads((ROOT/proof['output']['path']).read_bytes());tables=source['tables']
    payload=build_payload(dict(tables=tables,texts=source['texts'],locations=source['locations']),tables,
        dict(stages=source['scenes'],formations=tables['stage_monster_array']['InfoDict']),source['manifest'])
    output=folder/'dungeons-runtime.json'
    output.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
    current=ROOT/'unity/Assets/Game/Resources/Dungeons/dungeons-runtime.json';previous=json.loads(current.read_bytes())
    retired={name:sorted({row['id']for row in previous[name]}-{row['id']for row in payload[name]})
        for name in ('dungeons','maps','rooms','stages','formations','conditions')}
    binding=ROOT/'unity/Assets/Game/Runtime/Offline/World/OfflineDailyDungeonSession.cs'
    text=binding.read_text('utf-8-sig')
    old='data.dungeons.Length != 76 || data.maps.Length != 136 || data.rooms.Length != 1804'
    new='data.manifest != "911_156995" || data.dungeons.Length != 90 || data.maps.Length != 163 || data.rooms.Length != 2173'
    if old not in text and new not in text:raise ValueError('Review changed dungeon catalog validation')
    text=text.replace(old,new).replace('data.randomEquipmentPools.Length != 220','data.randomEquipmentPools.Length != 252')
    staged=folder/'OfflineDailyDungeonSession.cs';staged.write_bytes(text.replace('\r\n','\n').replace('\n','\r\n').encode())
    outputs=[dict(path=current.relative_to(ROOT).as_posix(),staged=identity(output),previous=identity(current)),
        dict(path=binding.relative_to(ROOT).as_posix(),staged=identity(staged),previous=identity(binding))]
    sidecars,sidecar_inputs=stage_sidecars(folder,source,payload)
    outputs.extend(sidecars)
    result=dict(manifest=source['manifest'],recovery=identity(folder/'source-manifest.json'),output=identity(output),
        previous_output=identity(current),runtime=dict(original=identity(binding),staged=identity(staged)),
        mapper=identity(ROOT/'scripts/prepare_dungeons_runtime.py'),generator=identity(Path(__file__).resolve()),
        outputs=outputs,sidecar_inputs=sidecar_inputs,retired_ids=retired,
        scope='Exact current dungeon runtime mapping, leaderboard/achievement/private-route bindings and selected-source guards staged for rules, save and actual affected-flow validation; installation remains pending.')
    (folder/'runtime-source-manifest.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Staged current dungeon runtime data and source guard; retired keys:',{name:len(rows)for name,rows in retired.items()},flush=True)
    return result


def stage_sidecars(folder,source,payload):
    from npc_travel_language import language
    from prepare_daily_dungeon_achievement_runtime import count_parameter
    official=OfficialSource();code=official.prepared_path/'official-code';tables=source['tables'];outputs=[]
    inputs=[identity(ROOT/'scripts/prepare_daily_dungeon_achievement_runtime.py')]
    def write(name,data):
        target=ROOT/'unity/Assets/Game/Resources/Dungeons'/name;staged=folder/name
        staged.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        outputs.append(dict(path=target.relative_to(ROOT).as_posix(),staged=identity(staged),previous=identity(target)))
    levels=[dict(dungeonId=row['DungeonBattleId'],difficulty=int(difficulty),grades=grades)
        for row in tables['daily_dungeon_battle']for difficulty,grades in row['TopRecordGradeTypeDict'].items()]
    write('daily-dungeon-leaderboards.json',dict(manifest=source['manifest'],levels=levels))
    old_private=ROOT/'unity/Assets/Game/Resources/Dungeons/private-routes.json';private=json.loads(old_private.read_bytes())
    inputs.append(identity(old_private));maps={row['id']:row for row in payload['maps']};rooms={row['id']:row for row in payload['rooms']}
    stages={row['id']:row for row in payload['stages']};dungeons={row['id']:row for row in payload['dungeons']};routes=[]
    for selected in private['routes']:
        definition=dungeons[selected['dungeonId']];difficulty=next(row for row in definition['difficulties']if row['difficulty']==selected['difficulty'])
        grid=maps[difficulty['mapGroupId']];selected_rooms=[rooms[id]for id in grid['roomArray']if id]
        terminal,=[row for row in selected_rooms if not row['nextRoomIds']]
        previous,=[row for row in selected_rooms if terminal['id']in row['nextRoomIds']]
        if not stages[previous['stageId']]['waveArrayIds']:raise ValueError('Resolve the original private route final battle')
        routes.append(dict(dungeonId=selected['dungeonId'],difficulty=selected['difficulty'],requiredBattleRoomId=previous['id'],terminalRoomType=terminal['type']))
    write('private-routes.json',dict(manifest=source['manifest'],privateDifficulty=private['privateDifficulty'],routes=routes))
    achievements=[]
    for row in sorted(tables['achievement'],key=lambda row:row['Id']):
        if row['Group']!=39 or row['AchievementType']!=22:continue
        achievements.append(dict(Id=row['Id'],RequiredCount=count_parameter(row['CompleteParams']),CycleIncrement=count_parameter(row['CycleIncrementParams']),
            CycleCount=row['CycleCount'],Rewards=[dict(ItemId=int(k),Count=v)for k,v in sorted(row['Reward'].items(),key=lambda pair:int(pair[0]))]))
    if len(achievements)!=8:raise ValueError('Review the current dungeon claim achievement membership')
    write('daily-dungeon-achievements.json',dict(Manifest=source['manifest'],Group=39,AchievementType=22,Rows=achievements))
    def enum(name):
        path=code/'common-source/Common'/(name+'.cs');text=path.read_text('utf-8-sig');result={};next_id=0
        for declaration in text.split('{',1)[1].rsplit('}',1)[0].split(','):
            match=re.fullmatch(r'\s*(\w+)(?:\s*=\s*(-?\d+))?\s*',declaration)
            if not match:raise ValueError('Decode the actual current enum: '+name)
            next_id=int(match[2])if match[2]else next_id;result[match[1]]=next_id;next_id+=1
        inputs.append(identity(path));return result
    difficulties=enum('DailyDungeonDifficulty');grades=enum('BattleResultGradeType');gifts=[];indexes={};names={}
    for row in sorted(tables['achievement'],key=lambda row:row['Id']):
        if row['AchievementType']!=57:continue
        group=re.fullmatch(r"\{DungeonId:(\d+),Difficulty:'(\w+)',RangeType:'Domain'\}",row['GroupParams'])
        complete=re.fullmatch(r"\{GradeType:'(\w+)',Count:(\d+)\}",row['CompleteParams'])
        if group is None or complete is None or row['CycleCount']or row['CycleIncrementParams']:
            raise ValueError('Decode the actual current leaderboard achievement parameters')
        index=indexes.get(row['Group'],0);indexes[row['Group']]=index+1
        gifts.append(dict(Id=(index<<12)|row['Group'],SourceId=row['Id'],Group=row['Group'],DungeonId=int(group[1]),Difficulty=difficulties[group[2]],
            Grade=grades[complete[1]],RequiredCount=int(complete[2]),Rewards=[dict(ItemId=int(k),Count=v)for k,v in row['Reward'].items()]))
        names[gifts[-1]['Id']]=('ui_daily_dungeon_item_title_'+group[1]+'_'+group[2],complete[1])
    title_key='ui_achievement_content_DailyDungeonGradeTop'
    texts,language_inputs=language({title_key}|{name for name,grade in names.values()},source=official)
    if title_key not in texts:raise ValueError('Recover the current leaderboard achievement title template')
    active={(row['dungeonId'],row['difficulty'])for row in levels};missing=[]
    for row in gifts:
        key,grade=names[row['Id']]
        if key not in texts:
            missing.append(key)
            if(row['DungeonId'],row['Difficulty'])in active:raise ValueError('Recover the current active leaderboard gift title: '+key)
        row['Title']=texts[title_key].format(texts[key],grade)if key in texts else None
    old_gifts=json.loads((ROOT/'unity/Assets/Game/Resources/Dungeons/daily-dungeon-top-achievements.json').read_bytes())
    previous_ids={row['SourceId']:row['Id']for row in old_gifts['Rows']}
    if any(row['SourceId']in previous_ids and row['Id']!=previous_ids[row['SourceId']]for row in gifts):
        raise ValueError('Preserve existing saved leaderboard gift identities when migrating current groups')
    write('daily-dungeon-top-achievements.json',dict(Manifest=source['manifest'],AchievementType=57,Rows=gifts))
    replacements={
        'OfflineDailyDungeonModule.cs':(('configuration.manifest != "884_156692"','configuration.manifest != "911_156995"'),
            ('string.IsNullOrWhiteSpace(document.manifest)','document.manifest != "911_156995"')),
        'DailyDungeonAchievementRules.cs':(('ExpectedManifest = "854_156383"','ExpectedManifest = "911_156995"'),),
        'DailyDungeonModule.LeaderboardGifts.cs':(('document?.Manifest != "884_156692"','document?.Manifest != "911_156995"'),)}
    for name,pairs in replacements.items():
        target=ROOT/'unity/Assets/Game/Runtime/Offline/World'/name;text=target.read_text('utf-8-sig')
        for before,after in pairs:
            if before not in text and after not in text:raise ValueError('Review changed dungeon source guard: '+name)
            text=text.replace(before,after)
        if name=='DailyDungeonAchievementRules.cs':
            template=ROOT/'scripts/templates/CurrentDailyDungeonAchievementExpansion.cs'
            expansion=template.read_text('utf-8-sig')
            if '            DailyDungeonAchievementDefinition[] seeds ='in text:
                start=text.index('            DailyDungeonAchievementDefinition[] seeds =')
                end=text.index('            if (result.Count < 5',start)
                text=text[:start]+'            var result = ExpandCurrentRows(rows);\n'+text[end:]
                text=text.replace('        public IReadOnlyList<DailyDungeonAchievementMilestone> Visible(',expansion+'\n\n        public IReadOnlyList<DailyDungeonAchievementMilestone> Visible(')
            elif expansion not in text:raise ValueError('Review the independently changed current achievement expansion')
            inputs.append(identity(template))
        staged=folder/name;staged.write_bytes(text.replace('\r\n','\n').replace('\n','\r\n').encode())
        outputs.append(dict(path=target.relative_to(ROOT).as_posix(),staged=identity(staged),previous=identity(target)))
    code_inputs=[code/'common-source/Common'/(name+'.cs')for name in ('DailyDungeonDifficulty','BattleResultGradeType','LanguageUtils',
        'AchievementTaskDailyDungeonGradeTop','AchievementDataDailyDungeonGradeTop','AchievementDataKeyDailyDungeonGradeTop',
        'AchievementDataDailyDungeonGetRewardCount','AchievementTaskDailyDungeonGetRewardCount','AchievementRawInfoParser','AchievementSegment','AchievementInfo')]
    official.verify_code_files(code_inputs);inputs.extend(identity(path)for path in code_inputs)
    return outputs,dict(files=inputs,language=language_inputs,missing_inactive_titles=sorted(set(missing)),
        private_route_scope='Retain the configured single-player private route selection and recover its terminal/battle identities from the current maps; no new private-route gameplay is enabled.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--verify',action='store_true');parser.add_argument('--stage',action='store_true');args=parser.parse_args()
    (verify if args.verify else stage if args.stage else recover)(args.work.resolve())
