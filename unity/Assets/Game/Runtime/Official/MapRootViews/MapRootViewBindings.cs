using System;
using UnityEngine;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.World.NativeTerrain.Common;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;

namespace Zjcs.Official.MapRootViews
{
    // Original view identities and live state are provided by the owning map.
    public interface IMapRootViewContext
    {
        MyContainer MyContainer { get; }
        object GetMapCharacterView(MyEntity entity);
    }
    public interface IMapRootInputSupport { void ClickPos(Vector2 position, bool isLogicClick); }
    public interface IRootLightPlayer
    {
        long Id { get; }
        event Action<int, int, MapRegionStatus, MapRegionStatus> OnMapStatusUpdate;
    }
    public interface IRootLightGrid
    {
        bool HasContainer { get; }
        int ContainerClassId { get; }
        Pos2d Pos { get; }
        event Action<IRootLightGrid, Pos2d> PosUpdatedEvent;
    }
    public interface IRootRegionLightContext
    {
        IRootLightPlayer MainPlayer { get; }
        long GetPlayerId(ECViewEntityData entity);
        IRootLightGrid GetGrid(ECViewEntityData entity);
        int GridToRegion(int mapClassId, Pos2d position);
        MapRegionStatus GetMapStatusInTeam(int mapClassId, int region);
    }
}
