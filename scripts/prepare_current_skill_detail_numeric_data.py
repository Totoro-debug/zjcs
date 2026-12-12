"""Recover exact current NPC skill-preview graph and numeric inputs for the shared calculator."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import msgpack
from official_apk import Apk,ROOT
from official_ec_codec import Formats
from official_map_codec import unpack
from official_tables import Constructors
from prepare_current_battle_hud import identity,work_directory
from prepare_unity_character_catalog import decode_level_props


TABLES=('entity_prop','entity_prop_group_level','summon_monster_fix_prop','summon_monster_add_prop',
        'summon_rank_additive_factor','level_prop_default_value','prop_cfg','system_level_limit')
COMPONENTS={'FightSkillComponent','FightStatusComponent','FightHitSummonComponent','FightHitChainedComponent',
            'FightHitCustomTargetComponent','FightHitRandomTargetComponent','FightHitRandomPickComponent'}


def stage(work):
    work=work_directory(work);folder=work/'current-skill-detail-numeric-data';folder.mkdir(exist_ok=True)
    selection_path=work/'current-npc-skill-details/detail-data.json';selection=json.loads(selection_path.read_bytes())
    with Apk.current()as apk:
        if selection['manifest']!=apk.version:raise ValueError('Use the current selected skill snapshot')
        code=apk.source.prepared_path/'official-code';constructors=Constructors(code);formats=Formats(code)
        mapping={name:kind for kind,name in re.findall(r'new (Tb\w+)\(loader\("([^"]+)"\)\)',constructors.source('Tables'))}
        inputs={};tables={}
        def record(key,obj,raw):
            inputs[key]=dict(source=apk.provenance(obj),payload_sha256=hashlib.sha256(raw).hexdigest(),object_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest())
        for name in TABLES:
            obj=apk.asset('config_luban','/'+name+'.g.bytes');raw=obj.read().m_Script.encode('utf-8','surrogateescape')
            tables[name]=constructors.table(raw,mapping[name]);record(name,obj,raw)
            print('Decoded current detail numeric table:',name,flush=True)
        obj=apk.asset('config_ec','/SkillLiteInfoPack.g.bytes');raw=obj.read().m_Script.encode('utf-8','surrogateescape')
        lite=msgpack.unpackb(raw,raw=False,strict_map_key=False)
        if len(lite)!=1 or not isinstance(lite[0],dict)or any(not isinstance(row,list)or len(row)!=1 or not isinstance(row[0],int)for row in lite[0].values()):
            raise ValueError('Resolve the current SkillLiteInfoPack element schema')
        elements={str(row['EcEntityId']):lite[0].get(row['EcEntityId'],[0])[0]for row in selection['skills']}
        record('skill_lite_info',obj,raw)
        obj=apk.asset('config_luban_ec','/ecentity_file_index.g.bytes');raw=obj.read().m_Script.encode('utf-8','surrogateescape')
        index=constructors.table(raw,'TbEcEntityFileIndexInfo')['EntityFileIndex'];record('entity_file_index',obj,raw)
        files={}
        for name,ids in index.items():
            for key in ids:
                if key in files:raise ValueError('Ambiguous current common EC entity location: '+str(key))
                files[key]=name
        fragments={};decoded={};locations={};unavailable=set();component_classes={};declarations={};aliases={}
        def component_base(name,arity=0,chain=()):
            simple=name.removeprefix('Common.')
            signature=(simple,arity)
            if signature in chain:raise ValueError('Cyclic current component inheritance: '+str(chain+(signature,)))
            if signature in component_classes:return component_classes[signature]
            if arity==0 and simple in COMPONENTS:component_classes[signature]=simple;return simple
            path=code/'common-source/Common'/(simple+'.cs')
            if not path.is_file():component_classes[signature]=None;return None
            text=path.read_text('utf-8-sig');declarations[simple]=path
            matches=list(re.finditer(r'public (?:(?:abstract|sealed|partial) )*class '+re.escape(simple)+r'(?:<([^>]+)>)?\s*:\s*([\w.]+)(?:<([^>]+)>)?',text))
            matches=[m for m in matches if (len(m[1].split(','))if m[1]else 0)==arity]
            if len(matches)>1:raise ValueError('Ambiguous current component class declaration: '+str(signature))
            match=matches[0]if matches else None
            base=component_base(match[2],len(match[3].split(','))if match[3]else 0,chain+(signature,))if match else None
            component_classes[signature]=base;return base
        def entity(key):
            if key in decoded:return decoded[key]
            if key not in files:
                unavailable.add(key);return None
            name=files[key]
            if name not in fragments:
                obj=apk.asset('config_ec','/'+name+'.g.bytes');raw=obj.read().m_Script.encode('utf-8','surrogateescape')
                try:rows=unpack(raw)[0];prefix=False
                except Exception:rows=unpack(raw[2:])[0];prefix=True
                grouped={}
                for _,number,components in rows:
                    if number in grouped:raise ValueError('Duplicate current EC entity in indexed fragment')
                    grouped[number]=components
                fragments[name]=(grouped,prefix);record('EC/'+name,obj,raw)
            grouped,prefix=fragments[name]
            if key not in grouped:raise ValueError('Official EC file index points to a fragment without the entity: '+str(key))
            result={}
            for kind,payload in grouped[key]:
                simple=component_base(kind)
                if simple is None:continue
                if simple in result:raise ValueError('Review multiple assignable current view components on entity '+str(key))
                if simple!=kind.removeprefix('Common.'):aliases[kind]=simple
                result[simple]=formats.component(kind,payload[2:]if prefix and payload else payload)
            decoded[key]=result;locations[key]=name;return result
        # Follow only the original view-entity and sub-hit provider paths used by
        # PropConfigUtils, retaining their source component order and payloads.
        closed=set();summons=set()
        def visit(key):
            if key in closed:return
            closed.add(key);value=entity(key)
            if value is None:return
            for kind,fields in value.items():
                if kind=='FightSkillComponent':children=fields.get('HitList')or[]
                elif kind=='FightHitChainedComponent':children=fields.get('NextHitList')or[]
                elif kind in ('FightHitCustomTargetComponent','FightHitRandomTargetComponent','FightHitRandomPickComponent'):children=fields.get('HitList')or[]
                else:children=[]
                for child in children:visit(child['ClassId'])
                if kind=='FightHitSummonComponent':
                    config=fields.get('SummonCfg')
                    if not config:continue
                    if config['_type']not in ('FightHitSummonPetCfg','FightHitSummonMonsterCfg','FightHitSummonVoodooDollCfg'):continue
                    number=config.get('SummonId',0)
                    if number<=0 and config['_type']=='FightHitSummonMonsterCfg':
                        for pool in (config.get('SummonPoolSetting')or{}).get('SummonPools')or[]:
                            number=(pool.get('SummonPoolCfg')or{}).get('SummonId',0)
                            if number>0:break
                    if number>0:summons.add(number)
        for row in selection['skills']:
            for key in row['ViewPropEntities']or[]:visit(key)
        properties=[row for row in tables['entity_prop']if row['EntityId']in decoded]
        fixed=[row for row in tables['summon_monster_fix_prop']if row['EntityId']in summons]
        additive=[row for row in tables['summon_monster_add_prop']if row['ClassId']in summons]
        group_ids={row['GroupLevelPropId']for row in properties+fixed}
        group_ids.update(row['PassiveGroupLevelPropId']for row in selection['skills'])
        groups=[row for row in tables['entity_prop_group_level']if row['GroupId']in group_ids]
        prop_ids={row['LevelPropId']for row in groups}
        prop_ids.update(row['RankPropId']for row in properties+fixed)
        prop_ids.update(row[key]for row in selection['skills']for key in ('PassiveRankPropId','PassiveRankFactorId'));prop_ids.discard(0)
        blob=apk.reader.read('WwiseBnk','wwisebnk_assets_config_binary_level_prop_g_bytes.rawfile')
        values=decode_level_props(blob.data,prop_ids,include_zero=True)
        inputs['level_prop_binary']=dict(source=dict(blob.provenance),payload_sha256=hashlib.sha256(blob.data).hexdigest())
        for default in tables['level_prop_default_value']:
            if str(default['ClassId'])not in values:continue
            for row in values[str(default['ClassId'])]['rows'].values():
                for prop in default['PropTypes']:row.setdefault(str(prop),default['DefaultValue'])
        paths=list(formats.sources.values())+list(declarations.values())
        for name,text in constructors.sources.items():
            if not text:continue
            path=code/'common-source/Common'/(name+'.cs')
            if not path.is_file()or name in ('Pos2d','Vector2','Vector3'):path=code/'common-source/Common.LubanGen'/(name+'.cs')
            paths.append(path)
        paths.extend(code/'common-source/Common'/(name+'.cs')for name in ('EcDataCenterParser','BattleFormulaHandler',
            'GroupLevelPropCfg','EntityPropGroupLevelInfoParser','LevelPropParser','LevelPropDefaultValueParser',
            'FightHitRandomPickComponent','FightHitRandomTargetComponent','FightHitCustomTargetComponent','FightHitChainedComponent',
            'SkillLiteInfo','SkillLiteInfoPack','SkillLiteInfoPackParser','FormulaHandler','EcEntity'))
        paths.append(code/'common-source/PropConfigUtils.cs');paths=sorted(set(paths));apk.source.verify_code_files(paths)
        output=folder/'numeric-data.json';payload=dict(manifest=apk.version,skills=selection['skills'],skill_entity_elements=elements,
            entities={str(key):value for key,value in sorted(decoded.items())},entity_locations=locations,
            unavailable_view_or_subhit_entities=sorted(unavailable),assignable_component_aliases=aliases,summon_ids=sorted(summons),props=values,
            tables=dict(entity_prop=properties,entity_prop_group_level=groups,summon_monster_fix_prop=fixed,
                summon_monster_add_prop=additive,summon_rank_additive_factor=tables['summon_rank_additive_factor'],
                level_prop_default_value=tables['level_prop_default_value'],prop_cfg=tables['prop_cfg'],system_level_limit=tables['system_level_limit']))
        output.write_bytes((json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n').encode())
        proof=dict(manifest=apk.version,apk_sha256=apk.source.apk_sha256,generator=identity(Path(__file__).resolve()),
            selection=identity(selection_path),inputs=inputs,code=[identity(path)for path in paths],output=identity(output),
            scope='Exact current NPC skill-preview view/sub-hit graph, numeric groups, level-property rows and defaults staged only. '
                  'Missing common-entity lookups are recorded as the original parser returns null; they are not fabricated. '
                  'Current arithmetic/reference comparisons and runtime binding remain required before replacing installed numeric providers.')
        (folder/'source-manifest.json').write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').encode())
        print('Staged current detail numeric inputs:',len(decoded),'view/sub-hit entities,',len(values),'level-property classes.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',required=True,type=Path);stage(p.parse_args().work.resolve())
