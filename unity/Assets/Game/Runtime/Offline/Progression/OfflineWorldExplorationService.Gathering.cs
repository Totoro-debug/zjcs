using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEngine;

namespace Zjcs.Offline.Progression
{
    [Serializable] public sealed class OfficialMapGatheringSite
    {
        public int MapClassId, PlacementId, EntityClassId, Region, Area, X, Y, RefreshGroup, RefreshInterval;
        public int[] RuleIds;
    }
    [Serializable] public sealed class OfficialMapGatheringComponent { public string Type, Json; }
    [Serializable] public sealed class OfficialMapGatheringTemplate
    {
        public int MapClassId, EntityClassId, TypeId;
        public int[] RuleIds;
        public string ModelPath;
        public OfficialMapGatheringComponent[] Components;
    }
    [Serializable] public sealed class OfficialMapGatheringGroup
    {
        public int Id, Radius;
        public int[] EntityIds, Weights;
    }
    [Serializable] public sealed class OfficialMapGatheringReward
    {
        public int MapClassId;
        public OfficialExploreRewardRule Rule;
    }
    [Serializable] public sealed class OfficialMapGatheringMapStatus
    {
        public int ClassId;
        public bool SupportMapPrivateRegion, SupportMapPublicRegion, IsDefaultPublicMap;
    }
    [Serializable] public sealed class OfficialMapGatheringData
    {
        public string manifest;
        public OfficialMapGatheringSite[] sites;
        public OfficialMapGatheringTemplate[] templates;
        public OfficialMapGatheringGroup[] groups;
        public OfficialMapGatheringReward[] rewards;
        public OfficialMapGatheringMapStatus[] maps;
    }

    public sealed class OfficialMapGatheringCatalog
    {
        public OfficialMapGatheringData Data { get; }
        public OfficialMapGatheringCatalog(string json)
        {
            Data = JsonUtility.FromJson<OfficialMapGatheringData>(json);
            if (string.IsNullOrEmpty(Data?.manifest) || Data.sites == null || Data.rewards == null || Data.templates == null || Data.groups == null || Data.maps == null
                || Data.sites.Select(v => (v.MapClassId, v.PlacementId)).Distinct().Count() != Data.sites.Length
                || Data.rewards.Select(v => (v.MapClassId, v.Rule.Id)).Distinct().Count() != Data.rewards.Length
                || Data.templates.Select(v => (v.MapClassId, v.EntityClassId)).Distinct().Count() != Data.templates.Length
                || Data.groups.Select(v => v.Id).Distinct().Count() != Data.groups.Length
                || Data.groups.Any(v => v.Radius < 0 || v.EntityIds == null || v.Weights == null || v.EntityIds.Length == 0
                    || v.EntityIds.Length != v.Weights.Length || v.Weights.Any(weight => weight <= 0))
                || Data.templates.Any(v => v.RuleIds == null || v.Components == null || string.IsNullOrEmpty(v.ModelPath)
                    || v.RuleIds.Any(id => !Data.rewards.Any(r => r.MapClassId == v.MapClassId && r.Rule.Id == id)))
                || Data.sites.Any(v => v.RuleIds == null || v.RuleIds.Any(id =>
                    !Data.rewards.Any(r => r.MapClassId == v.MapClassId && r.Rule.Id == id))
                    || !Data.templates.Any(t => t.MapClassId == v.MapClassId && t.EntityClassId == v.EntityClassId)
                    || v.RefreshInterval > 0 && !Data.groups.Any(g => g.Id == v.RefreshGroup
                        && g.EntityIds.All(id => Data.templates.Any(t => t.MapClassId == v.MapClassId && t.EntityClassId == id)))))
                throw new InvalidDataException("Official shared gathering bindings are incomplete.");
            // The generator selects the original first matching map-group/tag
            // rule. JsonUtility constructs an empty object for JSON null.
            foreach (var reward in Data.rewards) reward.Rule.Condition = null;
        }
        public OfficialMapGatheringSite Find(int map, int placement) =>
            Data.sites.SingleOrDefault(v => v.MapClassId == map && v.PlacementId == placement);
        public OfficialMapGatheringTemplate Template(int map, int entity) =>
            Data.templates.Single(v => v.MapClassId == map && v.EntityClassId == entity);
        public OfficialMapGatheringGroup Group(int group) => Data.groups.Single(v => v.Id == group);
        public static string CompletionTag(int map, int placement) => "map" + map + ":entity:" + placement;
        public static OfficialMapGatheringCatalog Load()
        {
            var asset = Resources.Load<TextAsset>("World/MapModules/gathering");
            if (asset == null) throw new InvalidDataException("Official shared gathering data is missing.");
            return new OfficialMapGatheringCatalog(asset.text);
        }
    }

