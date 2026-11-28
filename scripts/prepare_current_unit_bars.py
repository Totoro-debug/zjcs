"""Recover every selected current unit bar from its real prefab and EC view bindings."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from official_apk import Apk,ROOT
from official_source import OfficialSource
from prepare_current_battle_hud import identity as file_identity,work_directory
from prepare_current_partner_native import PartnerNativeRecovery,identity,pointer

RECEIPT=ROOT/'assets/reference/battle-hud/current-unit-bars-source-manifest.json'
SOURCE=ROOT/'unity/Assets/Official/Combat/HUD/unit-bars.json'
RUNTIME=ROOT/'unity/Assets/Game/Resources/Combat/unit-bars-runtime.json'
RUNTIME_PROOF=ROOT/'unity/Assets/Game/Resources/Combat/unit-bars-runtime-source-manifest.json'


def digest_file(path):
    value=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):value.update(block)
    return value.hexdigest()


def select_index(work):
    from current_component_records import ComponentRecords
    source=OfficialSource();path=source.prepared_path/'native-conversion/component-fields-all/source-manifest.json'
    reader=ComponentRecords(path)
    selected=list(reader.selected(lambda name:any(value in name for value in (
        'BattleHpSpriteSlider','HpSliderEffect','GamePlayManagerConfig','SlicedFilledRender','ECViewDriver','GridLayout'))))
    if reader.metadata['manifest']!=source.version:raise ValueError('Component recovery uses a different source')
    receipt=dict(path=path.relative_to(ROOT).as_posix(),sha256=digest_file(path))
    (work/'current-unit-status-component-index.json').write_text(json.dumps(dict(
        manifest=source.version,source=receipt,records=selected),ensure_ascii=False)+'\n',encoding='utf-8')


class UnitBars:
    def __init__(self,work):
        self.work=work;self.source=OfficialSource();self.apk=Apk.current()
        index=json.loads((work/'current-unit-status-component-index.json').read_bytes())
        if index['manifest']!=self.source.version:raise ValueError('Unit bar component index source differs')
        self.rows=index['records'];self.used={};self.matrices={};self.sprites={}
        self.recovery=object.__new__(PartnerNativeRecovery)
        self.recovery.apk=self.apk;self.recovery.field_cache=self.source.prepared_path/'native-conversion/component-fields-all'
        self.recovery.cached={r['cab'].lower()+':'+r['path_id']:r for r in self.rows}
        self.recovery.typed={};self.recovery.schemas=None;self.recovery.schema_managed=None
        hud=json.loads((ROOT/'assets/reference/battle-hud/current-images-source-manifest.json').read_bytes())
        self.images={r['identity'].lower():r for r in hud['sprites']}

    def fields(self,obj):
        key=identity(obj);result=self.recovery.fields(obj)
        if key not in self.used:
            row=self.recovery.cached.get(key)
            self.used[key]=dict(identity=key,type=obj.type.name,raw_sha256=hashlib.sha256(obj.get_raw_data()).hexdigest(),source=self.apk.provenance(obj))
            if row:self.used[key]['fields']=dict(path=(self.recovery.field_cache/row['fields']).relative_to(ROOT).as_posix(),sha256=row['sha256'])
        return result

    def component(self,go,kind):
        values=[]
        for entry in go.read().m_Component:
            obj=entry.component.deref()
            if obj.type.name==kind:values.append(obj)
        if len(values)!=1:raise ValueError('Expected one '+kind+' on '+go.read().m_Name)
        return values[0]

    def matrix(self,transform):
        key=identity(transform)
        if key in self.matrices:return self.matrices[key]
        body=self.fields(transform);p=body['m_LocalPosition'];q=body['m_LocalRotation'];s=body['m_LocalScale']
        x,y,z,w=(q[c]for c in 'xyzw')
        r=np.array([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w),p['x']],
            [2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w),p['y']],
            [2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y),p['z']],[0,0,0,1]],dtype=float)
        r[:3,:3]=r[:3,:3]@np.diag([s[c]for c in 'xyz'])
        if body['m_Father']['m_PathID']:r=self.matrix(pointer(body['m_Father'],transform))@r
        self.matrices[key]=r;return r

    def go_matrix(self,go):
        return self.matrix(self.component(go,'Transform')).tolist()

    def sprite(self,obj):
        key=identity(obj)
        if key in self.sprites:return self.sprites[key]
        row=self.images.get(key)
        if row is None:raise ValueError('Current unit-bar Sprite has not been installed: '+key)
        self.fields(obj)
        if row['object_sha256']!=hashlib.sha256(obj.get_raw_data()).hexdigest():raise ValueError('Current unit-bar Sprite identity differs')
        asset=ROOT/row['path']
        if file_identity(asset)['sha256']!=row['sha256']:raise ValueError('Current unit-bar Sprite payload differs')
        expected=row['expected'];rect=expected['rect'];packed=row['atlas']['render_data']
        filename=Path(row['path']).name.removesuffix('.sprite.asset')+'.png'
        value=dict(file='res://assets/official/battle-hud/sprites/'+filename,name=expected['name'],
            width=rect['width'],height=rect['height'],border=[expected['border'][k]for k in 'xyzw'],ppu=expected['ppu'],
            rect_size=[rect['width'],rect['height']],trim_offset=[packed['textureRectOffset'][k]for k in 'xy'],
            trim_size=[packed['textureRect'][k]for k in ('width','height')],pivot=[expected['pivot'][k]for k in 'xy'])
        self.sprites[key]=value;return value

    def part(self,obj,role):
        data=self.fields(obj);go=pointer(data['m_GameObject'],obj)
        renderer=self.fields(self.component(go,'MeshRenderer'))
        return dict(name=go.read().m_Name,role=role,matrix=self.go_matrix(go),
            size=[data['mSize'][k]for k in 'xy'],color=data['mColor'],sprite=self.sprite(pointer(data['mSprite'],obj)),
            fill_mode=data['mFillMode'],fill_origin=data['mFillOrigin'],order=renderer['m_SortingOrder'])

    def build(self,row):
        objects=self.apk.objects(row['bundle']);cab=self.apk.env.get_cab(row['cab'])
        owner=cab.objects[int(row['path_id'])];data=self.fields(owner)
        effect=pointer(data['myEffectSlider'],owner);effect_fields=self.fields(effect)
        parts=[self.part(pointer(data[name],owner),name)for name in ('HpSlider','HpAddSlider','HpSubSlider')]
        parts.append(self.part(pointer(effect_fields['ShieldSlider'],effect),'ShieldSlider'))
        hp_go=pointer(self.fields(pointer(data['HpSlider'],owner))['m_GameObject'],pointer(data['HpSlider'],owner))
        hp_transform=self.component(hp_go,'Transform');hp_parent=pointer(self.fields(hp_transform)['m_Father'],hp_transform)
        backgrounds=[];views=[]
        for obj in objects:
            if obj.type.name=='SpriteRenderer':
                renderer=obj.read();go=renderer.m_GameObject.deref()
                if go.read().m_Name!='Bg':continue
                transform=self.component(go,'Transform');parent=transform.read().m_Father
                if parent.m_PathID and identity(parent.deref())==identity(hp_parent):backgrounds.append(obj)
            elif obj.type.name=='MonoBehaviour':
                key=identity(obj);record=self.recovery.cached.get(key)
                if record and record['type']=='ECViewDriver':
                    body=self.fields(obj)
                    refs={r['rid']:r for r in body.get('references',{}).get('RefIds',[])}
                    for reference in body['mECViews']:
                        entry=refs[reference['rid']];views.append((entry['type']['class'],entry['data'],obj))
        if len(backgrounds)!=1:raise ValueError('Expected one official health background in '+row['bundle'])
        obj=backgrounds[0];body=self.fields(obj);go=pointer(body['m_GameObject'],obj)
        parts.append(dict(name=go.read().m_Name,role='background',matrix=self.go_matrix(go),
            size=[body['m_Size'][k]for k in 'xy'],color=body['m_Color'],sprite=self.sprite(pointer(body['m_Sprite'],obj)),
            fill_mode=-1,fill_origin=0,order=body['m_SortingOrder']))
        status=None
        for name,body,view_owner in views:
            if name=='ECFightRoleResilienceView':
                if body['mResilienceObject']['m_PathID'] and body['mResilienceRender']['m_PathID']:
                    parts.append(self.part(pointer(body['mResilienceRender'],view_owner),'Resilience'))
            elif 'Resilience'in name:
                raise ValueError('Review current native resilience view fields: '+name+' '+str(body))
            if name=='ECFightRoleStatusDisplayView':
                if not body['mStatusItem']['m_PathID'] or not body['mStatusItemSlot']['m_PathID']:continue
                slot=pointer(body['mStatusItemSlot'],view_owner);slot_go=pointer(self.fields(slot)['m_GameObject'],slot)
                grids=[]
                for component in slot_go.read().m_Component:
                    obj=component.component.deref();record=self.recovery.cached.get(identity(obj))
                    if record and record['type'].endswith('GridLayoutGroup'):grids.append(obj)
                if len(grids)!=1:raise ValueError('Expected the native status grid')
                grid=self.fields(grids[0]);status=dict(matrix=self.matrix(slot).tolist(),columns=body['mMaxCountOfRow'],rows=body['mMaxRowCount'],
                    layout=dict(grid=dict(cell=[grid['m_CellSize'][k]for k in 'xy'])))
        match=re.search(r'_([0-9]+)\.bundle$',row['bundle'])
        if match is None:raise ValueError('Review the official entity resource identity: '+row['bundle'])
        return match[1],dict(parts=parts,duration=effect_fields['OnceUpdateDurationS'],status_layout=status)


def stage(work,limit=None):
    work=work_directory(work);source=UnitBars(work)
    try:
        rows=[r for r in source.rows if r['type']=='BattleHpSpriteSlider'];entities={};templates={}
        if limit:rows=rows[:limit]
        for row in rows:
            if row['bundle'].startswith('defaultpackage_share_'):
                source.apk.objects(row['bundle']);obj=source.apk.env.get_cab(row['cab']).objects[int(row['path_id'])]
                go=pointer(source.fields(obj)['m_GameObject'],obj)
                transform=source.component(go,'Transform')
                if go.read().m_Name!='HpBarGame' or source.fields(transform)['m_Father']['m_PathID']:
                    raise ValueError('Review the shared unit-bar prefab scope')
                templates[row['bundle']]=dict(reason='Shared standalone health-bar template; not a numeric EC entity resource',component=row)
                continue
            if re.search(r'_0template(?:[0-9]+x[0-9]+|fightnpc|petentity[0-9]+x[0-9]+)\.bundle$',row['bundle']):
                templates[row['bundle']]=dict(reason='Named size template; not a numeric EC entity resource',component=row)
                continue
            entity,value=source.build(row)
            if entity in entities:raise ValueError('Ambiguous native unit-bar entity '+entity)
            entities[entity]=value
            if len(entities)%25==0:print('Recovered current unit bars:',len(entities),'/',len(rows),flush=True)
        config,=[r for r in source.rows if r['type']=='GamePlayManagerConfig']
        path=source.recovery.field_cache/config['fields'];raw=path.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=config['sha256']:raise ValueError('Current faction fields changed')
        cfg=json.loads(raw);factions={name:cfg[name]for name in ('DefaultEffect','CharacterMeEffect','SpactatedCharacterEffect','FactionEffectDatas')}
        result=dict(entities=entities,factions=factions,templates=templates)
        (work/'current-unit-bars-staged.json').write_text(json.dumps(result,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf-8')
        (work/'current-unit-bars-objects.json').write_text(json.dumps(list(source.used.values()),ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print('Recovered',len(entities),'current unit-bar layouts.',flush=True)
        return result
    finally:source.apk.close()


def package(work):
    from battle_hud_data import build_unit_bars_runtime
    work=work_directory(work);source=OfficialSource()
    raw=(work/'current-unit-bars-staged.json').read_bytes();data=json.loads(raw)
    runtime=build_unit_bars_runtime(data,manifest=source.version)
    if len(runtime['entities'])!=593 or len(data['templates'])!=8:raise ValueError('Current unit prefab coverage differs')
    runtime['sourceSha256']=hashlib.sha256(raw).hexdigest()
    encoded=(json.dumps(runtime,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    manifest=dict(manifest=source.version,source_path=SOURCE.relative_to(ROOT/'unity').as_posix(),
        source_sha256=runtime['sourceSha256'],output_path=RUNTIME.relative_to(ROOT/'unity').as_posix(),
        output_sha256=hashlib.sha256(encoded).hexdigest())
    outputs=[]
    for path,body in ((SOURCE,raw),(RUNTIME,encoded),(RUNTIME_PROOF,(json.dumps(manifest,separators=(',',':'))+'\r\n').encode())):
        target=work/'unit-bars-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(body)
        outputs.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(body).hexdigest()))
    index=json.loads((work/'current-unit-status-component-index.json').read_bytes())
    index_source=index.get('source')
    if index_source is None:
        path=source.prepared_path/'native-conversion/component-fields-all/source-manifest.json'
        index_source=dict(path=path.relative_to(ROOT).as_posix(),sha256=digest_file(path))
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,component_index=index_source,
        objects=json.loads((work/'current-unit-bars-objects.json').read_bytes()),outputs=outputs,
        inputs=[file_identity(ROOT/name)for name in ('scripts/prepare_current_unit_bars.py','scripts/current_component_records.py','scripts/battle_hud_data.py',
            'assets/reference/battle-hud/current-images-source-manifest.json')],
        previous_outputs=[file_identity(path)for path in (SOURCE,RUNTIME,RUNTIME_PROOF)],
        scope='Current numeric entity health/shield/resilience parts, native renderer sorting, status slot layouts and faction colors; status icon catalog and other unit presentation remain separately sourced.')
    config,=[r for r in index['records']if r['type']=='GamePlayManagerConfig']
    config_path=source.prepared_path/'native-conversion/component-fields-all'/config['fields']
    config_input=file_identity(config_path)
    if config_input['sha256']!=config['sha256']:raise ValueError('The source faction configuration changed')
    proof['inputs'].append(config_input)
    (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Packaged all 593 current layouts; old output bytes will be replaced after Unity validation.',flush=True)
    return proof


def check_inputs(proof):
    from conversion_provenance import verify_recorded_source
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Unit layout official source changed')
    row=proof['component_index']
    if digest_file(ROOT/row['path'])!=row['sha256']:raise ValueError('The verified native component index changed')
    for row in proof['inputs']+proof.get('validation_inputs',[]):verify_recorded_source(row)
    for row in proof['objects']:
        if 'fields'in row:
            entry=row['fields']
            if digest_file(ROOT/entry['path'])!=entry['sha256']:raise ValueError('Recovered native unit fields changed: '+entry['path'])


def activate(work):
    from prepare_current_unit_bars_validation import fingerprint
    work=work_directory(work);proof=json.loads((work/RECEIPT.name).read_bytes());check_inputs(proof)
    result=json.loads((work/'unit-bars-result.json').read_bytes())
    if not result.get('passed') or result.get('inputs')!=fingerprint(proof):raise ValueError('Run the exact unit layout and Boss/speed regressions first')
    previous={r['path']:r for r in proof['previous_outputs']};pending=[]
    for row in proof['outputs']:
        path=ROOT/row['path'];staged=ROOT/row['staged'];validated=work/'movement-effects-unity'/Path(row['path']).relative_to('unity')
        for candidate in (staged,validated):
            if digest_file(candidate)!=row['sha256']:raise ValueError('Validated unit layout bytes changed: '+row['path'])
        if file_identity(path)!=previous[row['path']]:raise ValueError('Preserve independently changed unit layout: '+row['path'])
        pending.append((path,staged.read_bytes()))
    for path,raw in pending:path.write_bytes(raw)
    def write(path,data):path.write_bytes((json.dumps(data,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode())
    base=ROOT/'assets/reference/battle-hud'
    speed=base/'current-native-speed-integration-source-manifest.json';data=json.loads(speed.read_bytes())
    runtime={r['path']for r in proof['validation_inputs']if r['path'].startswith('unity/')}
    for row in data['runtime']:
        if row['path']in runtime:row.update(file_identity(ROOT/row['path']))
        elif file_identity(ROOT/row['path'])!=row:raise ValueError('Preserve independently changed speed runtime')
    write(speed,data)
    world=base/'world-damage-source-manifest.json';data=json.loads(world.read_bytes())
    for row in data.get('outputs',[])+data.get('runtime',[]):
        if row['path']in runtime:row.update(file_identity(ROOT/row['path']))
    write(world,data)
    fonts=base/'current-number-fonts-source-manifest.json';data=json.loads(fonts.read_bytes())
    for row in data['outputs']:
        if row['path']in runtime:row.update(file_identity(ROOT/row['path']))
    for row in data['consumer_receipts']:
        if row['path']in (speed.relative_to(ROOT).as_posix(),world.relative_to(ROOT).as_posix()):row.update(file_identity(ROOT/row['path']))
    write(fonts,data)
    boss=base/'current-boss-health-source-manifest.json';data=json.loads(boss.read_bytes())
    updated={r['path']for r in proof['outputs']}
    for row in data['integration']['resources']:
        if row['path']in updated:row.update(file_identity(ROOT/row['path']))
        elif file_identity(ROOT/row['path'])!=row:raise ValueError('Preserve an independently changed Boss resource')
    for row in data['consumer_receipts']:
        if row['path']in (speed.relative_to(ROOT).as_posix(),fonts.relative_to(ROOT).as_posix()):row.update(file_identity(ROOT/row['path']))
    write(boss,data)
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']]
    proof.pop('previous_outputs');proof['validation']=dict(passed=True,scope='All 593 production unit HUD layouts and current native Boss/speed/controller/profile regressions passed.')
    write(RECEIPT,proof);verify()
    from prepare_current_boss_health import verify as verify_boss
    from prepare_current_native_speed_integration import verify as verify_speed
    from prepare_current_number_fonts import verify as verify_fonts
    verify_speed();verify_fonts();verify_boss()


def verify():
    proof=json.loads(RECEIPT.read_bytes());check_inputs(proof)
    for row in proof['outputs']:
        if file_identity(ROOT/row['path'])!=row:raise ValueError('Installed current unit layout differs: '+row['path'])
    from battle_hud_data import build_unit_bars_runtime
    source=json.loads(SOURCE.read_bytes());runtime=build_unit_bars_runtime(source,manifest=proof['manifest'])
    runtime['sourceSha256']=digest_file(SOURCE)
    if runtime!=json.loads(RUNTIME.read_bytes()):raise ValueError('Installed unit runtime is inconsistent with its native layout')
    print('Verified all 593 current unit layouts and exact installed output bytes.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path);parser.add_argument('--limit',type=int)
    parser.add_argument('--package',action='store_true');parser.add_argument('--select-index',action='store_true')
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true')
    args=parser.parse_args()
    if args.verify:verify();raise SystemExit(0)
    if args.work is None:parser.error('--work is required')
    work=work_directory(args.work.resolve())
    if args.activate:activate(work)
    elif args.select_index:select_index(work)
    elif args.package:package(work)
    else:stage(work,args.limit)
