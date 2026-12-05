using System;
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