    public sealed partial class OfflineWorldExplorationService
    {
        public ProgressionResult PrepareMapGatherableRefresh(OfficialMapGatheringCatalog catalog, int map, int placement, long now)
        {
            session.Reload();
            var site = catalog.Find(map, placement);
            var state = session.Save.World.MapInteractions.SingleOrDefault(v => v.MapClassId == map && v.PlacementId == placement);
            if (site == null || site.RefreshInterval <= 0 || state?.EntityClassId > 0)
                return Failure(string.Empty, ProgressionResultStatus.Unchanged);
            return session.ApplyInventoryTransaction("map-gathering-prepare:" + map + ":" + placement, save =>
            {
                var next = save.World.MapInteractions.SingleOrDefault(v => v.MapClassId == map && v.PlacementId == placement);
                if (next == null) save.World.MapInteractions.Add(next = new OfflineMapInteractionState {
                    MapClassId = map, PlacementId = placement, AvailableAt = now });
                next.EntityClassId = site.EntityClassId; next.GridX = site.X; next.GridY = site.Y; next.PendingRefresh = true;
            });
        }

        public ProgressionResult CollectMapGatherable(OfficialMapGatheringCatalog catalog, int map, int placement,
            long now, out IReadOnlyDictionary<int, long> awards)
        {
            if (catalog == null) throw new ArgumentNullException(nameof(catalog));
            session.Reload();
            var output = new Dictionary<int, long>();
            awards = output;
            var site = catalog.Find(map, placement);
            if (site == null || now <= 0) return Failure("Invalid gathering placement.", ProgressionResultStatus.InvalidState);
            string tag = OfficialMapGatheringCatalog.CompletionTag(map, placement);
            bool refreshes = site.RefreshInterval > 0;
            if (!refreshes && session.Save.World.CompletedEntityTags.Contains(tag)) return Failure(string.Empty, ProgressionResultStatus.Unchanged);
            if (refreshes && !OfflineMapStaminaService.Available(session.Save, map, placement, now))
                return Failure(string.Empty, ProgressionResultStatus.NotReady);
            var previous = session.Save.World.MapInteractions.SingleOrDefault(v => v.MapClassId == map && v.PlacementId == placement);
            if (refreshes && previous?.PendingRefresh == true) return Failure(string.Empty, ProgressionResultStatus.NotReady);
            int entityClass = previous?.EntityClassId > 0 ? previous.EntityClassId : site.EntityClassId;
            var template = catalog.Template(map, entityClass);
            var rules = catalog.Data.rewards.Where(v => v.MapClassId == map).Select(v => v.Rule).ToArray();
            string receipt = "map-gathering:" + map + ":" + placement + (refreshes ? ":" + (previous?.Generation ?? 0) : string.Empty);
            var result = session.ApplyInventoryTransaction(receipt, save =>
            {
                var context = new OfflineExploreContext { MapClassId = map, Region = site.Region };
                foreach (int id in template.RuleIds) GrantRule(save, id, context, now, output, rules);
                if (!refreshes) save.World.CompletedEntityTags.Add(tag);
                else
                {
                    var state = save.World.MapInteractions.SingleOrDefault(v => v.MapClassId == map && v.PlacementId == placement);
                    if (state == null) save.World.MapInteractions.Add(state = new OfflineMapInteractionState { MapClassId = map, PlacementId = placement });
                    if (state.EntityClassId == 0)
                    { state.EntityClassId = site.EntityClassId; state.GridX = site.X; state.GridY = site.Y; }
                    state.Generation++;
                    state.AvailableAt = checked(now + site.RefreshInterval);
                    state.PendingRefresh = true;
                }
            }, entityClass, 1);
            if (!result.IsApplied) output.Clear();
            return result;
        }

        public ProgressionResult RefreshMapGatherable(OfficialMapGatheringCatalog catalog, int map, int placement,
            long now, IReadOnlyList<OfflineExplorePoint> legalCells)
        {
            session.Reload();
            var site = catalog.Find(map, placement);
            var state = session.Save.World.MapInteractions.SingleOrDefault(v => v.MapClassId == map && v.PlacementId == placement);
            if (site == null || site.RefreshInterval <= 0 || state?.PendingRefresh != true || state.AvailableAt > now)
                return Failure(string.Empty, ProgressionResultStatus.Unchanged);
            var group = catalog.Group(site.RefreshGroup);
            var cells = (legalCells ?? Array.Empty<OfflineExplorePoint>()).GroupBy(v => (v.X, v.Y)).Select(v => v.First()).ToArray();
            if (cells.Any(v => (long)(v.X - site.X) * (v.X - site.X) + (long)(v.Y - site.Y) * (v.Y - site.Y) > (long)group.Radius * group.Radius))
                return Failure("Gathering refresh cell is outside the original anchor range.", ProgressionResultStatus.InvalidState);
            if (cells.Length == 0) return Failure(string.Empty, ProgressionResultStatus.NotReady);
            return session.ApplyInventoryTransaction("map-gathering-refresh:" + map + ":" + placement + ":" + state.Generation, save =>
            {
                var next = save.World.MapInteractions.Single(v => v.MapClassId == map && v.PlacementId == placement);
                int variant = Choose(group.Weights, ref save.Player.InventoryRandomState);
                var cell = cells[Math.Min(cells.Length - 1, (int)(RewardRandom(ref save.Player.InventoryRandomState) * cells.Length))];
                next.EntityClassId = group.EntityIds[variant];
                next.GridX = cell.X; next.GridY = cell.Y; next.PendingRefresh = false;
            });
        }
    }
}
