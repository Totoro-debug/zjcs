"""Stage verified current mount bindings and the production combat assembly."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import uuid
from official_apk import ROOT
from official_source import OfficialSource
from npc_travel_language import language
from prepare_current_battle_hud import identity,work_directory
from validation_assemblies import stage_runtime_modules
from prepare_current_hud_images_validation import copy_asset_closure

RESOURCE=ROOT/'unity/Assets/Official/Combat/Speed/Resources/Combat/Speed/native-mount.json'
RECEIPT=ROOT/'assets/reference/battle-hud/current-native-speed-integration-source-manifest.json'
RUNTIME=ROOT/'unity/Assets/Game/Runtime/Presentation/Combat'
SOURCES=['OfficialBattleNativeSpeed.cs','OfficialBattleNativeSpeedLayout.cs','OfficialBattleSpeedFightHost.cs',
    'OfficialBattleHudView.cs','OfficialBattleRuntimeController.cs','OfficialBattleHudCatalog.cs','Zjcs.Presentation.Combat.asmdef']


def retire_legacy_speed():
    base=ROOT/'unity/Assets/Official/Combat/HUD';game=ROOT/'unity/Assets/Game/Resources/Combat'
    original=base/'panels.json';runtime=base/'panels-runtime.json';source=base/'panels-runtime-source-manifest.json'
    graphics=game/'battle-hud-graphic-bindings.json';graphic_source=game/'battle-hud-graphic-bindings-source-manifest.json'
    paths=(original,runtime,source,graphics,graphic_source);data={p:json.loads(p.read_bytes())for p in paths}
    previous=[identity(p)for p in paths]
    data[original]['prefabs'].pop('speed',None)
    data[runtime]['prefabs']=[p for p in data[runtime]['prefabs']if p['key']!='speed']
    data[graphics]['bindings']=[b for b in data[graphics]['bindings']if b['prefab']!='speed']
    def encode(path):return (json.dumps(data[path],ensure_ascii=False,separators=(',',':'))+(''if path==original else '\r\n')).encode()
    outputs={p:encode(p)for p in (original,runtime,graphics)}
    data[source]['source_sha256']=hashlib.sha256(outputs[original]).hexdigest()
    data[source]['output_sha256']=hashlib.sha256(outputs[runtime]).hexdigest()
    speed_module=dict(key='speed',manifest=OfficialSource().version,resource='Combat/Speed/FightMainPanelSpeedUI')
    modules=data[source].get('native_modules',[])
    data[source]['native_modules']=[speed_module if r['key']=='speed' else r for r in modules]
    if not any(r['key']=='speed' for r in modules):data[source]['native_modules'].append(speed_module)
    data[graphic_source]['output_sha256']=hashlib.sha256(outputs[graphics]).hexdigest()
    outputs.update({p:encode(p)for p in (source,graphic_source)})
    return outputs,previous


def fingerprint(proof):
    return hashlib.sha256(json.dumps(proof,sort_keys=True).encode()).hexdigest()


def prepare(work,refresh=False):
    work=work_directory(work);source=OfficialSource();code=source.prepared_path/'official-code';panel_path=ROOT/'assets/reference/battle-hud/current-panel-source-manifest.json'
    panel=json.loads(panel_path.read_bytes())
    if panel['manifest']!=source.version or panel['apk_sha256']!=source.apk_sha256:raise ValueError('Current native panel source differs')
    slot,=[r for r in panel['assembly']if r.get('module_type')=='FightMainPanelSpeedModule']
    main,=[r for r in panel['prefabs']if r['name']=='FightMainPanel'];path=ROOT/main['output']
    if identity(path)['sha256']!=main['output_sha256']:raise ValueError('Current main panel recovery differs')
    data=json.loads(path.read_bytes());component,=[r for r in data['scripts']if r['type']=='FightMainPanelSyncRotateAnimation']
    rotation=data['documents'][str(component['nativeFileID'])]['MonoBehaviour']['mSpeed']
    slot_go,=[v['GameObject']for v in data['documents'].values()if v.get('GameObject',{}).get('m_Name')=='LeftBtnListGo']
    grid,=[data['documents'][str(v['component']['fileID'])]['MonoBehaviour']for v in slot_go['m_Component']if 'MonoBehaviour'in data['documents'][str(v['component']['fileID'])]]
    if 'm_CellSize'not in grid:raise ValueError('Review the native speed slot layout type')
    grid={k:v for k,v in grid.items()if k not in ('m_GameObject','m_Script','m_CorrespondingSourceObject','m_PrefabAsset','m_PrefabInstance','m_EditorClassIdentifier','m_EditorHideFlags','m_ObjectHideFlags','m_Name')}
    const_path=code/'common-source/Common/FightConst.cs';raw=const_path.read_text('utf-8-sig')
    match=re.search(r'public static readonly float sMaxSpeed = ([\d.]+)f;',raw)
    if not match:raise ValueError('Review current speed maximum')
    err_path=code/'common-source/Common/ErrCode.cs';err=err_path.read_text('utf-8-sig')
    if not re.search(r'public const int TEAM_PLAYER_NOT_LEADER = 6105;',err):raise ValueError('Review the current member restriction error identity')
    texts,languages=language(['TEAM_PLAYER_NOT_LEADER'],source)
    binding=dict(SlotPath=slot['slot_path'],SlotGridJson=json.dumps(grid),RotationSpeed=rotation,MaxSpeed=float(match[1]),MemberErrorText=texts['TEAM_PLAYER_NOT_LEADER'])
    outputs={RESOURCE:(json.dumps(binding,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode()}
    guid=uuid.uuid5(uuid.NAMESPACE_URL,'zjcs:current-native-speed-mount').hex
    outputs[Path(str(RESOURCE)+'.meta')]=('fileFormatVersion: 2\r\nguid: '+guid+'\r\nTextScriptImporter:\r\n  externalObjects: {}\r\n  userData:\r\n  assetBundleName:\r\n  assetBundleVariant:\r\n').encode()
    retired,previous=retire_legacy_speed();outputs.update(retired)
    rows=[]
    for path,value in outputs.items():
        target=work/'native-speed-integration-staged'/path.relative_to(ROOT);target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(value)
        rows.append(dict(path=path.relative_to(ROOT).as_posix(),staged=target.relative_to(ROOT).as_posix(),sha256=hashlib.sha256(value).hexdigest()))
    project=work/'movement-effects-unity'
    seeds=[p for directory in ('StageStatusUI','RoundUI','HUD/Resources','Boss/Resources') for p in (ROOT/'unity/Assets/Official/Combat'/directory).rglob('*') if p.is_file() and p.suffix!='.meta']
    seeds.extend(p for p in (ROOT/'unity/Assets/Game/Resources/Combat').glob('battle-*.json'))
    if refresh:
        previous_proof=json.loads((work/RECEIPT.name).read_bytes())
        dependencies=[ROOT/r['path']for r in previous_proof['resources']]
        for row in previous_proof['resources']:
            if identity(ROOT/row['path'])!=row:raise ValueError('Restage changed dependency: '+row['path'])
    else:dependencies=copy_asset_closure(project,seeds)
    selected=stage_runtime_modules(project,ROOT/'unity/Assets/Game/Runtime',['Zjcs.Presentation.Combat'])
    for row in rows:
        target=project/Path(row['path']).relative_to('unity');target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/row['staged'],target)
    validation=project/'Assets/Game/Validation/CurrentNativeSpeedIntegration';validation.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(ROOT/'scripts/fixtures/current_native_speed_integration_validation.cs',validation/'CurrentNativeSpeedIntegrationValidationRunner.cs')
    (validation/'CurrentNativeSpeedIntegrationValidation.asmdef').write_text(json.dumps(dict(name='CurrentNativeSpeedIntegrationValidation',references=[
        'Zjcs.Presentation.Combat','Zjcs.Combat.Official','Zjcs.Official.BattleSpeedUI','Zjcs.Official.BattleHudUI','Zjcs.Official.ProfessionUI',
        'Zjcs.Official.WorldUI','Zjcs.Official.SystemMessages','Zjcs.Offline.Progression','Zjcs.Offline.State','Unity.ugui','Unity.TextMeshPro']),indent=2)+'\n',encoding='utf-8')
    editor=project/'Assets/Editor';text=(ROOT/'scripts/fixtures/current_native_speed_integration_editor.cs').read_text('utf-8-sig')
    (editor/'CurrentNativeSpeedIntegrationValidation.cs').write_text(text,encoding='utf-8')
    definition=editor/'RoundUiValidation.asmdef';data=json.loads(definition.read_bytes());data['references']=sorted(set(data['references'])|{'CurrentNativeSpeedIntegrationValidation'})
    definition.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    (work/'native-speed-integration-result.json').write_text(json.dumps(dict(passed=False,error='Awaiting actual main HUD and native speed integration.'))+'\n',encoding='utf-8')
    proof=dict(manifest=source.version,apk_sha256=source.apk_sha256,inputs=[identity(panel_path),identity(ROOT/main['output']),identity(const_path),identity(err_path)],
        languages=languages,outputs=rows,generator=identity(Path(__file__).resolve()),slot=slot,rotation_component=component,
        runtime=[identity(RUNTIME/name)for name in SOURCES],fixture=identity(ROOT/'scripts/fixtures/current_native_speed_integration_validation.cs'),
        editor=identity(ROOT/'scripts/fixtures/current_native_speed_integration_editor.cs'),
        resources=[identity(p)for p in sorted(dependencies)],
        previous_outputs=previous,
        scope='Current native speed module bound to the production main HUD, local battle controller, profile history and current system-message panel. Other main-HUD modules retain their own migration scope.')
    proof['resources']=[r for r in proof['resources']if r['path']not in {p.relative_to(ROOT).as_posix()for p in outputs}]
    (work/'current-native-speed-integration-source-manifest.json').write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (work/'native-speed-integration-input-sha256.txt').write_text(fingerprint(proof),encoding='utf-8')
    print('Prepared native speed production assembly:',len(selected),'assemblies; original slot:',binding['SlotPath'],flush=True)
    return proof


def check(proof):
    from conversion_provenance import verify_recorded_source
    source=OfficialSource()
    if proof['manifest']!=source.version or proof['apk_sha256']!=source.apk_sha256:raise ValueError('Current integration source differs')
    verify_recorded_source(proof['generator']);verify_recorded_source(proof['fixture']);verify_recorded_source(proof['editor'])
    for row in proof.get('scene_lifetime',{}).get('inputs',[]):verify_recorded_source(row)
    for row in proof['inputs']+proof['runtime']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Current integration input differs: '+row['path'])


def activate(work):
    work=work_directory(work);proof=json.loads((work/RECEIPT.name).read_bytes());check(proof)
    result=json.loads((work/'native-speed-integration-result.json').read_bytes())
    if not result.get('passed') or result.get('inputs')!=fingerprint(proof):raise ValueError('Complete the exact production native speed integration flow first')
    project=work/'movement-effects-unity'
    for row in proof['outputs']+proof['runtime']+proof['resources']:
        target=project/Path(row['path']).relative_to('unity')
        if identity(target)['sha256']!=row['sha256']:raise ValueError('Validated integration payload differs: '+row['path'])
    pending=[]
    for row in proof['outputs']:
        target=ROOT/row['path'];raw=(ROOT/row['staged']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Staged mount differs')
        if target.exists() and target.read_bytes()!=raw:
            old=next((r for r in proof['previous_outputs']if r['path']==row['path']),None)
            if old is None or identity(target)!=old:raise ValueError('Preserve changed integration payload: '+str(target))
        pending.append((target,raw))
    for target,raw in pending:
        target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
    proof['outputs']=[dict(path=r['path'],sha256=r['sha256'])for r in proof['outputs']]
    # Other modules own their dependency receipts and may evolve independently.
    proof.pop('resources')
    RECEIPT.write_bytes((json.dumps(proof,ensure_ascii=False,indent=2)+'\n').replace('\n','\r\n').encode());verify()


def verify():
    proof=json.loads(RECEIPT.read_bytes());check(proof)
    for row in proof['outputs']:
        if identity(ROOT/row['path'])!=row:raise ValueError('Installed mount differs: '+row['path'])
    print('Verified current native speed production bindings.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--work',type=Path)
    parser.add_argument('--activate',action='store_true');parser.add_argument('--verify',action='store_true');parser.add_argument('--refresh-code',action='store_true');args=parser.parse_args()
    if args.verify:verify()
    elif args.work is None:parser.error('--work is required')
    elif args.activate:activate(args.work.resolve())
    else:prepare(args.work.resolve(),args.refresh_code)
