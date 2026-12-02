using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json;
using Zjcs.Offline.Progression;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ItemSources;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using SourceType = Zjcs.Official.ItemSources.ItemSourceType;

namespace Zjcs.Offline.TreasureUI
{
    // A request to the existing navigation owner, retaining the original NavigateData parameters.
    // The numeric identities are the selected original ENavigateType values, not new saved state.
    public enum OfflineItemSourceNavigateType { None = 0, Exception = 1, NavigateKey = 3, ChestGachaPanel = 13, MapRegion = 103 }
    public sealed class OfflineItemSourceNavigation
    {
        public OfflineItemSourceNavigateType Type;
        public string NavigateKey;
        public int ChestGachaId, SourceItemId, ElementType, MapClassId, MapRegion;
        public bool HasChestParameters;
        public IWindowOperator WindowOperator;
    }
    public sealed class OfflineItemSourceGacha
    {
        public int ChestGachaId;
        public IReadOnlyCollection<int> ChestGachaItems;
        public IItemSourceCondition Condition;
    }
    public interface IOfflineTreasureItemSourceServices
    {
        IItemSourcePlayer Player { get; }
        IItemSourceTables Tables { get; }
        bool IsTreasurePiece(int itemId);
        int GetTreasureIdByPieceId(int itemId);
        IEnumerable<OfflineItemSourceGacha> SortedGachas();
        bool IsBlockConditionMet(int conditionId);
        bool IsNavigateKeyDefined(string key);
        void Navigate(OfflineItemSourceNavigation data);
        void Broadcast(string key, object[] arguments);
    }

