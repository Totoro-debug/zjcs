using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.Home;

namespace Zjcs.Offline.HomeDecorationUI
{
    // Bind the already retained current tables to all three original controllers.
    // ItemInfo objects belong to the enclosing item scope; keep their identity.
    public sealed class OfflineHomeDecorationCatalog
    {
        readonly Dictionary<int, HomeDecorationItemType> itemTypes;
        readonly OfficialCurrentHomeRuleAssetCatalog tables;
        readonly Func<int, IProfessionItemInfo> resolveItem;
        readonly Dictionary<int, IProfessionItemInfo> items = new Dictionary<int, IProfessionItemInfo>();
        public List<EFurniture> FurnitureSortOrder { get; }
        public List<HomeThemeType> ThemeSortOrder { get; }
        public List<HomeEnvironmentType> EnvironmentSortOrder { get; }
        public IHomeDecorationSkinParser<EFurniture> FurnitureParser { get; }
        public IHomeDecorationSkinParser<HomeThemeType> ThemeParser { get; }
        public IHomeDecorationSkinParser<HomeEnvironmentType> EnvironmentParser { get; }

        public OfflineHomeDecorationCatalog(OfficialCurrentHomeRuleAssetCatalog tables,
            Func<int, IProfessionItemInfo> resolveItem)
        {
            if (!tables) throw new ArgumentNullException(nameof(tables));
            this.tables = tables;
            this.resolveItem = resolveItem ?? throw new ArgumentNullException(nameof(resolveItem));
            var order = tables.Record("home_decoration");
            FurnitureSortOrder = Order<EFurniture>(order["EFurnitureSortOrder"]);
            ThemeSortOrder = Order<HomeThemeType>(order["HomeThemeTypeSortOrder"]);
            EnvironmentSortOrder = Order<HomeEnvironmentType>(order["HomeEnvironmentTypeSortOrder"]);
            itemTypes = tables.Rows("item").ToDictionary(row => Convert.ToInt32(row["ClassId"]),
                row => (HomeDecorationItemType)Convert.ToInt32(row["ItemType"]));
            FurnitureParser = new Parser<EFurniture>(tables.Rows("furniture_skin"), "FurnitureType", GetItemInfo);
            ThemeParser = new Parser<HomeThemeType>(tables.Rows("home_theme_skin"), "ThemeType", GetItemInfo);
            EnvironmentParser = new Parser<HomeEnvironmentType>(tables.Rows("home_environment_skin"), "EnvironmentType", GetItemInfo);
        }

        static List<T> Order<T>(object value) where T : Enum => ((IEnumerable<object>)value)
            .Select(item => (T)Enum.ToObject(typeof(T), Convert.ToInt32(item))).ToList();

        public IProfessionItemInfo GetItemInfo(int itemId)
        {
            if (!itemTypes.ContainsKey(itemId)) return null;
            if (!items.TryGetValue(itemId, out var item)) items.Add(itemId, item = resolveItem(itemId));
            return item;
        }
        public HomeDecorationItemType GetItemType(IProfessionItemInfo item) => itemTypes[item.ClassId];

        public void BindSelectionRules(OfficialHomeRules rules)
        {
            if (rules == null) throw new ArgumentNullException(nameof(rules));
            // The same current records drive the original lists and the existing
            // saved-selection transaction. Do not retain an older selection allowlist.
            rules.Data.furnitureSkins = tables.Rows("furniture_skin").Select(row => new HomeFurnitureSkinRecord {
                skinItemId = Convert.ToInt32(row["SkinItemId"]), furnitureType = Convert.ToInt32(row["FurnitureType"]),
                prefabName = (string)row["PrefabName"], isDefault = (bool)row["IsDefault"], order = Convert.ToInt32(row["Order"])
            }).ToArray();
            rules.Data.themeSkins = tables.Rows("home_theme_skin").Select(row => new HomeThemeSkinRecord {
                skinItemId = Convert.ToInt32(row["SkinItemId"]), themeType = Convert.ToInt32(row["ThemeType"]),
                prefabName = (string)row["PrefabName"], isDefault = (bool)row["IsDefault"], order = Convert.ToInt32(row["Order"])
            }).ToArray();
            rules.Data.environmentSkins = tables.Rows("home_environment_skin").Select(row => new HomeEnvironmentSkinRecord {
                skinItemId = Convert.ToInt32(row["SkinItemId"]), environmentType = Convert.ToInt32(row["EnvironmentType"]),
                prefabName = (string)row["PrefabName"], isDefault = (bool)row["IsDefault"], order = Convert.ToInt32(row["Order"])
            }).ToArray();
        }

        sealed class Parser<T> : IHomeDecorationSkinParser<T> where T : Enum
        {
            readonly Dictionary<int, HomeDecorationSkinInfo<T>> byId = new Dictionary<int, HomeDecorationSkinInfo<T>>();
            readonly Dictionary<T, List<HomeDecorationSkinInfo<T>>> groups = new Dictionary<T, List<HomeDecorationSkinInfo<T>>>();
            public Parser(IEnumerable<Dictionary<string, object>> rows, string typeField,
                Func<int, IProfessionItemInfo> resolveItem)
            {
                foreach (var row in rows) {
                    int id = Convert.ToInt32(row["SkinItemId"]);
                    var item = resolveItem(id);
                    if (item == null || item.ClassId != id)
                        throw new InvalidOperationException("Bind the original decoration ItemInfo before its parser: " + id);
                    var skin = new HomeDecorationSkinInfo<T> {
                        SkinItemId = id, Type = (T)Enum.ToObject(typeof(T), Convert.ToInt32(row[typeField])),
                        IsDefault = (bool)row["IsDefault"], Order = Convert.ToInt32(row["Order"]), ItemInfo = item
                    };
                    byId.Add(id, skin);
                    if (!groups.TryGetValue(skin.Type, out var group)) groups.Add(skin.Type, group = new List<HomeDecorationSkinInfo<T>>());
                    group.Add(skin);
                }
            }
            public HomeDecorationSkinInfo<T> Get(int itemId) => byId.TryGetValue(itemId, out var value) ? value : null;
            public HomeDecorationSkinInfo<T> GetDefaultSkin(T type)
            {
                groups.TryGetValue(type, out var values);
                // Original parsers scan the category's source order and return
                // its first default. Missing categories have no invented fallback.
                foreach (var value in values) if (value.IsDefault) return value;
                return null;
            }
        }
    }
}
