using System.IO;
using UnityEngine;
using Zjcs.Offline.World;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private MapGridPoint? storyRegionPreviousGrid;
        private bool storyRegionIsMove;

        // MapPositionJudgeBaseNode registers the existing player grid as its
        // first update. EnterMapRegionConditionNode resets mIsMove on map entry.
        private void InitializeStoryRegionEntry()
        {
            storyRegionPreviousGrid = navigation.currentGrid;
            storyRegionIsMove = false;
        }

        private void RecordStoryRegionPosition(MapGridPoint previous, MapGridPoint current)
        {
            storyRegionPreviousGrid = previous;
            if (!previous.Equals(current)) storyRegionIsMove = true;
        }

        private bool IsStoryRegionEntryMet(Map10RuntimeStoryNode node)
        {
            var fields = JsonUtility.FromJson<StoryEnterRegionFields>(node.sourceJson);
            if (fields == null || fields.RegionId < -1 || fields.RegionStatus < 0 || fields.RegionStatus > 2)
                throw new InvalidDataException("Invalid original story region-entry parameters.");
            if (closed || session == null || avatar == null || fields.MapClassId != mapClassId
                || !storyRegionPreviousGrid.HasValue) return false;
            // The original wildcard exits before movement and status checks.
            if (fields.RegionId == -1) return true;
            if ((fields.OnlyCheckMove != 0 || storyRegionIsMove)
                && QueryStoryMapRegion(storyRegionPreviousGrid.Value) == fields.RegionId) return false;
            if (QueryStoryMapRegion(navigation.currentGrid) != fields.RegionId) return false;
            return fields.RegionStatus == 0
                || fields.RegionStatus == (regions.IsPublicRegion(fields.RegionId) ? 2 : 1);
        }
    }
}
