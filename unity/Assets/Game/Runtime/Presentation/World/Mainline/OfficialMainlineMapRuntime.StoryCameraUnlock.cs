using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Official.World.NativeTerrain.Common;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        private void ValidateNativeStoryUnlockShape(Map10RuntimeStoryNode node)
        {
            // All pinned island camera-unlock nodes have a null managed range.
            // Keep that distinct from an empty or unsupported custom range.
            var data = JObject.Parse(node.sourceJson);
            if ((long?)data["ShapeRangeProviderData"]?["ShapeRangeProvider"]?["rid"] != -2
                || StoryNext(node, "UnlockRadius") != 0)
                throw new InvalidDataException("Restore the original camera-unlock range binding before executing it.");
            if (mapGridVisibility == null || gridFog == null)
                throw new InvalidOperationException("The original camera-unlock node requires live grid visibility and fog.");
        }

        private void ShowNativeStoryUnlock(Map10RuntimeStoryNode node, Vector2 target)
        {
            var data = JObject.Parse(node.sourceJson);
            var points = new List<Pos2d>();
            var grid = new Pos2d((int)target.x, (int)target.y);
            if (!StoryCameraFlag(node, "IsOnlyClient"))
                points.AddRange(GetNativeStoryAreaPositions(grid, (int)data["UnlockRadius"]));
            if (points.Count == 0) return;
            var agent = gridFog.Agent;
            agent.SetUnlockCellSrcPosOverridePos(grid);
            agent.BanCloudControllerReveal(false);
            try
            {
                foreach (var point in points)
                    mapGridVisibility.Component.UnlockOneCell(point, !StoryCameraFlag(node, "IsImmediatelyUnlock"));
            }
            finally { agent.SetUnlockCellSrcPosOverridePos(null); }
            // Local replacement for the server's durable visibility update.
            SaveLocalProgress();
        }

        private IEnumerable<Pos2d> GetNativeStoryAreaPositions(Pos2d target, int radius)
        {
            // MapUtils.GetMapAreaPosByRadius from the client, using the real
            // shared AreaAgent and its authored ordered position list.
            var shared = mainlineSharedWorld.Assemblies;
            var position = Activator.CreateInstance(shared.CommonType("Pos2d"), target.X, target.Y);
            var agent = mainlineSharedWorld.Root.AreaAgent;
            int area = (int)agent.GetType().GetMethod("GridToArea").Invoke(agent, new[] { position });
            if (area < 0) yield break;
            var info = NativeMap14SharedPrefabs.Get(agent, "Info");
            var areaInfo = info.GetType().GetMethod("GetAreaInfo").Invoke(info, new object[] { area });
            if (areaInfo == null) yield break;
            if (radius == 0) { yield return target; yield break; }
            foreach (object original in (IEnumerable)NativeMap14SharedPrefabs.Get(areaInfo, "PosList"))
            {
                var point = new Pos2d((int)NativeMap14SharedPrefabs.Get(original, "X"),
                    (int)NativeMap14SharedPrefabs.Get(original, "Y"));
                if (radius < 0 || Pos2d.Distance(target, point) <= radius) yield return point;
            }
        }
    }
}
