using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeDecorationUI;
using Zjcs.Offline.HomeUI;

public static class HomeDecorationCatalogValidation
{
    sealed class Item : IProfessionItemInfo
    {
        public int ClassId { get; set; }
        public string Icon => null;
        public string IconEffect => null;
        public Quality Quality => Quality.White;
        public bool CanOverlap => false;
        public object GetFakeIcon() => null;
    }
    static int checks;
    static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
        checks++;
    }
    public static void Run()
    {
        try {
            string project = Environment.GetEnvironmentVariable("ZJCS_DECORATION_PROJECT");
            Require(!string.IsNullOrEmpty(project) && Path.GetFullPath(Application.dataPath).Equals(
                Path.Combine(Path.GetFullPath(project), "Assets"), StringComparison.OrdinalIgnoreCase),
                "Use the owning independent validation project");
            var source = OfficialCurrentHomeRuleAssetCatalog.LoadDefault();
            int resolutions = 0;
            var catalog = new OfflineHomeDecorationCatalog(source, id => { resolutions++; return new Item { ClassId = id }; });
            Require(catalog.FurnitureSortOrder.Select(value => (int)value).SequenceEqual(new[] { 0, 7, 2, 3, 1, 12, 6, 8, 9, 5, 4, 10, 13 })
                && catalog.ThemeSortOrder.Select(value => (int)value).SequenceEqual(new[] { 1, 3, 2 })
                && catalog.EnvironmentSortOrder.Select(value => (int)value).SequenceEqual(new[] { 1 }),
                "The three current source sort orders load without numeric resorting");
            Verify(catalog.FurnitureParser, source.Rows("furniture_skin"), "FurnitureType", HomeDecorationItemType.FurnitureSkin, catalog);
            Verify(catalog.ThemeParser, source.Rows("home_theme_skin"), "ThemeType", HomeDecorationItemType.HomeThemeSkin, catalog);
            Verify(catalog.EnvironmentParser, source.Rows("home_environment_skin"), "EnvironmentType", HomeDecorationItemType.HomeEnvironmentSkin, catalog);
            Require(resolutions == 88, "All skin parsers share the item scope's 88 cached original ItemInfo objects");
            var texts = OfflineHomeDecorationTexts.LoadDefault();
            Require(new[] { "furniture_skin", "home_theme_skin", "home_environment_skin" }.SelectMany(source.Rows)
                .Select(row => "item_" + row["SkinItemId"] + "_name").All(key => !string.IsNullOrEmpty(texts.Text(key)) && texts.Text(key) != key),
                "Every current decoration, including newer IDs, resolves its packaged original name");
            Require(texts.Text("ui_home_skin_furniture_tab") == "家具" && texts.Text("ui_home_skin_theme_tab") == "装饰"
                && texts.Text("ui_home_skin_environment_tab") == "环境", "Original main-tab captions remain in their own categories");
            Require(texts.Text("ui_null") == "ui_null" && texts.Text("{0}") == "{0}" && texts.Text(null) == string.Empty,
                "Missing/literal/empty keys retain the original localization fallback");
            Require(catalog.GetItemInfo(-1) == null && catalog.FurnitureParser.Get(-1) == null
                && catalog.ThemeParser.Get(-1) == null && catalog.EnvironmentParser.Get(-1) == null,
                "Invalid item IDs retain the original missing-record result");
            bool rejected = false;
            try { new OfflineHomeDecorationCatalog(source, id => new Item { ClassId = id + 1 }); }
            catch (InvalidOperationException) { rejected = true; }
            Require(rejected, "An unrelated item scope cannot silently bind to a skin record");
            Debug.Log("HOME_DECORATION_CATALOG_CHECKS=" + checks);
            Debug.Log("HOME_DECORATION_CATALOG_PASSED");
            EditorApplication.Exit(0);
        } catch (Exception error) {
            Debug.LogException(error);
            EditorApplication.Exit(1);
        }
    }
    static void Verify<T>(IHomeDecorationSkinParser<T> parser, IEnumerable<Dictionary<string, object>> rows,
        string typeField, HomeDecorationItemType itemType, OfflineHomeDecorationCatalog catalog) where T : Enum
    {
        foreach (var row in rows) {
            int id = Convert.ToInt32(row["SkinItemId"]);
            var skin = parser.Get(id);
            Require(skin != null && ReferenceEquals(parser.Get(id), skin) && skin.SkinItemId == id
                && Convert.ToInt32(skin.Type) == Convert.ToInt32(row[typeField])
                && skin.IsDefault == (bool)row["IsDefault"] && skin.Order == Convert.ToInt32(row["Order"]),
                "The complete original skin record and parser identity survive: " + id);
            Require(ReferenceEquals(catalog.GetItemInfo(id), skin.ItemInfo) && catalog.GetItemType(skin.ItemInfo) == itemType,
                "Parser and item lookup share the same typed ItemInfo: " + id);
        }
        foreach (var group in rows.GroupBy(row => Convert.ToInt32(row[typeField]))) {
            var expected = group.FirstOrDefault(row => (bool)row["IsDefault"]);
            var actual = parser.GetDefaultSkin((T)Enum.ToObject(typeof(T), group.Key));
            Require(expected == null ? actual == null : ReferenceEquals(actual, parser.Get(Convert.ToInt32(expected["SkinItemId"]))),
                "Default lookup preserves the original category order and cached identity: " + group.Key);
        }
    }
}
