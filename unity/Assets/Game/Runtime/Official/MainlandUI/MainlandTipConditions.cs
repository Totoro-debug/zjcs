using System;
using System.Collections.Generic;
using Zjcs.Official.HomeTipDots;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MainlandUI
{
    public sealed class MainlandTipMapInfo { public int GroupId, TagId; }
    public sealed class MainlandRecommendedRegion { public int SubRank; public long CombatRating; }
    public sealed class MainlandGalaxyTipData { public int EggCount, Layer; }
    public interface IMainlandTipCondition
    {
        bool IsMet();
        IDisposable Observe(Action changed);
    }
    public interface IMainlandTipState
    {
        bool PlayerAvailable { get; }
        long CombatRating { get; }
        int SubRank { get; }
        IEnumerable<int> AloneMapEntryIds { get; }
        IEnumerable<MainlandAloneMapData> AloneMaps { get; }
        event Action<int, int, int> AloneStatusUpdated;
        event Action<int> MapStatusUpdated, ItemCountUpdated;
        event Action<string> StoryCountUpdated;
        event Action CombatRatingUpdated, SubRankUpdated, NewDay;
        event Action<int> SeasonSignedDaysUpdated;
        event Action AloneMapAdded;
        event Action<bool> SeasonRecordUpdated;
        event Action<int> GalaxyDataUpdated, GalaxyEggUpdated, GalaxyLayerCleared, GalaxyStoryRead;
        bool AloneMapIsTargetStatus(int id, int status);
        bool IsAloneMapCleared(int id);
        IMainlandTipCondition AloneFinishRewardCondition(int id);
        IMainlandTipCondition Condition(int id);
        MainlandTipMapInfo MapInfo(int id);
        IEnumerable<int> MapGroupTags(int groupId);
        bool IsMapGroupAllMapRegionActive(int groupId, int tag);
        bool TryGetRecommendedRegion(int groupId, int tag, out MainlandRecommendedRegion region);
        int RankSuppression(int playerSubRank, int targetSubRank);
        long ItemAmount(int id);
        long StoryCount(string name);
        bool Compare(long value, int comparison, long target);
        int SeasonSignableDayCount(int season);
        bool TryGetGalaxy(int group, out MainlandGalaxyTipData data);
        int MaximumGalaxyLayer(int group);
        int CanEnterGalaxyLayer(int group, int layer);
        string FirstUnreadGalaxyStory(int group);
        ProfessionTipDotAchievementKey GalaxyAchievementKey(int group);
    }

    [Serializable] public sealed class TipDotStoryPlayCountConditionNode : TipDotConditionNodeBase
    {
        public string StoryName;
        public long Count;
        public int Op;
        public IMainlandTipState Services { get; set; }
        public override void Init() { base.Init(); Services.StoryCountUpdated += Updated; }
        public override void Release() { if (Services.PlayerAvailable) Services.StoryCountUpdated -= Updated; base.Release(); }
        private void Updated(string name) { if (name == StoryName) SetDirty(); }
        public override bool CheckShowTip() => Services.Compare(Services.StoryCount(StoryName), Op, Count);
        public override TipDotNodeBase Clone() => new TipDotStoryPlayCountConditionNode { StoryName = StoryName, Count = Count, Op = Op };
    }
    [Serializable] public sealed class TipDotItemCountConditionNode : TipDotConditionNodeBase
    {
        public int ItemId, Count;
        public IMainlandTipState Services { get; set; }
        public override void Init() { base.Init(); Services.ItemCountUpdated += Updated; }
        public override void Release() { if (Services.PlayerAvailable) Services.ItemCountUpdated -= Updated; base.Release(); }
        private void Updated(int id) { if (id == ItemId) SetDirty(); }
        public override bool CheckShowTip()
        {
            if (!Services.PlayerAvailable) return false;
            long count = Services.ItemAmount(ItemId);
            if (count < Count) return false;
            TipDotInfo.Data = count.ToString(); return true;
        }
        public override TipDotNodeBase Clone() => new TipDotItemCountConditionNode { ItemId = ItemId, Count = Count };
    }
    [Serializable] public sealed class TipDotPlayerConditionCondtionNode : TipDotConditionNodeBase
    {
        public int ConditionClassId;
        public bool IsReverse;
        private IMainlandTipCondition mCondition;
        private IDisposable registration;
        public IMainlandTipState Services { get; set; }
        public override void Init()
        { base.Init(); mCondition = Services.Condition(ConditionClassId); if (mCondition != null) registration = mCondition.Observe(SetDirty); }
        public override void Release() { registration?.Dispose(); registration = null; base.Release(); }
        public override bool CheckShowTip()
        { if (!Services.PlayerAvailable || mCondition == null) return false; bool met = mCondition.IsMet(); return IsReverse ? !met : met; }
        public override TipDotNodeBase Clone() => new TipDotPlayerConditionCondtionNode { ConditionClassId = ConditionClassId, IsReverse = IsReverse };
    }
    [Serializable] public sealed class TipDotMapGroupTagComplatedConditionNode : TipDotConditionNodeBase
    {
        public int MapGroupId;
        public IMainlandTipState Services { get; set; }
        public override void Init() { base.Init(); Services.MapStatusUpdated += Updated; }
        public override void Release() { if (Services.PlayerAvailable) Services.MapStatusUpdated -= Updated; base.Release(); }
        private void Updated(int id)
        { var map = Services.MapInfo(id); if (map.GroupId == MapGroupId && map.TagId > 0) SetDirty(); }
        public override bool CheckShowTip()
        { foreach (int tag in Services.MapGroupTags(MapGroupId)) if (!Services.IsMapGroupAllMapRegionActive(MapGroupId, tag)) return false; return true; }
        public override TipDotNodeBase Clone() => new TipDotMapGroupTagComplatedConditionNode { MapGroupId = MapGroupId };
    }
    [Serializable] public sealed class TipDotMapGroupRecommendCombatRatingConditionNode : TipDotConditionNodeBase
    {
        public int MapGroupId, TagId;
        public IMainlandTipState Services { get; set; }
        public override void Init()
        { base.Init(); Services.CombatRatingUpdated += SetDirty; Services.MapStatusUpdated += Updated; Services.SubRankUpdated += SetDirty; }
        public override void Release()
        {
            if (Services.PlayerAvailable) { Services.CombatRatingUpdated -= SetDirty; Services.MapStatusUpdated -= Updated; Services.SubRankUpdated -= SetDirty; }
            base.Release();
        }
        private void Updated(int id)
        { var map = Services.MapInfo(id); if (map != null && map.GroupId == MapGroupId && (TagId <= 0 || map.TagId == TagId)) SetDirty(); }
        public override bool CheckShowTip()
        {
            if (!Services.PlayerAvailable || !Services.TryGetRecommendedRegion(MapGroupId, TagId, out var region)) return false;
            if (Services.RankSuppression(Services.SubRank, region.SubRank) > 0) return true;
            return Services.CombatRating >= region.CombatRating;
        }
        public override TipDotNodeBase Clone() => new TipDotMapGroupRecommendCombatRatingConditionNode { MapGroupId = MapGroupId, TagId = TagId };
    }

    public sealed class MapGalaxyNodeInstanceInfo : BaseNodeInstanceInfo
    {
        public int MapGroupId;
        public MapGalaxyNodeInstanceInfo(int id) => MapGroupId = id;
        public override string GetInstanceDesc() => $"MapGroupId: {MapGroupId}";
        public override bool Equals(object obj) => obj is MapGalaxyNodeInstanceInfo value && value.MapGroupId == MapGroupId;
        public override int GetHashCode() => HashCode.Combine(MapGroupId);
    }
    public sealed class AloneMapEntryIdNodeInstanceInfo : BaseNodeInstanceInfo
    {
        public int AloneMapEntryId;
        public AloneMapEntryIdNodeInstanceInfo(int id) => AloneMapEntryId = id;
        public override string GetInstanceDesc() => $"AloneMapEntryId: {AloneMapEntryId}";
        public override bool Equals(object obj) => obj is AloneMapEntryIdNodeInstanceInfo value && value.AloneMapEntryId == AloneMapEntryId;
        public override int GetHashCode() => HashCode.Combine(AloneMapEntryId);
    }
    [Serializable] public abstract class TipDotMapGalaxyBaseConditionNode : TipDotConditionNodeBase
    {
        protected int mMapGroupId;
        public IMainlandTipState Services { get; set; }
        public override void Init() { base.Init(); if (NodeKey.InstanceInfo is MapGalaxyNodeInstanceInfo value) mMapGroupId = value.MapGroupId; }
        protected void Updated(int group) { if (mMapGroupId == group) SetDirty(); }
    }
    [Serializable] public sealed class TipDotMapGalaxyHasEggConditionNode : TipDotMapGalaxyBaseConditionNode
    {
        public override void Init() { base.Init(); Services.GalaxyDataUpdated += Updated; Services.GalaxyEggUpdated += Updated; }
        public override void Release() { Services.GalaxyDataUpdated -= Updated; Services.GalaxyEggUpdated -= Updated; base.Release(); }
        public override bool CheckShowTip() => Services.TryGetGalaxy(mMapGroupId, out var data) && data.EggCount != 0;
        public override TipDotNodeBase Clone() => new TipDotMapGalaxyHasEggConditionNode();
    }
    [Serializable] public sealed class TipDotMapGalaxyHasStoryConditionNode : TipDotMapGalaxyBaseConditionNode
    {
        public override void Init() { base.Init(); Services.GalaxyDataUpdated += Updated; Services.GalaxyStoryRead += Updated; }
        public override void Release() { Services.GalaxyDataUpdated -= Updated; Services.GalaxyStoryRead -= Updated; base.Release(); }
        public override bool CheckShowTip() => Services.FirstUnreadGalaxyStory(mMapGroupId) != null;
        public override TipDotNodeBase Clone() => new TipDotMapGalaxyHasStoryConditionNode();
    }
    [Serializable] public sealed class TipDotMapGalaxyCanEnterNextConditionNode : TipDotMapGalaxyBaseConditionNode
    {
        public override void Init()
        { base.Init(); Services.GalaxyDataUpdated += Updated; Services.GalaxyLayerCleared += Updated; Services.GalaxyEggUpdated += Updated; Services.NewDay += SetDirty; }
        public override void Release()
        { Services.GalaxyDataUpdated -= Updated; Services.GalaxyLayerCleared -= Updated; Services.GalaxyEggUpdated -= Updated; Services.NewDay -= SetDirty; base.Release(); }
        public override bool CheckShowTip()
        {
            if (!Services.TryGetGalaxy(mMapGroupId, out var data) || Services.MaximumGalaxyLayer(mMapGroupId) <= data.Layer) return false;
            return Services.CanEnterGalaxyLayer(mMapGroupId, data.Layer + 1) == 0;
        }
        public override TipDotNodeBase Clone() => new TipDotMapGalaxyCanEnterNextConditionNode();
    }
    [Serializable] public sealed class TipDotMapGalaxyAchievementConditionNode : TipDotAchievementConditionNode
    {
        public IMainlandTipState Services { get; set; }
        public override void Init()
        { base.Init(); if (NodeKey.InstanceInfo is MapGalaxyNodeInstanceInfo value) mDataKeys.Add(Services.GalaxyAchievementKey(value.MapGroupId)); }
        public override TipDotNodeBase Clone()
        { var node = new TipDotMapGalaxyAchievementConditionNode(); node.Fill(this); return node; }
    }
    [Serializable] public sealed class TipDotMapAnyAloneMapStatusIsMetConditionNode : TipDotConditionNodeBase
    {
        public int TargetStatus;
        private readonly HashSet<int> mAloneMapClassIdSet = new HashSet<int>();
        private bool mShowed;
        public IMainlandTipState Services { get; set; }
        public override void Init()
        {
            base.Init(); foreach (int id in Services.AloneMapEntryIds) mAloneMapClassIdSet.Add(id);
            Services.AloneStatusUpdated += Updated; mShowed = AnyIsMet();
        }
        public override void Release()
        { if (Services.PlayerAvailable) Services.AloneStatusUpdated -= Updated; mAloneMapClassIdSet.Clear(); base.Release(); }
        public override bool CheckShowTip() => mShowed;
        private void Updated(int id, int previous, int current)
        {
            if (previous != TargetStatus && current != TargetStatus) return;
            bool value = AnyIsMet(); if (value != mShowed) { mShowed = value; SetDirty(); }
        }
        private bool AnyIsMet()
        { bool value = false; foreach (int id in mAloneMapClassIdSet) value |= Services.AloneMapIsTargetStatus(id, TargetStatus); return value; }
        public override TipDotNodeBase Clone() => new TipDotMapAnyAloneMapStatusIsMetConditionNode { TargetStatus = TargetStatus };
    }
    [Serializable] public sealed class TipDotMapHaveAnyAloneMapClearedConditionNode : TipDotConditionNodeBase
    {
        private readonly HashSet<int> mAloneMapClassIdSet = new HashSet<int>();
        private readonly Dictionary<int, IDisposable> registrations = new Dictionary<int, IDisposable>();
        public IMainlandTipState Services { get; set; }
        public override void Init()
        {
            base.Init(); foreach (int id in Services.AloneMapEntryIds) mAloneMapClassIdSet.Add(id);
            Services.AloneStatusUpdated += OnAlone; Services.MapStatusUpdated += OnMap;
        }
        public override void Release()
        {
            if (Services.PlayerAvailable) { Services.MapStatusUpdated -= OnMap; Services.AloneStatusUpdated -= OnAlone; }
            mAloneMapClassIdSet.Clear(); foreach (var registration in registrations.Values) registration.Dispose(); registrations.Clear(); base.Release();
        }
        private void OnMap(int id) { if (mAloneMapClassIdSet.Contains(id)) SetDirty(); }
        private void OnAlone(int id, int previous, int current) { if (previous == 2 || current == 2) SetDirty(); }
        public override bool CheckShowTip()
        {
            bool value = false;
            foreach (int id in mAloneMapClassIdSet)
            {
                var condition = Services.AloneFinishRewardCondition(id);
                if (CheckCondition(id, condition)) value |= Services.IsAloneMapCleared(id);
            }
            return value;
        }
        private bool CheckCondition(int id, IMainlandTipCondition condition)
        {
            if (condition == null) return true;
            if (!condition.IsMet())
            { if (!registrations.ContainsKey(id)) registrations.Add(id, condition.Observe(SetDirty)); return false; }
            if (registrations.TryGetValue(id, out var registration)) { registrations.Remove(id); registration.Dispose(); }
            return true;
        }
        public override TipDotNodeBase Clone() => new TipDotMapHaveAnyAloneMapClearedConditionNode();
    }
    public sealed class AstologicalDestinyNodeInstanceInfo : BaseNodeInstanceInfo
    {
        public int Season;
        public AstologicalDestinyNodeInstanceInfo(int season) => Season = season;
        public override string GetInstanceDesc() => $"season_{Season}";
        public override bool Equals(object obj) => obj is AstologicalDestinyNodeInstanceInfo info && info.Season == Season;
        public override int GetHashCode() => HashCode.Combine(Season);
    }
    [Serializable] public sealed class TipDotSeasonCanSignNode : TipDotConditionNodeBase
    {
        public int SeasonId;
        private AstologicalDestinyNodeInstanceInfo mInfo;
        public IMainlandTipState Services { get; set; }
        public override void Init()
        {
            base.Init(); mInfo = GetInstanceInfo<AstologicalDestinyNodeInstanceInfo>();
            if (mInfo == null && SeasonId > 0) mInfo = new AstologicalDestinyNodeInstanceInfo(SeasonId);
            Services.NewDay += SetDirty; Services.SeasonRecordUpdated += RecordUpdated; Services.SeasonSignedDaysUpdated += Signed;
        }
        private void RecordUpdated(bool recordEnded) { if (recordEnded) SetDirty(); }
        private void Signed(int season) { if (mInfo != null && season == mInfo.Season) SetDirty(); }
        public override void Release()
        {
            Services.NewDay -= SetDirty;
            if (Services.PlayerAvailable) { Services.SeasonRecordUpdated -= RecordUpdated; Services.SeasonSignedDaysUpdated -= Signed; }
            base.Release();
        }
        public override bool CheckShowTip() => mInfo != null && Services.SeasonSignableDayCount(mInfo.Season) > 0;
        public override TipDotNodeBase Clone() => new TipDotSeasonCanSignNode { SeasonId = SeasonId };
    }
    [Serializable] public sealed class TipDotLinkMapGalaxyItemNode : TipDotDynamicLinkNodeBase
    {
        public List<int> MapGalaxyGroupIds;
        public IMainlandTipState Services { get; set; }
        public override void Init() { base.Init(); InitLinkNode(); }
        public override void InitLinkNode()
        {
            if (!Services.PlayerAvailable) return;
            var nodes = new List<TipDotNodeKey>();
            foreach (int id in MapGalaxyGroupIds) nodes.Add(new TipDotNodeKey(LinkNodeKey.GraphName, LinkNodeKey.NodeName, new MapGalaxyNodeInstanceInfo(id)));
            ((IDynamicTipDotNodeManager)NodeManager).ConnectNodes(NodeKey, nodes);
        }
        public override TipDotNodeBase Clone()
        { var node = new TipDotLinkMapGalaxyItemNode(); node.Fill((TipDotNodeBase)this); return node; }
        public override void Fill(TipDotNodeBase source)
        {
            if (!(source is TipDotLinkMapGalaxyItemNode value)) throw new ArgumentException("Wrong original galaxy tip link type", nameof(source));
            MapGalaxyGroupIds = value.MapGalaxyGroupIds == null ? null : new List<int>(value.MapGalaxyGroupIds); mNodeSelector = value.mNodeSelector?.Clone();
        }
    }
    [Serializable] public sealed class TipDotLinkMapAloneItemNode : TipDotDynamicLinkNodeBase
    {
        public MonoDictionary<int, TipDotGraphNode> MapAloneGraphNode;
        private readonly List<TipDotNodeKey> mKeyBuffer = new List<TipDotNodeKey>();
        public IMainlandTipState Services { get; set; }
        public override void Init() { base.Init(); Services.AloneMapAdded += InitLinkNode; InitLinkNode(); }
        public override void Release() { if (Services.PlayerAvailable) Services.AloneMapAdded -= InitLinkNode; base.Release(); }
        public override void InitLinkNode()
        {
            if (!Services.PlayerAvailable) return;
            mKeyBuffer.Clear();
            foreach (var data in Services.AloneMaps)
                if (!data.Finished && MapAloneGraphNode.TryGetValue(data.AloneMapEntryId, out var graphNode))
                {
                    var key = graphNode.GetNodeKey(); mKeyBuffer.Add(new TipDotNodeKey(key.GraphName, key.NodeName, new AloneMapEntryIdNodeInstanceInfo(data.AloneMapEntryId)));
                }
            if (mKeyBuffer.Count != 0) ((IDynamicTipDotNodeManager)NodeManager).ConnectNodes(NodeKey, mKeyBuffer);
        }
        public override TipDotNodeBase Clone() { var node = new TipDotLinkMapAloneItemNode(); node.Fill((TipDotNodeBase)this); return node; }
        public override void Fill(TipDotNodeBase source)
        {
            if (!(source is TipDotLinkMapAloneItemNode value)) throw new ArgumentException("Wrong original alone-map tip link type", nameof(source));
            MapAloneGraphNode = value.MapAloneGraphNode == null ? null : new MonoDictionary<int, TipDotGraphNode>();
            if (MapAloneGraphNode != null) foreach (var pair in value.MapAloneGraphNode) MapAloneGraphNode.Add(pair.Key, pair.Value);
            mNodeSelector = value.mNodeSelector?.Clone();
        }
    }
}
