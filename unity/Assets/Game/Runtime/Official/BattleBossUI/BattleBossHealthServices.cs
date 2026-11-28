using System;
using System.Collections.Generic;

namespace Zjcs.Official.BattleBossUI
{
    public interface IBossHealthSource
    {
        long Hp { get; }
        long LastMaxHp { get; }
        int MaxHpPlies { get; }
        IReadOnlyDictionary<long, BossShieldStatus> StatusCompDict { get; }
        event Action<IBossHealthSource, long> OnHpUpdate;
        event Action<IBossHealthSource, long> OnMaxHpUpdate;
        BossShieldValueEvent OnShieldValueUpdate { get; }
    }

    public sealed class BossShieldEntity
    {
        public event Action<BossShieldEntity, object> EndEvent;
        public void End() => EndEvent?.Invoke(this, null);
    }

    public class BossShieldBase
    {
        public BossShieldEntity Entity { get; } = new BossShieldEntity();
    }

    public sealed class BossPersistentShield : BossShieldBase
    {
        public long ShieldValue;
        public long LastRemainValue;
    }

    public sealed class BossShieldStatus
    {
        public BossPersistentShield Shield;
        public T GetComponent<T>() where T : class => Shield as T;
    }

    public sealed class BossShieldValueEvent
    {
        private event Action<BossShieldBase, long, long, long> listeners;
        public void AddListener(Action<BossShieldBase, long, long, long> value) => listeners += value;
        public void RemoveListener(Action<BossShieldBase, long, long, long> value) => listeners -= value;
        public void Invoke(BossShieldBase shield, long maximum, long remaining, long previous)
            => listeners?.Invoke(shield, maximum, remaining, previous);
    }
}
