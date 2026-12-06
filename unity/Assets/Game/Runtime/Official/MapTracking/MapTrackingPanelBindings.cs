using System;
using System.Collections.Generic;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MapTracking
{
    public sealed class TrackingPlayerItem { public int Id; public TrackingItemInfo Info; }
    public sealed class TrackingItemLocation
    {
        public readonly List<int> EntityIds = new List<int>();
        public readonly List<int> EntityStageIds = new List<int>();
    }
    public interface ITrackingPanelPlayer
    {
        long GetItemAmount(int itemId);
        ITrackingTask GetTaskData(long id);
        bool AutoInteractionLimited { get; }
        event Action<TrackingPlayerItem, long, object> OnItemCountUpdate;
        event Action<ITrackingTask> OnTaskUpdate;
        event Action<ITrackingTask> OnTaskAdd;
        event Action<long> OnTaskRemove;
        event Action<ulong, int> OnItemLocked;
        event Action<ulong, int> OnItemUnlocked;
    }
    public struct AutoInteractionStatesUpdatedEventData
    {
        public bool IsStart;
        public AutoInteractionStatesUpdatedEventData(bool started) => IsStart = started;
    }
    public sealed class TrackingAutoTouchRequest
    {
        public readonly HashSet<int> EntityClasses;
        public readonly long RequireCount;
        public readonly int ItemId, Area;
        public readonly bool MonsterDrop;
        public TrackingAutoTouchRequest(HashSet<int> classes, long count, int item, int area, bool monsterDrop)
        { EntityClasses = classes; RequireCount = count; ItemId = item; Area = area; MonsterDrop = monsterDrop; }
    }
    public sealed class TrackingAutoKillRequest
    {
        public readonly HashSet<int> EntityClasses;
        public readonly long TaskId, RequireCount;
        public readonly int MonsterId, Area;
        public TrackingAutoKillRequest(HashSet<int> classes, long task, long count, int monster, int area)
        { EntityClasses = classes; TaskId = task; RequireCount = count; MonsterId = monster; Area = area; }
    }
    public interface ITrackingAutoInteraction
    {
        bool IsStart { get; }
        void Stop();
        void OpenTouchDialog(TrackingAutoTouchRequest request, long requiredTotal);
        void OpenKillDialog(TrackingAutoKillRequest request);
    }
    public interface ITrackingPanelServices
    {
        ITrackingFacts Facts { get; }
        ITrackingPanelPlayer Player { get; }
        ITrackingAutoInteraction AutoInteraction { get; }
        ItemIconConfig ItemIconConfig { get; }
        IEnumerable<int> PublicMonsterEntities { get; }
        TrackingItemLocation ItemLocation(int itemId);
        IDisposable SubscribeAutoState(Action<AutoInteractionStatesUpdatedEventData> callback);
    }
}
