using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEngine;
using Zjcs.Offline.Story;
using Zjcs.Offline.World.NativeMap14SharedEntities;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class StoryNearestEntityFields
        {
            public int MapClassId, RegionId, EntityType, EntityRegionStatus;
        }

        private Map10RuntimeEntity ResolveNearestStoryEntity(Map10RuntimeStoryNode node)
        {
            var fields = JsonUtility.FromJson<StoryNearestEntityFields>(node.sourceJson);
            if (fields == null || fields.MapClassId != mapClassId || avatar == null) return null;
            if (mainlineSharedWorld?.IsLoaded != true)
                throw new InvalidOperationException("Load the original world before querying the nearest story entity.");
            object Read(object value, string name) => NativeMap14SharedPrefabs.Get(value, name);
            object Component(object entity, string name) => entity.GetType().GetMethod("GetComponent", new[] { typeof(Type) })
                .Invoke(entity, new object[] { mainlineSharedWorld.Assemblies.CommonType(name) });
            var parser = mainlineSharedWorld.Configuration.Manager.GetParser(mainlineSharedWorld.Assemblies.CommonType("MapRegionInfoParser"));
            var candidates = new List<object>();
            foreach (DictionaryEntry entry in (IDictionary)Read(mainlineSharedWorld.Root.Container, "EntityDict"))
            {
                int placement = mainlineSharedWorld.GetPlacementId(Read(entry.Value, "Id"));
                // The client query enumerates MyEntityDict. Only include entities
                // whose actual local display has been mounted, in container order.
                if (mapEntities.ContainsKey(placement) && entityView.FindEntityObject(placement) != null)
                    candidates.Add(entry.Value);
            }
            object nearest = StoryNearestEntityQuery.Find(candidates, entity =>
            {
                object grid = Component(entity, "GridTransformComponent");
                if (grid == null) return (int?)null;
                object pos = Read(grid, "Pos");
                return Math.Abs((int)Read(pos, "X") - navigation.currentGrid.X)
                    + Math.Abs((int)Read(pos, "Y") - navigation.currentGrid.Y);
            }, entity =>
            {
                object stage = Component(entity, "WorldStageComponent");
                if (stage == null || Convert.ToInt32(Read(Read(stage, "Info"), "StageWorldType")) != fields.EntityType)
                    return false;
                object position = Read(Component(entity, "GridTransformComponent"), "Pos");
                int area = (int)mainlineSharedWorld.Data.Navigation.GetType().GetMethod("GridToArea")
                    .Invoke(mainlineSharedWorld.Data.Navigation, new[] { position });
                int region = (int)parser.GetType().GetMethod("AreaToRegion").Invoke(parser, new object[] { mapClassId, area });
                return region == fields.RegionId;
            });
            return nearest == null ? null : mapEntities[mainlineSharedWorld.GetPlacementId(Read(nearest, "Id"))];
        }
    }
}
