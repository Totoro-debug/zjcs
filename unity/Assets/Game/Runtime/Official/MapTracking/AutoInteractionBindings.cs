using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Official.MapTracking
{
    public interface IAutoInteractionSupporter
    {
        HashSet<int> TargetEntityClassIds { get; }
        long TiliCost { get; }
        int PriorityArea { get; }
        int HostingTouchTimes { get; }
        bool IsHostingByTimes { get; }
        int RemainingTouchTimes { get; }
        event Action OnProgressUpdated;
        bool CheckIsAutoInteractionTarget(TrackingWorldEntity entity);
        bool CheckAutoStop();
        void Init();
        int GetRemainTouchTimes();
        void SetHostingTouchTimes(int times);
        long GetTiliCost(int times);
        long GetEstimateAward(int times);
        void TouchTimesSuccess();
        long GetRemainCount();
        void Release();
    }
    public interface IAutoTouchSupporter : IAutoInteractionSupporter { int ItemId { get; } }
    public interface IAutoKillSupporter : IAutoInteractionSupporter { long TaskId { get; } string GetIconPath(); }
    public interface IMapAutoInteractionHandler
    {
        bool IsStart { get; }
        IAutoInteractionSupporter AutonInteractionSupporter { get; }
        void Start(IAutoInteractionSupporter supporter);
        void Stop();
    }
    public enum MapAutoActionType { Other, Move, Interaction, WorldBattleReadyShow, WorldTransfer }
    public interface ITrackingAutoPlayable { void Stop(); }
    public interface IMapAutoInteractionWorld
    {
        Pos2d PlayerGrid { get; }
        bool HasPlayer { get; }
        bool HasContainer { get; }
        bool GetEntitiesByClassId(int entityClass, out IEnumerable<TrackingWorldEntity> entities);
        int QueryArea(Pos2d position);
        bool CanClick(TrackingWorldEntity entity);
        bool CheckCosts(TrackingWorldEntity entity);
        bool IsCharacter(TrackingWorldEntity entity);
        bool IsActivityRefresh(TrackingWorldEntity entity);
        bool FunctionDisabled(int entityClass);
        float InteractionDuration(TrackingWorldEntity entity, int entityClass);
        void ClickStage(TrackingWorldEntity entity);
        void Broadcast(string key);
        ITrackingAutoPlayable Play(GameObject prefab);
        event Action<TrackingWorldEntity> EntityStarted, EntityRemoved, StageInteracted, ManualEntityClick;
        event Action ManualMoveClick;
        event Action<MapAutoActionType, bool> ActionStarted;
        event Action<MapAutoActionType> ActionEnded;
    }
    public interface IMapAutoInteractionUiServices
    {
        ITrackingPanelPlayer Player { get; }
        int TiliId { get; }
        IDisposable SubscribeAutoState(Action<AutoInteractionStatesUpdatedEventData> callback);
        void Close(GameObject child);
    }
    public interface IMapPlayerInteractionTrackerWorld
    {
        ITrackingFacts Facts { get; }
        ITrackingPanelPlayer Player { get; }
        int MapClassId { get; }
        bool IsHosting { get; }
        bool IsActivityRefresh(TrackingWorldEntity entity);
        MapRegionStatus QueryRegionStatus(Pos2d position);
        int QueryArea(Pos2d position);
        bool IsPublicMonsterEntity(int entityClass);
        int InteractionItem(int entityClass);
        bool TryMaxPublicAreas(int item, out List<int> areas);
        bool HasStageMonsterData(TrackingWorldEntity entity);
        void EvaluateStageMainMonster(TrackingWorldEntity entity);
        event Action<TrackingWorldEntity> StageInteracted;
    }
    internal static class TrackingAutoMath
    {
        public static long Clamp(long value, long min, long max) => Math.Max(min, Math.Min(max, value));
    }
}
