using System;
using UnityEngine;

namespace Zjcs.Official.MapMonsterPooling
{
    // Scene and resource boundaries only. Borrow counts, pool expiry and low
    // memory ordering remain in the original MapMonsterLoadHandler.
    public interface IMapMonsterPoolServices
    {
        Transform MapRoot { get; }
        bool IsMapForbidLowMemoryDeal { get; }
        IDisposable SubscribeLowMemory(Action callback);
        MapMonsterPrefabOperation LoadMonsterPrefab(int monsterId);
    }

    public abstract class MapMonsterPrefabOperation : IDisposable
    {
        public abstract GameObject Result { get; }
        public abstract void Dispose();
    }
}
