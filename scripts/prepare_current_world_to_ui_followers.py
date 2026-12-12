"""Restore current original batched world-to-UI attachment and projection classes."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_mainline_shared_world_data import meta
from prepare_unity_story_playable_requests import method

DEST=ROOT/'unity/Assets/Game/Runtime/Official/WorldToUI'
RECEIPT=ROOT/'assets/reference/official-map/current-world-to-ui-followers-source-manifest.json'
NAMES=('WorldToUIFollower','WorldToUIFollowerAttachment','WorldToUIFollowerBatchUpdater','WorldToUIFollowerPool','WorldToUIManager','IWorldToUIManager')

def verify_pool_base(code):
    text=(code/'framework-source/GameObjectPoolBase.cs').read_text('utf-8-sig')
    text=method(text,'public class GameObjectPoolBase<T>')
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=re.sub(r'GLogger\w+InterpolatedStringHandler message =.*?Log\.(?:Warn|Error)\(ref message,[^\n]*;',
        'Debug.LogWarning("Original GameObjectPoolBase lifecycle warning/error.");',text,flags=re.S)
    text=text.replace('ServiceProviderExtensions.Instantiate(((Component)(object)rootNode).GetSceneContainer(), goPrefab, slot, false)',
        'ProfessionGameObjectPoolBridge.Instantiate(rootNode, goPrefab, slot, false)')
    actual=method((ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI/GameObjectPoolBase.cs').read_text('utf8'),'public class GameObjectPoolBase<T>')
    def norm(s):return re.sub(r'\s+','',re.sub(r'//[^\n]*','',s))
    if norm(text)!=norm(actual):raise ValueError('Reused complete GameObjectPoolBase differs from current source')
    return sha(norm(text).encode())

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code'
    inputs=source.verify_code_files([code/'client-source'/(n+'.cs') for n in NAMES])
    inputs.update(source.verify_code_files([code/'framework-source/GameObjectPool.cs',code/'framework-source/GameObjectPoolBase.cs']))
    pool_proof=verify_pool_base(code)
    DEST.mkdir(parents=True,exist_ok=True);meta(DEST)
    assembly=DEST/'Zjcs.Official.WorldToUI.asmdef'
    assembly.write_text(json.dumps(dict(name='Zjcs.Official.WorldToUI',references=['Zjcs.Official.ProfessionUI','Unity.ugui'],autoReferenced=False),indent=2)+'\n','utf8',newline='\n');meta(assembly)
    files=[Path(str(DEST)+'.meta'),assembly,Path(str(assembly)+'.meta')]
    for name in NAMES:
        text=(code/'client-source'/(name+'.cs')).read_text('utf-8-sig')
        text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
        text=re.sub(r'(?m)^using Framework[^;]*;\n','',text)
        text=text.replace(' : BackgroundServiceBase, IWorldToUIManager',' : IWorldToUIManager')
        if name=='WorldToUIFollowerBatchUpdater':
            text=text.replace('private struct TransformPair(Transform targetTransform, Transform followerTransform)\n\t{\n\t\tpublic Transform TargetTransform = targetTransform;\n\n\t\tpublic Transform FollowerTransform = followerTransform;\n\t}',
                'private struct TransformPair\n\t{\n\t\tpublic Transform TargetTransform;\n\t\tpublic Transform FollowerTransform;\n\t\tpublic TransformPair(Transform targetTransform,Transform followerTransform){TargetTransform=targetTransform;FollowerTransform=followerTransform;}\n\t}')
            text=text.replace('\t[Inject]\n\tprivate IWorldToUIManager WorldToUIManager { get; set; }',
                '''    private IWorldToUIManager WorldToUIManager { get; set; }
    public void Configure(IWorldToUIManager manager)
    {
        if(gameObject.activeInHierarchy)throw new System.InvalidOperationException("Bind the inactive original world-to-UI updater.");
        WorldToUIManager=manager??throw new System.ArgumentNullException(nameof(manager));
    }''')
            a=text.index('\t\t\tGLoggerErrorInterpolatedStringHandler');b=text.index('\n\t\t}',a)
            text=text[:a]+'\t\t\tDebug.LogError("无法跟踪空的物件， "+attatchment.gameObject.name);'+text[b:]
        if any(k in text for k in ('[Inject]','GLogger','BackgroundServiceBase','TransformPair(Transform targetTransform, Transform followerTransform)\n')):raise ValueError('Unadapted current follower dependency '+name)
        header='// Complete current original implementation; see world-to-ui-followers receipt.\nnamespace Zjcs.Official.WorldToUI\n{\nusing Zjcs.Official.ProfessionUI;\nusing Object=UnityEngine.Object;\n'
        target=DEST/(name+'.cs');target.write_text(header+text.rstrip()+'\n}\n','utf8',newline='\n');meta(target);files.extend((target,Path(str(target)+'.meta')))
    for p in (Path(__file__),ROOT/'scripts/fixtures/world_to_ui_followers_checks.cs',ROOT/'scripts/prepare_current_world_to_ui_followers_validation.py'):
        inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    for name in ('GameObjectPool.cs','GameObjectPoolBase.cs','GameObjectDestoryListener.cs','IGameObjectPoolItem.cs','ProfessionGameObjectPoolBridge.cs'):
        p=ROOT/'unity/Assets/Game/Runtime/Official/ProfessionUI'/name;inputs[p.relative_to(ROOT).as_posix()]=sha(p.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in files},shared_pool_base_tokens_sha256=pool_proof,
        scope='Six complete current original classes/interfaces. Retains projection matrices, canvas scaling, camera cache/preprocess order, strict viewport culling, target-sharing, move-last index removal, pool callbacks, updater ordering and attachment unbind notifications. Uses the existing full common GameObjectPool with its explicit scene-injection boundary. Background-service ownership is supplied by the desktop scope; logger and C# primary-struct syntax are adapted. Native UI assets and complete player-bubble integration remain pending.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
