using System;
using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.MapTracking
{
    // Original dictionary and remove-before-add publication order. The map owner
    // supplies the message channel through this event instead of MessagePipe.
    public sealed class DirectionGuiderDataManager : MapTrackingService, IDirectionGuiderDataManager
    {
        private readonly Dictionary<DirectionGuiderDataType, MapEntityGuiderData> data =
            new Dictionary<DirectionGuiderDataType, MapEntityGuiderData>();
        public event Action<DirectionGuiderDataUpdateInfo> Updated;
        public void AddData(DirectionGuiderDataType type, MapEntityGuiderData value)
        {
            if (value == null) { Debug.LogError("Direction guider data is null: " + type); return; }
            if (data.ContainsKey(type)) RemoveData(type);
            data[type] = value;
            Updated?.Invoke(new DirectionGuiderDataUpdateInfo(type));
        }
        public void RemoveData(DirectionGuiderDataType type)
        {
            data.Remove(type);
            Updated?.Invoke(new DirectionGuiderDataUpdateInfo(type));
        }
        public bool TryGetData<T>(DirectionGuiderDataType type, out T result) where T : MapEntityGuiderData
        {
            result = null;
            if (!data.TryGetValue(type, out var value) || value == null) return false;
            result = value as T;
            return true;
        }
        protected override void Dispose() { data.Clear(); base.Dispose(); }
    }
}
