using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading;
using Cysharp.Threading.Tasks;
using Zjcs.Offline.Home;
using Zjcs.Offline.Progression;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.MainlandUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.MainlandUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeTipDots;
using Zjcs.Official.Partners;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private InitialMainlandTipServices initialMainlandTips;
        private bool NeedsInitialMainlandTips => (profile.Save.Player.InitialWeaponType == 0
            || File.Exists(Path.Combine(slots.GetSlotDirectory(slotId), "initial-mainline.json"))) && StoryStatus("FirstEnterMap") != 2;
        private sealed class InitialMainlandTipServices : IMainlandTipState, IMainlandMapTipServices,
            IMainlandTeamChallengeTipServices, IMainlandChallengeSkillTipServices, IDisposable
        {
            private readonly HomeFeatureRuntime home;
            private readonly OfflineMainlandSelectionData data;
            private readonly OfflineHomeHudConditions conditions;
            private readonly Dictionary<int, ConditionAdapter> adapters = new Dictionary<int, ConditionAdapter>();
            private readonly Dictionary<string, long> stories = new Dictionary<string, long>();
            private readonly Dictionary<int, long> amounts = new Dictionary<int, long>();
            private DateTime day;
            public InitialMainlandTipServices(HomeFeatureRuntime home)
            {
                this.home = home; data = OfflineMainlandSelectionData.LoadDefault();
                var configuration = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
                int firstTrace = (int)OfflineHomeMainlineTaskData.LoadDefault().CopyTaskSettings()["TaskFirstTraceConditionId"];
                conditions = new OfflineHomeHudConditions(home.profile, configuration, OfficialPartnerAssetCatalog.LoadDefault().Conditions,
                    firstTrace, home.HasFurnitureForSkin, () => false, () => false,
                    group => { if (!home.NeedsInitialMainlandTips && home.initialMainlandTips == null)
                        throw new InvalidOperationException("Initial galaxy state queried outside onboarding.");
                        return false; }, home.CalculateInitialMainlandConditionProgress);
                MapProgressAchievements = data.MapProgressAchievements.Select(row => new MainlandMapProgressAchievement {
                    Id = (int)row["Id"], MapClassId = (int)row["MapClassId"], MapProgress = (int)row["MapProgress"] }).ToArray();
                day = DateTime.Now.Date;
            }
            internal void BindNode(TipDotNodeBase node)
            {
                if (node is TipDotFunctionTypeHasNewConditionNode fresh) fresh.Services = home.InitialMainlandNewFunctions;
                var property = node.GetType().GetProperty("Services");
                if (property != null && property.PropertyType.IsInstanceOfType(this)) property.SetValue(node, this);
            }
            internal void Synchronize()
            {
                if (day != DateTime.Now.Date) { day = DateTime.Now.Date; NewDay?.Invoke(); }
                foreach (var name in stories.Keys.ToArray())
                {
                    long count = home.StoryCount(name);
                    if (stories[name] == count) continue;
                    stories[name] = count; StoryCountUpdated?.Invoke(name); conditions.NotifyStoryCountUpdate();
                }
                foreach (int id in amounts.Keys.ToArray())
                {
                    long count = home.profile.InventoryCount(id);
                    if (amounts[id] == count) continue;
                    amounts[id] = count; ItemCountUpdated?.Invoke(id); conditions.NotifyItemCountUpdate();
                }
            }
            public bool PlayerAvailable => home.profile.Save.Player != null;
            public long CombatRating => home.DailyDungeonProgression.EvaluateProps(DateTimeOffset.UtcNow.ToUnixTimeSeconds()).CombatRating;
            public int SubRank => home.profile.Save.Player.SubRank;
            public IEnumerable<int> AloneMapEntryIds => data.AloneWorlds.Select(row => (int)row["AloneMapEntryId"]);
            public IEnumerable<MainlandAloneMapData> AloneMaps
            {
                get
                {
                    RequireNoAloneRecords();
                    return Array.Empty<MainlandAloneMapData>();
                }
            }
            private void RequireNoAloneRecords()
            {
                if (home.profile.Save.World.AloneWorldStatuses.Count != 0)
                    throw new NotSupportedException("Advanced alone-map state requires its map owner.");
            }
            public event Action<int, int, int> AloneStatusUpdated;
            public event Action<int> MapStatusUpdated, ItemCountUpdated;
            public event Action<string> StoryCountUpdated;
            public event Action CombatRatingUpdated, SubRankUpdated, NewDay;
            public event Action<int> SeasonSignedDaysUpdated;
            public event Action AloneMapAdded;
            public event Action<bool> SeasonRecordUpdated;
            public event Action<int> GalaxyDataUpdated, GalaxyEggUpdated, GalaxyLayerCleared, GalaxyStoryRead;
            public bool AloneMapIsTargetStatus(int id, int status)
            { RequireNoAloneRecords(); return false; } // Source missing-data branch.
            public bool IsAloneMapCleared(int id)
            { RequireNoAloneRecords(); return false; } // Source requires an existing Normal record first.
            public IMainlandTipCondition AloneFinishRewardCondition(int id)
                => Condition((int)data.AloneWorlds.Single(row => (int)row["AloneMapEntryId"] == id)["FinishRewardConditionId"]);
            public IMainlandTipCondition Condition(int id)
            {
                var condition = conditions.GetCondition(id);
                if (condition == null) return null;
                if (!adapters.TryGetValue(id, out var adapter)) adapters.Add(id, adapter = new ConditionAdapter(conditions, condition));
                return adapter;
            }
            public MainlandTipMapInfo MapInfo(int id)
            {
                var row = data.MapInfos.SingleOrDefault(value => (int)value["ClassId"] == id);
                return row == null ? null : new MainlandTipMapInfo { GroupId = (int)row["MapGroupId"], TagId = (int)row["MapTagId"] };
            }
            public IEnumerable<int> MapGroupTags(int group) => data.MapInfos.Where(row => (int)row["MapGroupId"] == group)
                .Select(row => (int)row["MapTagId"]).Where(tag => tag > 0).Distinct();
            public bool IsMapGroupAllMapRegionActive(int group, int tag)
            {
                // The original first-map profile has an empty MapRegionStatusDict.
                // Every configured group/tag therefore contains an inactive map.
                var maps = data.MapInfos.Where(row => (int)row["MapGroupId"] == group && (int)row["MapTagId"] == tag).ToArray();
                if (maps.Length == 0) return false;
                return maps.All(row => home.InitialMainlandAllRegionsActive((int)row["ClassId"]));
            }
            public bool TryGetRecommendedRegion(int group, int tag, out MainlandRecommendedRegion region)
            {
                // MapUtils.GetGroupCurrentMapClassIdForWorld returns -1 when
                // TryGetMapRegionStatusList fails for the first configured map.
                region = null; return false;
            }
            public int RankSuppression(int source, int target) => throw new NotSupportedException("No initial recommended region can reach rank suppression.");
            public long ItemAmount(int id)
            { long count = home.profile.InventoryCount(id); amounts[id] = count; return count; }
            public long StoryCount(string name)
            { long count = home.StoryCount(name); stories[name] = count; return count; }
            public bool Compare(long actual, int comparison, long target)
            {
                string[] operations = { "==", ">", "<", ">=", "<=", "!=" };
                if ((uint)comparison >= operations.Length) throw new ArgumentOutOfRangeException(nameof(comparison));
                return OfficialHomeRules.Compare(operations[comparison], actual, target);
            }
            public int SeasonSignableDayCount(int season)
            {
                if (home.profile.Save.Player.HasActiveSeasonRecord) throw new NotSupportedException("Season signing belongs to its season owner.");
                return 0;
            }
            public bool TryGetGalaxy(int group, out MainlandGalaxyTipData value) { value = null; return false; }
            public int MaximumGalaxyLayer(int group) => throw new NotSupportedException("No initial galaxy record can reach layer queries.");
            public int CanEnterGalaxyLayer(int group, int layer) => throw new NotSupportedException("Galaxy entry belongs to its map owner.");
            public string FirstUnreadGalaxyStory(int group) => null;
            public ProfessionTipDotAchievementKey GalaxyAchievementKey(int group)
            {
                var groups = data.GalaxyAchievementKeys.Where(row => (int)row["MapGroupId"] == group).Select(row => (int)row["Group"]).Distinct().ToArray();
                return new ProfessionTipDotAchievementKey { AchievementType = 31, GroupId = groups.Length == 0 ? -1 : groups.Single() };
            }
            public IReadOnlyList<MainlandMapProgressAchievement> MapProgressAchievements { get; }
            public event Action MapProgressAchievementUpdated;
            public int WorldMapProgress(int map) => home.CalculateInitialMainlandProgress(map);
            public bool CanGetAchievementReward(int id)
            {
                // New profiles have no MapProgressInAdventure achievement data.
                // Player.IsCanGetAchievementReward returns false for that absence.
                return false;
            }
            public bool IsFunctionLimited(int type) => home.rules.IsFunctionLimited(type);
            public MainlandTeamChallengePass CurrentPassData => null;
            public void HookStatus(Action<MainlandTeamChallengeStatus> callback) { }
            public void UnhookStatus(Action<MainlandTeamChallengeStatus> callback) { }
            public void HookPass(Action<MainlandTeamChallengePass> callback) { }
            public void UnhookPass(Action<MainlandTeamChallengePass> callback) { }
            public int SeasonStatus => throw new NotSupportedException("Challenge season state requires its challenge owner.");
            public IDisposable SubscribeRefresh(Action callback) => new ReleaseAction(null);
            public UniTask<MainlandChallengePlayer> QueryLatestPlayer(CancellationToken token)
                => throw new NotSupportedException("A new character has no challenge preparation request.");
            public bool PlanFunctionEnabled(int type) => throw new NotSupportedException("Challenge plans belong to their challenge owner.");
            public bool TryGetPlanIndex(object reference, out int index) { index = 0; throw new NotSupportedException("Challenge plan lookup is outside initial entry."); }
            public bool IsPlanContentUsable(int type, int index) => throw new NotSupportedException("Challenge plans belong to their challenge owner.");
            public bool ShowSkillRedDot(int plan, int type) => throw new NotSupportedException("Challenge skill tips require challenge state.");
            public void Dispose() => conditions.Dispose();
            private sealed class ConditionAdapter : IMainlandTipCondition
            {
                private readonly OfflineHomeHudConditions owner;
                private readonly IHomeHudCondition condition;
                public ConditionAdapter(OfflineHomeHudConditions owner, IHomeHudCondition condition) { this.owner = owner; this.condition = condition; }
                public bool IsMet() => owner.IsMet(condition);
                public IDisposable Observe(Action callback)
                { owner.Register(condition, callback); return new ReleaseAction(() => owner.Deregister(condition, callback)); }
            }
            private sealed class ReleaseAction : IDisposable
            {
                private Action release;
                public ReleaseAction(Action release) => this.release = release;
                public void Dispose() { var callback = release; release = null; callback?.Invoke(); }
            }
        }
    }
}
