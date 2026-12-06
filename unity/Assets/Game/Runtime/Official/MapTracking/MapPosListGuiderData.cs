using Object = UnityEngine.Object;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using MultiLanguageText = Zjcs.Official.WorldUI.WorldMultiLanguageText;
using Zjcs.Official.World.NativeTerrain.Common;
using EcEntityIdentifier = Zjcs.Official.StoryPlayables.EcEntityIdentifier;
namespace Zjcs.Official.MapTracking
{
using Object = UnityEngine.Object;
public class MapPosListGuiderData : MapBasePosListGuiderData
{
    public int LogicEntityId;
    public override MapEntityGuiderType GuiderType => MapEntityGuiderType.PosList;
    public override System.Collections.Generic.List<Pos2d> PosList => Facts.EntityBody(MapClassId, LogicEntityId);
    public override string Icon => Facts.EntityIcon(MapClassId, LogicEntityId);
    public int GetMapClassId() => MapClassId;
    public override UnityEngine.GameObject GetSpineHead(ITrackingResources resourceLoader, TrackingHeadSlot slot, ref TrackingDisposableBag disposableBag)
        => TrackingHead.Create(resourceLoader, Facts.EntityHeadPath(MapClassId, LogicEntityId), slot, ref disposableBag);
    public override bool IsTargetEntity(ITrackingEntity entity) => LogicEntityId == entity.PlacementId;
}
}
