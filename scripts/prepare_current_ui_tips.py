"""Restore complete current animated UI tips and recover the original chat-tip clip."""
from official_source import current_version
import argparse,hashlib,json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from official_manifest import read_asset_manifest
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method
from prepare_current_island_npc_views import IslandNpcRecovery
from prepare_current_player_bubble_behaviour_assets import BehaviourBinding
from prepare_current_partner_native import documents
from native_spine_assets import sha,identity
from home_native_prefab import restore_original_empty_values
from home_native_assets import write_staged_assets,verify_staged_asset_references,install_staged_assets

RECEIPT=ROOT/'assets/reference/official-map/current-ui-tips-source-manifest.json'
DEST=ROOT/'unity/Assets/Game/Runtime/Official/UiTips'
ASSETS=ROOT/'unity/Assets/Official/World/Shared/UiTipsCurrent'

def prepare_source():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source'
    inputs=source.verify_code_files([code/(name+'.cs') for name in ('ITips','AnimationFinishedEvent','AttachToObjUI')]);outputs={}
    expected=method((code/'AttachToObjUI.cs').read_text('utf-8-sig'),'public class AttachToObjUI')
    expected=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',expected).replace('UIUtils.WorldToUIPos','BubbleProjection.WorldToUIPos')
    shared=ROOT/'unity/Assets/Game/Runtime/Official/StoryBubbles/AttachToObjUI.cs'
    actual=method(shared.read_text('utf8'),'public class AttachToObjUI')
    def norm(value):return re.sub(r'\s+','',value)
    if norm(expected)!=norm(actual):raise ValueError('Reused complete attachment class differs from current source')
    inputs[shared.relative_to(ROOT).as_posix()]=sha(shared.read_bytes())
    DEST.mkdir(parents=True,exist_ok=True);meta(DEST)
    assembly=DEST/'Zjcs.Official.UiTips.asmdef';assembly.write_text(json.dumps(dict(name='Zjcs.Official.UiTips',references=['Zjcs.Official.StoryBubbles'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n');meta(assembly)
    for p in (Path(str(DEST)+'.meta'),assembly,Path(str(assembly)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for name in ('ITips','AnimationFinishedEvent'):
        text=(code/(name+'.cs')).read_text('utf-8-sig')
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        text=re.sub(r'(?m)^using Framework[^;]*;\n','',text)
        if name=='AnimationFinishedEvent':
            text=text.replace('\t\tGLoggerErrorInterpolatedStringHandler message;\n\t\tbool enabled;\n','')
            pattern=r'message = new GLoggerErrorInterpolatedStringHandler.*?Log.Error\(ref message,[^\n]*;'
            messages=iter(('Debug.LogError("无法处理不是自动播放的动画 "+name);','Debug.LogError("AnimationFinishedEvent["+name+"] 需要指定默认 clip");','Debug.LogError("动画不可为循环播放类型！ "+name);'))
            text,count=re.subn(pattern,lambda match:next(messages),text,flags=re.S)
            if count!=3:raise ValueError('Review changed source animation diagnostics')
        if 'GLogger' in text or 'Log.Error' in text:raise ValueError('Unadapted tip logging')
        header='// Complete current original class; see current-ui-tips receipt.\nnamespace Zjcs.Official.UiTips\n{\nusing Object=UnityEngine.Object;\nusing Zjcs.Official.StoryBubbles;\n'
        target=DEST/(name+'.cs');target.write_text(header+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target)
        for p in (target,Path(str(target)+'.meta')):outputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for p in (Path(__file__),ROOT/'scripts/fixtures/ui_tips_checks.cs',ROOT/'scripts/prepare_current_ui_tips_validation.py'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    return dict(manifest=source.version,inputs=inputs,outputs=outputs,attachment_tokens_sha256=sha(norm(expected).encode()))

def prepare(work):
    work=work.resolve()
    if work.parent!=ROOT/'output/validation' or not (work/'.zjcs-validation.json').is_file():raise ValueError('Owned validation workspace required')
    proof=prepare_source();recovery=IslandNpcRecovery(bundle='defaultpackage_assets_prefabs_ui_tips.bundle');binding=BehaviourBinding(work,recovery=recovery,allow_checkpoint=True);apk=recovery.apk
    try:
        rows=read_asset_manifest(apk.source.manifest_bytes('DefaultPackage',apk.archive));row,=[r for r in rows if r['path']=='Assets/Prefabs/UI/Tips/ChatMsgTip.prefab']
        root,=[ptr.deref() for path,ptr in apk.container(row['bundle']) if path.casefold()==row['path'].casefold() and ptr.deref().type.name=='GameObject']
        relative=row['path'].removeprefix('Assets/');native=documents((binding.native/relative).read_text('utf8'));native_root,=[key for key,value in native.items() if value.get('GameObject',{}).get('m_Name')=='ChatMsgTip']
        recovery.recover('ChatMsgTip',work/'ui-tips-recovery',bundle=row['bundle'],native_relative=relative,source_root=root,native_root_id=native_root);panel=recovery.outputs[-1][2]
        if panel['unresolved']:raise ValueError('Recover complete original tip references')
        for key,pointer in panel['external'].items():binding.objects[pointer['guid']]=binding.original(key)
        for key,file_id in panel['objectMap'].items():
            original=binding.original(key);binding.learn(recovery.fields(original),next(iter(panel['documents'][file_id].values())),original)
        animation,=[value['Animation'] for value in panel['documents'].values() if 'Animation' in value]
        clip_guid=animation['m_Animation']['guid'];clip=binding.objects[clip_guid];pointer=binding.load(clip_guid)
        data,=[data for _,token,data in binding.queue if token==pointer['guid']]
        original=recovery.fields(clip)
        if not original['m_Legacy']:raise ValueError('Original chat tip is no longer a legacy clip')
        restored=restore_original_empty_values(original,data[pointer['fileID']]['AnimationClip'])
        binding.proof[identity(clip)]['restored_authoring_empty_values']=restored
        binding.resolve_all();scoped=hashlib.md5(('zjcs:ui-tips-current:'+apk.version+':'+pointer['guid']).encode()).hexdigest()
        binding.queue=[(Path('Resources/PlayerBubbles/Chat/TipAnimation.anim') if token==pointer['guid'] else path,scoped if token==pointer['guid'] else token,data) for path,token,data in binding.queue]
        binding.proof[identity(clip)]['guid']=scoped;binding.proof[identity(clip)]['output']='Resources/PlayerBubbles/Chat/TipAnimation.anim'
        staged=work/'ui-tips-assets';outputs=write_staged_assets(binding.queue,staged);references=verify_staged_asset_references(staged,outputs,binding.script_sources)
        proof['inputs'].update(binding.inputs);proof.update(native_scripts=binding.script_sources,recovery=recovery.proof,resources=binding.proof,staged_outputs=outputs,references=references,
            native_tip=dict(asset=row,source=apk.provenance(root),animation=animation,clip=identity(clip),clip_pointer=dict(pointer,guid=scoped),script_fields=[value for value in panel['documents'].values() if 'myAnimationTime' in value.get('MonoBehaviour',{})]))
        proof['scope']='Complete current ITips and AnimationFinishedEvent, including all legacy animation states, speed selection, close callback ordering, inactive/reset behavior, attachment and offset methods and original completion coroutine. Reuses the complete current AttachToObjUI and the original ChatMsgTip animation; native authoring empty fields are restored only where proven in the original object. Full chat hierarchy and content/emoji/interaction services remain separate migration boundaries.'
        (work/RECEIPT.name).write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Staged original UI tips and chat-tip animation',len(outputs),flush=True)
    finally:apk.close()

def install(work):
    proof=json.loads((work/RECEIPT.name).read_bytes())
    for rel,digest in proof['inputs'].items():
        if sha((ROOT/rel).read_bytes())!=digest:raise ValueError('Changed UI tip input '+rel)
    for rel,digest in proof['outputs'].items():
        if sha((ROOT/rel).read_bytes())!=digest:raise ValueError('Changed UI tip source '+rel)
    previous=json.loads(RECEIPT.read_bytes()).get('installed_outputs',{}) if RECEIPT.exists() else {}
    proof['installed_outputs']=install_staged_assets(work,work/'ui-tips-assets',proof['staged_outputs'],ASSETS,'ui-tips',previous_outputs=previous)
    RECEIPT.write_text(json.dumps(proof,ensure_ascii=False,indent=2)+'\n','utf8',newline='\n');print('Installed original UI tips and native clip',len(proof['installed_outputs']),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--workspace',type=Path,required=True);p.add_argument('--install',action='store_true');args=p.parse_args()
    (install if args.install else prepare)(args.workspace.resolve())
