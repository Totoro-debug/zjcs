using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.EntityActions;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.BattleGridItemEntities;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StoryPlayableManager;
using Zjcs.Offline.BattleNativePlayables;

public sealed class CurrentFirstPromotionShieldProbe : IDisposable, IServiceProvider, IMyActionEntityLookup
{
    public sealed class ShieldData : BattleStatusShieldViewData
    {
        public GameObject Owner;
        public override GameObject ApplyObject => Owner;
    }
    sealed class OwnerData : ECViewEntityData
    {
        public override int ClassId => 3100;
        public override EcEntityIdentifier Id => new EcEntityIdentifier(1, 10001);
        public override T GetComponent<T>() => default;
    }
    readonly ECStatusShieldPersistentUpdateEventSourceView source;
    readonly ShieldData shield;
    readonly OfflineBattleNativePlayableScope scope;
    readonly MyEntity owner;
    readonly MyFightStatusShieldPersistent legacy;
    MyPlayable last;
    int started;
    bool unloaded;
    MyPlayable replacing;
    bool stoppedBeforeReplacement;
    public CurrentFirstPromotionShieldProbe(ECViewDriver driver, ShieldData shield, GameObject unit,
        OfflineBattleNativePlayableScope scope)
    {
        this.shield = shield; this.scope = scope;
        owner = unit.GetComponent<MyEntity>(); owner.Entity = new OwnerData(); shield.Owner = unit;
        source = driver.GetView<ECStatusShieldPersistentUpdateEventSourceView>();
        if (source == null) throw new Exception("Current shield event source did not deserialize");
        scope.NativePlayableStarted += Started;
        legacy = driver.GetComponentInParent<MyFightStatusShieldPersistent>(true);
        if (!legacy) throw new Exception("Original shield component is missing");
        legacy.mMyPlayableManager = scope;
        legacy.Component = shield;
        legacy.OnStart(true);
    }
    public object GetService(Type type) => type == typeof(IMyActionEntityLookup) ? this
        : type == typeof(IMyPlayableManager) ? scope : null;
    public MyEntity GetEntity(EcEntityIdentifier id) => owner && owner.Id == id ? owner : null;
    public void Load(IECViewBridge bridge, ECViewEntityData data, ref HashSet<GameObject> declared)
    {
        source.TryGetPlayables(ref declared);
        ((IECView)source).Init(bridge); ((IECView)source).Load(data, false);
    }
    void Started(GameObject prefab, MyPlayable value)
    {
        // The scope also reports nested leaves; count actual root requests.
        if (!value || value.Prefab != prefab) return;
        if (replacing)
        {
            // Official Stop queues fadeout for the manager's next update;
            // it does not synchronously emit OnStop.
            bool pendingEnd = (bool)typeof(MyPlayable).GetField("mShouldEnd", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(replacing);
            bool pendingFade = (bool)typeof(MyPlayable).GetField("mShouldFadeout", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(replacing);
            stoppedBeforeReplacement = replacing.myStatus == MyPlayable.PlayableStatus.Stop
                || replacing.myStatus == MyPlayable.PlayableStatus.FadeOut || pendingEnd || pendingFade;
        }
        started++; last = value;
        if (!value || value.mySource != owner.gameObject || value.myTarget != owner.gameObject)
            throw new Exception("Shield runout did not use its actual applying entity for source and target");
    }
    void Notify(long remaining) => shield.NotifyRemainData(new EcEntityIdentifier(4, 1), 100, remaining);
    public void StartAndCheck()
    {
        Notify(100); Notify(1); Notify(-1);
        if (started != 0) throw new Exception("Nonzero shield remaining value started runout");
        shield.Owner = null; Notify(0); shield.Owner = owner.gameObject;
        if (started != 0) throw new Exception("Absent applying entity started shield runout");
        Notify(0);
        if (started != 1 || !last) throw new Exception("Zero shield remaining value did not start exactly one original runout; roots=" + started);
    }
    public void UnloadAndCheck()
    {
        // Capture the first authored effect before testing replacement. Two
        // synthetic zero notifications before the first frame can legitimately
        // cancel an effect before its delayed native child has started.
        Notify(0); replacing = last; int beforeReplacement = started;
        stoppedBeforeReplacement = false; Notify(0); replacing = null;
        if (started != beforeReplacement + 1 || !stoppedBeforeReplacement)
            throw new Exception("Repeated runout did not request the previous playable's stop before replacement");
        var continuing = last; int before = started;
        if (!continuing || continuing.myStatus == MyPlayable.PlayableStatus.Stop)
            throw new Exception("Fresh shield runout is not playing");
        bool pendingFade = (bool)typeof(MyPlayable).GetField("mShouldFadeout", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(continuing);
        bool pendingEnd = (bool)typeof(MyPlayable).GetField("mShouldEnd", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(continuing);
        ((IECView)source).Unload(); unloaded = true;
        legacy.OnEnd(null);
        if (!continuing || continuing.myStatus == MyPlayable.PlayableStatus.Stop)
            throw new Exception("mStopOnRelease=false stopped the original runout on entity release");
        if (pendingFade != (bool)typeof(MyPlayable).GetField("mShouldFadeout", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(continuing)
            || pendingEnd != (bool)typeof(MyPlayable).GetField("mShouldEnd", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(continuing))
            throw new Exception("mStopOnRelease=false queued a deferred stop on entity release");
        Notify(0);
        if (started != before) throw new Exception("Released shield view retained its event subscription");
    }
    public void Dispose()
    {
        if (!unloaded) ((IECView)source).Unload();
        if (!unloaded) legacy.OnEnd(null);
        scope.NativePlayableStarted -= Started;
    }
}
