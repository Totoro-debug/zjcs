using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.HomeExperienceUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.HomeExperienceRules;
using Zjcs.Official.ItemSources;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        internal Zjcs.Offline.PartnersUI.OfflinePartnerLocalizationService HomeLocalization { get; private set; }
        internal Zjcs.Official.HomeHudUI.IHomePlayerUiServices TreasureWindowPlayer => storage;
        internal int TreasureCurrentSeason
        {
            get {
                homeExperienceTables ??= OfflineHomeExperienceConfiguration.LoadDefault().CreateTables();
                return homeExperienceTables.AstrologicalSeasonConfigParser.GetSeasonByRank(((SubRank)profile.Save.Player.SubRank).ToRank());
            }
        }
        public OfflineTreasureItemSourceBindings CreateTreasureItemSourceBindings(
            Action<OfflineItemSourceNavigation> navigate, Action<string,object[]> broadcast, Func<int?> localArenaSeason = null)
        {
            var source = Resources.Load<TextAsset>("Treasure/treasure-item-sources")
                ?? throw new InvalidOperationException("Original treasure source configuration is unavailable.");
            var catalog = OfflineItemSourceCatalog.Parse(source.text);
            return new OfflineTreasureItemSourceBindings(catalog,
                new NativeTreasureSourceServices(this, catalog, JObject.Parse(source.text), navigate, broadcast, localArenaSeason));
        }

        // One read-only projection of the actual home profile, furniture ledger, map and season owners.
        // Every query reads the current Save object because successful transactions replace that object.
        sealed class NativeTreasureSourceServices : IOfflineTreasureItemSourceServices, IItemSourceTables, IItemSourcePlayer, IItemSourceGachaTable
        {
            readonly HomeFeatureRuntime home;
            readonly OfflineItemSourceCatalog catalog;
            readonly Dictionary<int,int> pieces;
            readonly Dictionary<int,ItemSourceFurnitureInfo> furniture;
            readonly List<TreasureGachaSeries> series;
            readonly Dictionary<int,OfflineItemSourceGacha> sourceSeries;
            readonly Dictionary<int,TreasureCondition> poolConditions;
            readonly HashSet<string> navigationKeys;
            readonly Zjcs.Official.HomeConditions.HomeConditionRules conditions;
            readonly OfflineHomeConditionPlayer conditionPlayer;
            readonly OfflineHomeFunctionLimits functionLimits;
            readonly OfflineArenaRewardSeason rewardSeason;
            readonly Action<OfflineItemSourceNavigation> navigate;
            readonly Action<string,object[]> broadcast;
            public IItemSourcePlayer Player => this;
            public IItemSourceTables Tables => this;
            public IItemSourceGachaTable Gachas => this;
            public int ChestGachaItemId { get; }
            public ArenaSeasonLimitedTreasureInfoParser Arena { get; }
            public NativeTreasureSourceServices(HomeFeatureRuntime home, OfflineItemSourceCatalog catalog, JObject data,
                Action<OfflineItemSourceNavigation> navigate, Action<string,object[]> broadcast, Func<int?> localArenaSeason)
            {
                this.home = home; this.catalog = catalog;
                this.navigate = navigate ?? throw new ArgumentNullException(nameof(navigate));
                this.broadcast = broadcast ?? throw new ArgumentNullException(nameof(broadcast));
                ChestGachaItemId = data["SourceSettings"].Value<int>("ChestGachaItemId");
                var pairs = data["TreasurePairs"].ToObject<ItemSourceTreasureInfo[]>();
                pieces = pairs.ToDictionary(row => row.TreasurePieceId, row => row.ClassId);
                Arena = new ArenaSeasonLimitedTreasureInfoParser(data["Arena"].ToObject<ArenaSeasonLimitedTreasureInfo[]>(), pairs, ReportError);
                // OfflineArenaSession has no local season controller yet. Its future owner supplies this callback.
                rewardSeason = new OfflineArenaRewardSeason(localArenaSeason ?? (() => null), () => home.TreasureCurrentSeason);
                var configuration = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
                furniture = configuration.Rows("furniture").ToDictionary(row => Convert.ToInt32(row["ClassId"]),
                    row => new ItemSourceFurnitureInfo { ClassId = Convert.ToInt32(row["ClassId"]) });
                if (!furniture.ContainsKey(ChestGachaItemId)) throw new InvalidOperationException("The original source furniture is not bound to the current home.");
                conditions = configuration.CreateConditions(home.partnerCatalog.Conditions);
                conditionPlayer = new OfflineHomeConditionPlayer(configuration, () => home.profile.Save,
                    home.HasFurnitureForSkin, mapConditionProgress: home.MapRegionProgress);
                functionLimits = new OfflineHomeFunctionLimits(configuration, home.partnerCatalog.Conditions, () => conditionPlayer);
                navigationKeys = new HashSet<string>(data["NavigateRows"].Select(row => row.Value<string>("NavigateKey")), StringComparer.Ordinal);
                var rawConditions = data["GachaConditions"].ToDictionary(row => row.Value<int>("ClassId"), row => row["Condition"]);
                poolConditions = rawConditions.ToDictionary(row => row.Key, row => new TreasureCondition {
                    ClassId = row.Key, Type = row.Value.Value<string>("_type"), MapClassId = row.Value.Value<int?>("MapClassId") ?? 0,
                    Rank = row.Value.Value<int?>("Rank") ?? 0, Days = row.Value.Value<int?>("Days") ?? 0,
                    IsOnlyRank = row.Value.Value<bool?>("IsOnlyRank") ?? false, Op = row.Value.Value<string>("Op") });
                series = data["Gachas"].Select(row => new TreasureGachaSeries {
                    ChestGachaId = row.Value<int>("ChestGachaId"), Order = row.Value<int>("Order"), MapClassId = row.Value<int>("MapClassId"),
                    ChestGachaItems = row["ChestGachaItems"].Values<int>().ToArray(), ConditionType = row["Condition"].Value<string>("_type"),
                    ConditionMapClassId = row["Condition"].Value<int?>("MapClassId") ?? 0,
                    ConditionIds = row["Condition"]["Ids"]?.Values<int>().ToArray(), PreviewDuration = row.Value<int>("PreviewDuration") }).ToList();
                // Use the current original source table, independently of historical gacha presentation data.
                series.Sort((left,right) => left.Order.CompareTo(right.Order));
                foreach (var row in series) ValidatePool(row, rawConditions);
                sourceSeries = series.ToDictionary(row => row.ChestGachaId, row => new OfflineItemSourceGacha {
                    ChestGachaId = row.ChestGachaId, ChestGachaItems = Array.AsReadOnly(row.ChestGachaItems), Condition = new GachaCondition(this,row.ChestGachaId) });
            }
            void ValidatePool(TreasureGachaSeries row, IReadOnlyDictionary<int,JToken> rawConditions)
            {
                // The shared local predicate's initial map check must be redundant with the original condition.
                if (row.ConditionType == "MapUnlockCondition") {
                    if (row.ConditionMapClassId != row.MapClassId)
                        throw new InvalidOperationException("Rebind the original source pool map condition.");
                    return;
                }
                if (row.ConditionType != "CompositeAndCondition" || row.ConditionIds == null || row.ConditionIds.Length == 0
                    || rawConditions[row.ConditionIds[0]].Value<string>("_type") != "MapUnlockCondition"
                    || rawConditions[row.ConditionIds[0]].Value<int>("MapClassId") != row.MapClassId)
                    throw new InvalidOperationException("Rebind the original source composite condition.");
                foreach (int id in row.ConditionIds) {
                    var raw = rawConditions[id]; string type = raw.Value<string>("_type");
                    if (type != "MapUnlockCondition" && type != "ServerRankUnlockDaysCondition"
                        || type == "ServerRankUnlockDaysCondition" && (raw.Value<bool>("UseMergeActivityBoost")
                            || !new[] { ">", "<", "=", "<=", "!=", ">=" }.Contains(raw.Value<string>("Op"))))
                        throw new InvalidOperationException("Bind the original source condition before querying it: " + id);
                }
            }
            public bool HasItem(int id,long count) => conditionPlayer.GetItemAmount(id) >= count;
            public bool RegionIsActived(int map,int region) => conditionPlayer.RegionIsActived(map,region);
            public bool IsArenaFunctionLimited => functionLimits.IsLimited(58);
            public int ArenaAwardSeasonId => rewardSeason.Current;
            public ItemSourceFurnitureInfo GetFurniture(int id) => furniture.TryGetValue(id,out var row) ? row : null;
            public ItemSourceRegionInfo GetRegionByDropItemId(int id) {
                var row = catalog.GetDropRegion(id);
                return row == null ? null : new ItemSourceRegionInfo { ClassId = row.MapClassId, Region = row.Region };
            }
            public bool IsTreasurePiece(int id) => pieces.ContainsKey(id);
            public int GetTreasureIdByPieceId(int id) => pieces.TryGetValue(id,out int whole) ? whole : 0;
            public IEnumerable<OfflineItemSourceGacha> SortedGachas() => series.Select(row => sourceSeries[row.ChestGachaId]);
            public IEnumerable<int> GetGachaIdsByTreasureId(int id) {
                int whole = pieces.TryGetValue(id,out int value) ? value : id;
                var ids = series.Where(row => row.ChestGachaItems.Contains(whole)).Select(row => row.ChestGachaId).ToList();
                return ids.Count == 0 ? null : ids;
            }
            public bool IsConditionMet(int id,IItemSourcePlayer player) => OfflineTreasureGachaPoolConditions.IsSeriesOpen(
                series.First(row => row.ChestGachaId == id), home.profile.Save.Player, DateTime.Now, home.profile.Save.CreatedAtUnixSeconds,
                key => poolConditions.TryGetValue(key,out var condition) ? condition : null, out _);
            public bool IsBlockConditionMet(int id) => conditions.IsMet(id,conditionPlayer);
            public bool IsNavigateKeyDefined(string key) => navigationKeys.Contains(key);
            public void Navigate(OfflineItemSourceNavigation data) => navigate(data);
            public void Broadcast(string key,object[] args) => broadcast(key,args);
            public void ReportError(string method) => Debug.LogError("Original treasure item source: " + method);
            sealed class GachaCondition : IItemSourceCondition {
                readonly NativeTreasureSourceServices owner; readonly int id;
                public GachaCondition(NativeTreasureSourceServices owner,int id) { this.owner = owner; this.id = id; }
                public bool IsMet(IItemSourcePlayer player) => owner.IsConditionMet(id,player);
            }
        }
    }
}
