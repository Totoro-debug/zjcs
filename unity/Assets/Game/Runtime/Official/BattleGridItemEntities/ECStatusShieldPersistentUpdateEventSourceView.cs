using System;
using Zjcs.Official.BattleSkillPlayables;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.StoryPlayables;

namespace Zjcs.Official.BattleGridItemEntities
{
    [Serializable]
    public class ShieldRemainDataUpdateArgs : FightViewEventArgs
    {
        public MyEntity ApplyEntity;
        public long MaxValue, RemainValue;
    }

    // Current original event source, using the shared settlement-data port
    // already used by the persistent-shield component.
    [Serializable]
    public sealed class ECStatusShieldPersistentUpdateEventSourceView : ECFightViewEventSourceBase<ShieldRemainDataUpdateArgs>
    {
        private BattleStatusShieldViewData mShield;
        private IDisposable mSubscription;
        protected override bool TryBind(out string error)
        {
            mShield = GetComponent<BattleStatusShieldViewData>();
            if (mShield == null) { error = "FightStatusShieldPersistentComponent not found on entity"; return false; }
            mShield.OnUpdateRemainData += OnUpdateRemainData;
            mSubscription = new Subscription(() => mShield.OnUpdateRemainData -= OnUpdateRemainData);
            error = null;
            return true;
        }
        protected override void Unbind()
        {
            mSubscription?.Dispose(); mSubscription = null; mShield = null;
        }
        private void OnUpdateRemainData(EcEntityIdentifier shieldId, long maximum, long remaining)
        {
            var owner = mShield.ApplyObject;
            var entity = owner ? owner.GetComponent<MyEntity>() : null;
            if (!entity) return;
            mSharedArgs.ApplyEntity = entity;
            mSharedArgs.MaxValue = maximum;
            mSharedArgs.RemainValue = remaining;
            Dispatch();
        }
        protected override void Reset(ShieldRemainDataUpdateArgs args)
        {
            args.ApplyEntity = null; args.MaxValue = 0L; args.RemainValue = 0L;
        }
        private sealed class Subscription : IDisposable
        {
            private Action unsubscribe;
            public Subscription(Action unsubscribe) => this.unsubscribe = unsubscribe;
            public void Dispose() { var action = unsubscribe; unsubscribe = null; action?.Invoke(); }
        }
    }
}
