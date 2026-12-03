using System;
using System.Linq;
using UnityEngine;
using Zjcs.Offline.World.NativeMap13TreeEntities;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private NativeMap13TreeWorld map13Trees;

        private void InitializeMap13TreeEntities(Vector2 origin)
        {
            if (map13Trees) throw new InvalidOperationException("Map13 original tree world already exists.");
            map13Trees = mapRoot.gameObject.AddComponent<NativeMap13TreeWorld>();
            map13Trees.Initialize(session.Definition, origin,
                id => mapEntities.TryGetValue(id, out var entity) ? entity.State : 0,
                id => mapEntities.TryGetValue(id, out var entity) && entity.Active
                    && !localSave.completedEntityPlacements.Contains(id) && !IsMapLogicEntityDestroyed(id)
                    && mapGridVisibility != null && mapGridVisibility.IsVisible(new Pos2d(entity.Grid.X, entity.Grid.Y)), 1);
            BindNativeEntityView((info, grid, owner) => map13Trees.TryCreate(
                info.PlacementId, info.EntityClassId, grid, info.State, owner), map13Trees.TrySetGrid);
        }
    }
}
