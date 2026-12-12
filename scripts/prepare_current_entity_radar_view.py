"""Port the full current managed radar and its shared provider contracts."""
from official_source import current_version
import json,re
from pathlib import Path
from official_apk import ROOT
from official_source import OfficialSource
from native_spine_assets import sha
from prepare_current_map_root_views import meta
from prepare_unity_story_playable_runtime import logging_adapter

DEST=ROOT/'unity/Assets/Game/Runtime/Official/EntityRadar'
RECEIPT=ROOT/'assets/reference/official-map/current-entity-radar-view-source-manifest.json'
NAMES=('ECMapControllerEntityRadarView','MapControllerEntityRadarTipProvider','MapControllerEntityRadarTipProviderBase','ECMapControllerEntityRadarSupportView','MapControllerEntityRadarSupport')
HEAD='''using System;
using System.Collections.Generic;
using UnityEngine;
using Object=UnityEngine.Object;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityTransformViews;
using Zjcs.Official.EntityWorldStages;
using Zjcs.Official.EntityStageOperations;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.EntityContainers;
using Zjcs.Official.MapCharacterViews;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer=Zjcs.Official.EntityContainers.MyContainer;
using IEventReceiver=Zjcs.Official.World.Map13EntityEvents.IEventReceiver;
'''

def convert(name,raw):
    text,_=logging_adapter(raw)
    text=re.sub(r'(?m)^using (?:System[^;]*|UnityEngine|Common|Framework[^;]*);\n','',text)
    text=re.sub(r'(?m)^\s*//IL_[^\n]*\n','',text)
    text=text.replace('[Inject]\n\tprivate ','public ')
    if name in ('ECMapControllerEntityRadarView','ECMapControllerEntityRadarSupportView'):
        text=text.replace('public class '+name,'[System.Serializable]\npublic class '+name)
    text=re.sub(r'\bIMapRootManagerProxy\b','IWorldInputRootLookup',text)
    text=text.replace('IMapMyCharacterManagerProxy','IRadarCharacterManager').replace('IMyMapController','IRadarCharacterController').replace('IMapInputSupportHandlerProxy','IRadarWorldQueries')
    text=text.replace('Parsers.GameSettings.MapStageCostShowDistance','MapInput.MapStageCostShowDistance')
    text=re.sub(r'\bGridTransformComponent\b','ECGridTransformData',text)
    text=re.sub(r'\bWorldStageComponent\b','ECWorldStageStateData',text)
    text=re.sub(r'\bMySerializable\b','object',text)
    text=re.sub(r'\bEcEntity\b','ECViewEntityData',text)
    text=text.replace('GamePosData gamePosData','IRadarGamePosData gamePosData')
    text=text.replace('mGridTransformComponent.PosUpdatedEvent += (IGridTransformPosUpdatedEventReceiver)this;','mGridTransformComponent.AddPosUpdatedReceiver(this);')
    text=text.replace('mGridTransformComponent.PosUpdatedEvent -= (IGridTransformPosUpdatedEventReceiver)this;','mGridTransformComponent.RemovePosUpdatedReceiver(this);')
    text=text.replace('mMapContainer = mMyEntity.myContainer;','mMapContainer = (MyContainer)mMyEntity.myContainer;')
    text=text.replace('Object.op_Implicit((Object)(object)entity.myGridTransform)','((Object)(object)entity.myGridTransform != (Object)null)')
    text=text.replace('stageComp.IsActive()','((IWorldStageOperationState)stageComp).IsActive()')
    text=text.replace('stageComp.Entity.Id','((Zjcs.Official.LegacyWorldStages.LegacyWorldStageComponentData)stageComp).Entity.Id')
    text=text.replace('IEcContainerRemoveEntityEventReceiver','IRadarRemoveEntityReceiver')
    text=text.replace('MeManager.Instance.MapData.RemoveEntityEvent += (IRadarRemoveEntityReceiver)this;','mRadarSupport.RemovalEvents.Add(this);')
    text=text.replace('MeManager.Instance.MapData.RemoveEntityEvent -= (IRadarRemoveEntityReceiver)this;','mRadarSupport.RemovalEvents.Remove(this);')
    if name in ('ECMapControllerEntityRadarSupportView','MapControllerEntityRadarSupport'):
        text=text.replace('{\n\t[SerializeField]','{\n\tpublic IRadarRemovalEvents RemovalEvents { get; set; }\n\n\t[SerializeField]',1)
        text=text.replace('return mMyEntity.myContainer;','return (MyContainer)mMyEntity.myContainer;')
        text=text.replace('return MyEntity.myContainer;','return (MyContainer)MyEntity.myContainer;')
    if any(t in text for t in ('GLogger','Log.Error','MeManager.','Parsers.','Framework.')):raise ValueError('Unbound current radar dependency: '+name)
    return '// Complete selected current source; see current entity-radar-view receipt.\nnamespace Zjcs.Official.EntityRadar\n{\n'+HEAD+text+'\n}\n'

