"""Restore complete current status bubble animation and cooking effect classes."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/PlayerBubbles'
RECEIPT=ROOT/'assets/reference/official-map/current-player-bubble-behaviour-source-manifest.json'
NAMES=('PlayerBubbleBehaviour','BehaviourStatusData','PlayerBubbleEatCookingHelper','EatCookingBehaviourEffect')

def verify_shared_sequence(code,inputs,source):
    originals=[code/'client-source/AppearanceSystem'/(n+'.cs') for n in ('SkeletonGraphicAnimSequence','AppearanceAnimData')]
    originals.append(code/'client-source/AppearanceSystem.Runtime/AppearanceAnimUtils.cs')
    inputs.update(source.verify_code_files(originals))
    text=method(originals[0].read_text('utf-8-sig'),'public class SkeletonGraphicAnimSequence')
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    for a,b in (('TrackEntryDelegate','Action<IPartnerSequenceTrack>'),('ISkeletonAnimationDelegate','Action<IPartnerSequenceGraphic>'),('ISkeletonAnimation animated','IPartnerSequenceGraphic animated'),
        ('SkeletonGraphic mSkeletonGraphic','Component mSkeletonGraphic'),('SkeletonGraphic skeletonGraphic','Component skeletonGraphic'),
        ('mSkeletonGraphic.AnimationState','Graphic.AnimationState'),('mSkeletonGraphic.OnAnimationRebuild','Graphic.OnAnimationRebuild'),('mSkeletonGraphic.Skeleton','Graphic.Skeleton'),
        ('AppearanceAnimUtils.GetOrLoadSpineAnimation((ISkeletonComponent)(object)mSkeletonGraphic, data.AnimName)','Graphic.GetOrLoadAnimation(data.AnimName)'),
        ('AppearanceAnimUtils.UpdateAnimation(mSkeletonGraphic)','Graphic.UpdateAnimation()')):text=text.replace(a,b)
    for a,b in (('AnimationState','IPartnerSequenceAnimationState'),('TrackEntry','IPartnerSequenceTrack'),('Skeleton','IPartnerSequenceSkeleton'),('Animation','IPartnerSequenceAnimation')):
        text=re.sub(r'(?<![.\w])'+a+r'\b',b,text)
    text=re.sub(r'GLoggerWarnInterpolatedStringHandler message =.*?Log.Warn\(ref message,[^\n]*;',
        'Debug.LogWarning("尝试播放动画时，Spine数据还未进行初始化，大概率是玩家数据还未下发就播放了动画，请将动画调用调整到正确的播放时机。");',text,flags=re.S)
    formal=ROOT/'unity/Assets/Game/Runtime/Official/PartnersUI/Detail'
    actual=method((formal/'SkeletonGraphicAnimSequence.cs').read_text('utf8'),'public class SkeletonGraphicAnimSequence')
    a=actual.index('    private Func<Component, IPartnerSequenceGraphic> resolve;');b=actual.index('\tprivate int mIdx',a);actual=actual[:a]+actual[b:]
    def norm(s):return re.sub(r'\s+','',re.sub(r'//[^\n]*','',s))
    if norm(text)!=norm(actual):raise ValueError('Reused complete sequence differs from current source')
    data=method(originals[1].read_text('utf-8-sig'),'public struct AppearanceAnimData')
    data=re.sub(r'(?m)^\s*\[SpineAnimation\([^\n]*\n','',data)
    if norm(data)!=norm(method((formal/'AppearanceAnimData.cs').read_text('utf8'),'public struct AppearanceAnimData')):raise ValueError('Reused complete sequence data differs from current source')
    for p in (formal/'SkeletonGraphicAnimSequence.cs',formal/'AppearanceAnimData.cs',formal/'PartnerSequenceBindings.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    update=method(originals[2].read_text('utf-8-sig'),'public static void UpdateAnimation(SkeletonGraphic skeletonGraphic)')
    if norm(update)!=norm('public static void UpdateAnimation(SkeletonGraphic skeletonGraphic){skeletonGraphic.ApplyAnimation();skeletonGraphic.UpdateMesh();}'):raise ValueError('Review source immediate UI animation update order')
    return dict(sequence_tokens_sha256=sha(norm(text).encode()),data_tokens_sha256=sha(norm(data).encode()),update_tokens_sha256=sha(norm(update).encode()))

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    inputs=source.verify_code_files([code/'client-source'/(n+'.cs') for n in NAMES]+[code/'common-source/Common'/(n+'.cs') for n in ('PlayerBehaviourStatus','PlayerBehaviourStatusData','PlayerEatCookingStatusData')])
    shared_sequence=verify_shared_sequence(code,inputs,source)
    files=[]
    for name in (*NAMES,'PlayerBehaviourStatus'):
        original=code/('common-source/Common' if name=='PlayerBehaviourStatus' else 'client-source')/(name+'.cs')
        text=original.read_text('utf-8-sig').replace('namespace Common;\n','')
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        text=re.sub(r'(?m)^using (?:Common|Framework[^;]*|R3|AK.Wwise);\n','',text)
        if name=='PlayerBubbleBehaviour':
            text=text.replace('\t[Inject]\n\tprivate IResourceLoader ResourceLoader { get; set; }\n\n\t[Inject]\n\tprivate IWorldToUIManager WorldToUIManager { get; set; }',
                '''    private IPlayerBubblePrefabLoader ResourceLoader { get; set; }
    private IWorldToUIManager WorldToUIManager { get; set; }
    public void Configure(IPlayerBubblePrefabLoader resources,IWorldToUIManager followers)
    {
        ResourceLoader=resources??throw new System.ArgumentNullException(nameof(resources));
        WorldToUIManager=followers??throw new System.ArgumentNullException(nameof(followers));
    }''')
            text=text.replace('AssetOperationHandle<GameObject>','IPlayerBubblePrefabHandle')
            text=text.replace('ServiceProviderExtensions.Instantiate(((Component)(object)Content).GetSceneContainer(), result, Content, false)',
                'ProfessionGameObjectPoolBridge.Instantiate(Content, result, Content, false)')
            a=text.index('\t\t\t\tGLoggerErrorInterpolatedStringHandler');b=text.index('\n\t\t\t\treturn;',a)
            text=text[:a]+'\t\t\t\tDebug.LogError($"PlayerBubbleBehaviour can\'t find gameobject of {Status}");'+text[b:]
        if name=='PlayerBubbleEatCookingHelper':
            text=text.replace('StateSwitcher<bool>','WorldStateSwitcher<bool>')
            text=text.replace('\t[Inject]\n\tprivate IResourceLoader ResourceLoader { get; set; }',
                '''    private IPlayerBubbleCookingResources ResourceLoader { get; set; }
    public void Configure(IPlayerBubbleCookingResources resources)
    { ResourceLoader=resources??throw new System.ArgumentNullException(nameof(resources)); }''')
            text=text.replace('ItemInfo itemInfo = Parsers.Instance.ItemInfoParser.Get(cookingId);','string itemIcon = ResourceLoader.ItemIcon(cookingId);').replace('itemInfo.Icon','itemIcon').replace('AssetOperationHandle<Sprite>','IPlayerBubbleSpriteHandle')
        if any(k in text for k in ('[Inject]','AssetOperationHandle<','GLogger','Parsers.Instance')):raise ValueError('Unadapted current status bubble dependency '+name)
        header='''// Complete current original class; see player-bubble-behaviour receipt.
namespace Zjcs.Official.PlayerBubbles
{
using Object=UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.WorldToUI;
using Event=Zjcs.Official.ProfessionUI.OfficialWwiseEvent;
using DisposableBag=Zjcs.Official.WorldUI.WorldStatusDisposableBag;
using Disposable=Zjcs.Official.WorldUI.WorldStatusDisposable;
using PlayerBehaviourStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleBehaviourData;
using PlayerEatCookingStatusData=Zjcs.Official.PlayerBubbles.IPlayerBubbleEatCookingData;
'''
        target=DEST/(name+'.cs');target.write_text(header+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target);files.extend((target,Path(str(target)+'.meta')))
    contract=DEST/'PlayerBubbleBehaviourServices.cs';meta(contract);files.extend((contract,Path(str(contract)+'.meta')))
    platform=ROOT/'unity/Assets/Game/Runtime/Offline/World/NativePlayerBubbles';meta(platform)
    assembly=platform/'Zjcs.Offline.World.NativePlayerBubbles.asmdef'
    assembly.write_text(json.dumps(dict(name='Zjcs.Offline.World.NativePlayerBubbles',references=sorted(['Zjcs.Official.PlayerBubbles','Zjcs.Official.ProfessionUI','Zjcs.Official.PartnersUI','Zjcs.Official.PartnerDetailUI','Zjcs.Offline.Cooking','Zjcs.Offline.ProfessionUI','Zjcs.Offline.World.NativeMap14SharedEntities','Config','spine-unity','spine-csharp','Unity.ugui','Zjcs.Official.ChatTips','Zjcs.World.NativeChatTips','Zjcs.Official.MapCharacterViews']),autoReferenced=False),indent=2)+'\n','utf8',newline='\n');meta(assembly)
    files.append(Path(str(platform)+'.meta'))
    for p in (assembly,platform/'NativePlayerBubbleBehaviourData.cs',platform/'NativePlayerBubbleSequenceBindings.cs',platform/'NativePlayerBubbleCookingResources.cs'):
        meta(p);files.extend((p,Path(str(p)+'.meta')))
    for p in (Path(__file__),ROOT/'scripts/fixtures/player_bubble_behaviour_checks.cs',ROOT/'scripts/prepare_current_player_bubble_behaviour_validation.py',
        DEST/'Zjcs.Official.PlayerBubbles.asmdef',ROOT/'unity/Assets/Game/Runtime/Official/WorldUI/WorldStatusSpriteServices.cs',
        ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/OfficialWwiseEvent.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/Cooking/OfficialCookingCatalog.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageCatalog.cs',
        ROOT/'unity/Assets/Game/Runtime/Offline/ProfessionUI/OfflineProfessionImageResourceLoader.cs'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in files},shared_sequence=shared_sequence,
        scope='Complete current status bubble, duration component, cooking helper and behaviour enum. Retains original show/hide animation, scaled coroutine timing, trigger/nontrigger pause/stop paths, retained status objects, resource leases, follow binding, sounds, cooking sprite identity cache and delayed effects. Uses the actual shared status through a typed projection and existing Wwise, dictionary, resource disposal and world-to-UI modules. Native assets, source status handlers and full player integration are separate required work.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
