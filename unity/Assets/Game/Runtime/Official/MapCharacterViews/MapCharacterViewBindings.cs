using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.MapRootViews;
using MapRegionStatus = Zjcs.Official.MapRootViews.MapRegionStatus;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Official.MapCharacterViews
{
    // These are consumed projections of existing original components, never
    // replacement implementations of their rules or local player policy.
    public interface IMapCharacterIcon
    {
        void Init(IProfessionInfoTarget target, bool keepUpdate = true, bool forceShowStatus = false);
        void ResetInitState();
    }
    public interface IMapCharacterIdentity
    {
        long PlayerId { get; }
        IProfessionInfoTarget TargetData { get; }
    }
    public interface IMapCharacterGrid
    {
        Pos2d Pos { get; }
        event Action<IMapCharacterGrid, Pos2d> PosUpdatedEvent;
    }
    public interface IMapCharacterContainer
    {
        int ClassId { get; }
        int GridToRegion(int mapClassId, Pos2d position);
    }
    public interface IMapCharacter : IEntityComponentInfoSource
    {
        ECViewEntityData Entity { get; }
        IMapCharacterIdentity Character { get; }
        IMapCharacterGrid GridTransform { get; }
        IMapCharacterContainer Container { get; }
        PlayerStatus PlayerStatus { get; }
        PlayerStatus GetMeTeamStatus();
        bool TryGetTeamAllMembers(ref List<IMapCharacter> members);
        event Action<PlayerStatus, PlayerStatus> OnPlayerStatusUpdate;
    }
    public interface IMapCharacterContext
    {
        long MainPlayerId { get; }
        long? TeamLeaderId { get; }
        event Action TeamUpdated;
        void SetCameraType(MapCharacterCameraType type);
        MapType GetMapType(int mapClassId);
        MapRegionStatus GetMapRegionStatus(int mapClassId, int region);
        int GetRegionMaxProgress(int mapClassId, int region);
        void UnlockRegionForNoInteraction(int mapClassId);
    }
    public interface IMapMyCharacterManagerProxy
    {
        IMapCharacterContext Context { get; }
        void NotifyMeCharacterIniting(IMyMapController controller);
        void NotifyMeCharacterInited(IMyMapController controller);
        void AddCharacter(long playerId, IMyMapController controller);
        bool TryGetCharacter(long playerId, out IMyMapController controller);
        void RemoveCharacter(long playerId);
    }
    public interface IMapScreenPlayerOptimizer { void DirtyGrid(Pos2d position); }
    public interface IMapCharacterRootContext
    {
        T GetEcView<T>() where T : class, IECView;
        MeMapCharacterExtendSupport Instantiate(MeMapCharacterExtendSupport prefab, Transform parent, bool worldPositionStays);
    }
    public sealed class MapDirectionGuiderConfig { public Component[] ItemUIList; }
    public interface IDirectionGuiderDisplayManager
    {
        void Add(IDirectionGuiderItemProvider provider);
        void Remove(IDirectionGuiderItemProvider provider);
        MapDirectionGuiderConfig GetConfigData(DirectionGuiderItemType type);
        T BorrowItemUI<T>(IDirectionGuiderItemProvider provider, Component prefab) where T : Component;
        void ReturnItemUI(Component item);
    }
}
