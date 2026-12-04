using System;
using UnityEngine;
using MyContainer = Zjcs.Official.EntityContainers.MyContainer;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.World.Map13GridVisibility;
namespace Zjcs.Official.EntityMapViews
{
    // Queries over the owning original map, with its actual coordinate transform.
    public interface IMapMovementGround
    {
        Pos2d PosToGrid(Vector3 position);
        int GetGridMask(Pos2d grid);
    }
    public interface IMapMovementContainer
    {
        MyContainer MyContainer { get; }
        IMapMovementGround GridGround { get; }
    }
    // The selected island prefab has a null MonsterLoader. Other original map
    // prefabs must bind the actual loader's pre-unload event through this port.
    public interface IMonsterModelLifetime { event Action OnMonsterPreUnload; }
    public interface IEntityGroundVisibilityData
    {
        void GetBodyRange();
        void OverrideBodyGridData(Pos2d position, GridTransformComponentBodyPosInfo value);
        void RevertBodyGridData(Pos2d position);
    }
    // These original root markers add no methods to MyComponent. Their generic
    // state/info parameters project the one owning original shared component.
    public interface IEntityMapClientData : IEntityComponentInfoSource { object Original { get; } }
    public abstract class WorldNpcComponentData : IEntityMapClientData
    { public abstract object Original { get; } public abstract object ComponentInfo { get; } }
    public abstract class EntityLockComponentData : IEntityMapClientData
    { public abstract object Original { get; } public abstract object ComponentInfo { get; } }
    public abstract class EntityExtraDataComponentData : IEntityMapClientData
    { public abstract object Original { get; } public abstract object ComponentInfo { get; } }
}