    // The selected original client handlers projected into the common native item-detail row.
    // Rules and text are captured when the row opens; navigation reads current pools when clicked.
    public sealed class OfflineTreasureItemSourceBindings
    {
        readonly OfflineItemSourceCatalog catalog;
        readonly IOfflineTreasureItemSourceServices services;
        readonly ItemSourceRules rules;
        public OfflineTreasureItemSourceBindings(OfflineItemSourceCatalog catalog, IOfflineTreasureItemSourceServices services)
        {
            this.catalog = catalog ?? throw new ArgumentNullException(nameof(catalog));
            this.services = services ?? throw new ArgumentNullException(nameof(services));
            rules = new ItemSourceRules(services.Tables);
        }
        public IReadOnlyList<ItemDetailSource> Sources(int itemId)
        {
            var result = new List<ItemDetailSource>();
            foreach (var entry in catalog.GetSources(itemId))
            {
                var row = new ItemDetailSource { Type = (Zjcs.Official.ProfessionUI.ItemSourceType)(int)entry.Type };
                row.Hidden = entry.BlockCondition != 0 && services.IsBlockConditionMet(entry.BlockCondition);
                if (!row.Hidden)
                {
                    Describe(entry, out row.DescriptionKey, out row.DescriptionArguments);
                    row.Limited = rules.IsSourceLimited(new ItemSourceData(itemId, entry.Type), services.Player, out var reason);
                    // ClientItemSourceArenaSeasonLimitedTreasureHandler extends the common limit result.
                    if (row.Limited && reason.LimitCode == ItemSourceLimitCode.ArenaSeasonLimitedTreasure
                        && TryDisplaySeason(itemId, out int season))
                        reason.Args = new object[] { new CultureTextArg("astrological_season_" + season + "_name") };
                    var capturedReason = reason;
                    row.BroadcastLimit = () => services.Broadcast("ItemInfoDialog.Limit." + capturedReason.LimitCode, capturedReason.Args);
                    row.Navigate = (owner, required) => {
                        var navigation = CreateNavigation(entry, owner);
                        // Original ItemSourceItem ignores TryGetNavigateData's bool and rejects only Exception.
                        if (navigation.Type != OfflineItemSourceNavigateType.Exception) services.Navigate(navigation);
                    };
                }
                result.Add(row);
            }
            return result.AsReadOnly();
        }
        bool TryDisplaySeason(int itemId, out int season)
        {
            int current = services.Tables.Arena.GetSeasonInterval(services.Player.ArenaAwardSeasonId);
            return services.Tables.Arena.TryGetDisplaySeasonInterval(itemId, current, out season);
        }
        void Describe(OfflineItemSourceCatalog.Entry entry, out string key, out object[] args)
        {
            args = Array.Empty<object>();
            switch (entry.Type)
            {
                case SourceType.PreciousChestGacha:
                case SourceType.ElementChestGacha:
                    key = "ItemSourceType." + entry.Type; return;
                case SourceType.WorldExploreTreasure:
                    var region = services.Tables.GetRegionByDropItemId(entry.ItemId);
                    key = region == null ? string.Empty : "ItemSourceType.WorldExploreTreasure";
                    if (region != null) args = new object[] { new CultureTextArg("region_" + region.ClassId + "_" + region.Region) };
                    return;
                case SourceType.ArenaSeasonLimitedTreasure:
                    if (TryDisplaySeason(entry.ItemId, out int season)) {
                        key = "ui_item_source_arena_season_limited";
                        args = new object[] { new CultureTextArg("astrological_season_" + season + "_name") };
                    } else key = "ItemSourceType.ArenaSeasonLimitedTreasure";
                    return;
                case SourceType.Navigate:
                    var parameters = JsonConvert.DeserializeObject<Dictionary<string, string>>(entry.Parameter);
                    key = parameters != null && parameters.TryGetValue("DescKey", out var text) ? text : string.Empty;
                    return;
                default: throw new InvalidOperationException("Bind the original client source handler: " + entry.Type);
            }
        }
        OfflineItemSourceNavigation NamedNavigation(string key)
        {
            if (key == null || !services.IsNavigateKeyDefined(key))
                return new OfflineItemSourceNavigation { Type = OfflineItemSourceNavigateType.Exception };
            return new OfflineItemSourceNavigation { Type = OfflineItemSourceNavigateType.NavigateKey, NavigateKey = key };
        }
        OfflineItemSourceNavigation CreateNavigation(OfflineItemSourceCatalog.Entry entry, IWindowOperator owner)
        {
            switch (entry.Type)
            {
                case SourceType.PreciousChestGacha:
                    int treasure = entry.ItemId;
                    if (services.IsTreasurePiece(treasure)) treasure = services.GetTreasureIdByPieceId(treasure);
                    int seriesId = -1;
                    foreach (var series in services.SortedGachas())
                        if (series.Condition.IsMet(services.Player) && series.ChestGachaItems.Contains(treasure)) {
                            seriesId = series.ChestGachaId; break;
                        }
                    return seriesId <= 0
                        ? new OfflineItemSourceNavigation { Type = OfflineItemSourceNavigateType.ChestGachaPanel }
                        : new OfflineItemSourceNavigation { Type = OfflineItemSourceNavigateType.ChestGachaPanel,
                            HasChestParameters = true, ChestGachaId = seriesId, SourceItemId = treasure, WindowOperator = owner };
                case SourceType.ElementChestGacha:
                    return new OfflineItemSourceNavigation { Type = OfflineItemSourceNavigateType.ChestGachaPanel,
                        HasChestParameters = true, ElementType = entry.Element, SourceItemId = entry.ItemId, WindowOperator = owner };
                case SourceType.WorldExploreTreasure:
                    var region = services.Tables.GetRegionByDropItemId(entry.ItemId);
                    if (region == null) {
                        services.Tables.ReportError("CreatRegionDataByMapDropItem");
                        return new OfflineItemSourceNavigation { Type = OfflineItemSourceNavigateType.Exception };
                    }
                    return new OfflineItemSourceNavigation { Type = OfflineItemSourceNavigateType.MapRegion,
                        MapClassId = region.ClassId, MapRegion = region.Region };
                case SourceType.ArenaSeasonLimitedTreasure: return NamedNavigation("ArenaPanel");
                case SourceType.Navigate:
                    var parameters = JsonConvert.DeserializeObject<Dictionary<string, string>>(entry.Parameter);
                    return parameters != null && parameters.TryGetValue("NavigateKey", out var key)
                        ? NamedNavigation(key) : new OfflineItemSourceNavigation();
                default: throw new InvalidOperationException("Bind the original source navigation: " + entry.Type);
            }
        }
    }
}
