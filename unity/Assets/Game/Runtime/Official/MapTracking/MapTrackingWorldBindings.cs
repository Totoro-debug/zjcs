using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.World.NativeTerrain.Common;
using Zjcs.Official.World.Map13MiniMap;

namespace Zjcs.Official.MapTracking
{
    public sealed class TrackingWorldEntity : ITrackingEntity, IEquatable<TrackingWorldEntity>
    {
        public object Native;
        public int ClassId;
        public int PlacementId { get; set; }
        public EcEntityIdentifier Id { get; set; }
        public Pos2d Grid;
        public int Area;
        public List<Pos2d> BodyOffsets;
        public bool Equals(TrackingWorldEntity other) => ReferenceEquals(this, other)
            || !ReferenceEquals(other, null) && Native != null && ReferenceEquals(Native, other.Native);
        public override bool Equals(object other) => other is TrackingWorldEntity entity && Equals(entity);
        public override int GetHashCode() => System.Runtime.CompilerServices.RuntimeHelpers.GetHashCode(Native ?? this);
        public static bool operator ==(TrackingWorldEntity left, TrackingWorldEntity right)
            => ReferenceEquals(left, right) || !ReferenceEquals(left, null) && left.Equals(right);
        public static bool operator !=(TrackingWorldEntity left, TrackingWorldEntity right) => !(left == right);
    }
    public interface ITrackingMapWorld
    {
        MiniMapResourcePointManager ResourcePoints { get; }
        ITrackingPanelPlayer Player { get; }
        ITrackingFacts Facts { get; }
        HashSet<int> ItemDirectionTriggerTypes { get; }
        Pos2d PlayerGrid { get; }
        Vector3 WorldPos { get; }
        Vector3 GridToPos(Pos2d grid);
        List<Pos2d> RegionPositions(int area);
        Pos2d ItemRegionCenter(int area, int mapClassId, int itemId);
        bool IsNormalMonster(int monsterId);
        bool TryMonsterEntities(int monsterId, out IEnumerable<TrackingWorldEntity> entities);
        TrackingWorldEntity FindEntity(EcEntityIdentifier id);
        void InvalidTarget(MapBasePosListGuiderData data);
        event Action<TrackingWorldEntity> EntityAdded;
        event Action<TrackingWorldEntity> EntityRemoved;
        event Action<TrackingWorldEntity> EntityDestroyed;
        event Action<TrackingWorldEntity> StageInteracted;
    }
}
