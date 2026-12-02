using System;
using UnityEngine;

namespace Zjcs.Official.MainlandUI
{
    public interface IMainlandAuxiliaryServices
    {
        bool PlayerAvailable { get; }
        bool Gm { get; }
        event Action MapDataAdded, MapDataRemoved;
        bool HasMapType(int mapType);
        void CheckGm(Action<bool> result);
        GameObject InstantiateByGuid(string guid, Transform slot);
        void AddVisibility(GmGameObjectVisibilityData data);
        void RemoveVisibility(GmGameObjectVisibilityData data);
    }
}