LEGACY='''using System;
using System.Collections;
using System.Collections.Generic;
using System.Threading;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityWorldInput;
using Zjcs.Official.StorySourceFade;
namespace Zjcs.Official.EntityRadar
{
    // Preserve existing component references while routing every radar decision
    // through the current managed implementation.
    [RequireComponent(typeof(IRadarCharacterController))]
    public class MapControllerEntityRadar:MonoBehaviour,IECViewBridge
    {
        private sealed class Adapter:ECMapControllerEntityRadarView
        {
            private readonly MapControllerEntityRadar owner;
            public Adapter(MapControllerEntityRadar owner){this.owner=owner;}
            public override MapControllerEntityRadarTipBase AddTip(IMapControllerEntityRadarSupport support,MapControllerEntityRadarTipBase prefab)=>owner.AddTip(support,prefab);
            public override void RemoveTip(MyEntity entity,bool immidietaly=false)=>owner.RemoveTip(entity,immidietaly);
            public MapControllerEntityRadarTipBase AddCore(IMapControllerEntityRadarSupport support,MapControllerEntityRadarTipBase prefab)=>base.AddTip(support,prefab);
            public void RemoveCore(MyEntity entity,bool immediately)=>base.RemoveTip(entity,immediately);
        }
        private Adapter radar;
        private bool started,loaded;
        private readonly CancellationTokenSource lifetime=new CancellationTokenSource();
        private readonly Dictionary<long,Coroutine> routines=new Dictionary<long,Coroutine>();
        private long nextRoutine;
        public ECMapControllerEntityRadarView ManagedView=>Radar;
        public IWorldInputRootLookup MapRootManagerProxy { get; set; }
        public IRadarCharacterManager MapMyCharacterManager { get; set; }
        public IRadarWorldQueries MapInput { get; set; }
        private Adapter Radar=>radar??(radar=new Adapter(this));
        protected virtual void Start(){started=true;Load();}
        private void OnEnable(){if(started)Load();}
        private void Load()
        {
            if(loaded)return;
            var current=Radar;current.MapRootManagerProxy=MapRootManagerProxy;current.MapMyCharacterManager=MapMyCharacterManager;current.MapInput=MapInput;
            ((IECView)current).Init(this);((IECView)current).Load(GetComponent<IRadarCharacterController>()?.MyEntity?.Entity,false);loaded=true;
        }
        private void OnDisable(){if(loaded){((IECView)Radar).Unload();loaded=false;}}
        private void OnDestroy(){OnDisable();lifetime.Cancel();lifetime.Dispose();routines.Clear();}
        public virtual MapControllerEntityRadarTipBase AddTip(IMapControllerEntityRadarSupport support,MapControllerEntityRadarTipBase prefab)=>Radar.AddCore(support,prefab);
        public virtual void RemoveTip(MyEntity entity,bool immidietaly=false)=>Radar.RemoveCore(entity,immidietaly);
        IServiceProvider IECViewBridge.ServiceProvider=>null;
        CancellationToken IECViewBridge.DestroyCancellationToken=>lifetime.Token;
        GameObject IECViewBridge.GameObject=>GetComponent<IRadarCharacterController>()?.MyEntity?.gameObject??gameObject;
        IClientVisibilitySupporter IECViewBridge.ClientVisibilitySupporter=>null;
        IEntityFadeAnimationBridge IECViewBridge.EntityFadeAnimationBridge=>null;
        T IECViewBridge.GetView<T>()=>GetComponentInChildren<ECViewDriver>(true)?.GetView<T>();
        long IECViewBridge.StartCoroutine(IEnumerator execution)
        {long id=++nextRoutine;routines[id]=StartCoroutine(Run(id,execution));return id;}
        private IEnumerator Run(long id,IEnumerator execution){try{while(execution.MoveNext())yield return execution.Current;}finally{routines.Remove(id);}}
        void IECViewBridge.StopCoroutine(long id){if(routines.TryGetValue(id,out var routine)){StopCoroutine(routine);routines.Remove(id);}}
    }
}
'''

def prepare():
    source=OfficialSource()
    if source.version!=current_version():raise ValueError('Pinned current source required')
    code=source.prepared_path/'official-code/client-source';inputs=source.verify_code_files([code/(name+'.cs') for name in NAMES])
    for name in NAMES:
        p=DEST/(name+'.cs');p.write_text(convert(name,(code/(name+'.cs')).read_text('utf-8-sig')),'utf8',newline='\n')
        if not Path(str(p)+'.meta').exists():meta(p)
    p=DEST/'MapControllerEntityRadar.cs';p.write_text(LEGACY,'utf8',newline='\n')
    assembly=DEST/'Zjcs.Official.EntityRadar.asmdef';definition=json.loads(assembly.read_bytes())
    for reference in ('Zjcs.Official.StorySourceFade','Zjcs.Official.MapCharacterViews'):
        if reference not in definition['references']:definition['references'].append(reference)
    assembly.write_text(json.dumps(definition,indent=2)+'\n','utf8',newline='\n')
    inputs[Path(__file__).relative_to(ROOT).as_posix()]=sha(Path(__file__).read_bytes())
    for relative in ('scripts/prepare_current_entity_radar_validation.py','unity/Assets/Game/Editor/Map14/EntityRadar/OfficialMap14EntityRadarAcceptance.cs','unity/Assets/Game/Runtime/Official/EntityRadar/EntityRadarBindings.cs','unity/Assets/Game/Runtime/Offline/World/NativeMap14EntityRadar/NativeMap14RadarWorldQueries.cs','unity/Assets/Game/Runtime/Offline/World/NativeMap14EntityRadar/NativeMap14RadarRemovalEvents.cs'):
        inputs[relative]=sha((ROOT/relative).read_bytes())
    outputs={p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for name in (*NAMES,'MapControllerEntityRadar') for p in (DEST/(name+'.cs'),DEST/(name+'.cs.meta'))}
    outputs[assembly.relative_to(ROOT).as_posix()]=sha(assembly.read_bytes())
    RECEIPT.write_text(json.dumps(dict(manifest=source.version,inputs=inputs,outputs=outputs,scope='Complete current managed radar and shared provider/support classes. Preserves controller identity gating, exact configured diamond scan, live grid/container events, leave-before-enter order, tip reuse, stage subscriptions and unregister clearing/recycling. Existing Mono component is an adapter to this same implementation. Native presentation service ownership and complete player construction remain required.'),ensure_ascii=False,indent=2)+'\n','utf8',newline='\n')

if __name__=='__main__':prepare()
