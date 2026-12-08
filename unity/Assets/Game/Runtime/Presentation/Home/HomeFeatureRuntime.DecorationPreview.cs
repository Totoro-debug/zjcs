using System;
using System.Collections.Generic;
using System.Linq;
using Zjcs.Offline.Home;
using Zjcs.Offline.HomeDecorationUI;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        // The original creators keep their currently displayed skin separately
        // from player data. This display projection supplies the same boundary
        // to the retained extracted scene layers until those layers are replaced.
        internal sealed class DecorationPreview
        {
            readonly HomeFeatureRuntime home;
            readonly OfflineHomeDecorationCatalog catalog;
            readonly Dictionary<(int Category, int Type), int> displayed = new Dictionary<(int, int), int>();
            Dictionary<(int Category, int Type), int> saved;
            public DecorationPreview(HomeFeatureRuntime home, OfflineHomeDecorationCatalog catalog)
            { this.home = home; this.catalog = catalog; saved = Saved(); }
            Dictionary<(int Category, int Type), int> Saved() => home.session.Skins.ToDictionary(row => (row.Category, row.Type), row => row.SkinItemId);
            void RecreateForWeather()
            {
                foreach (var slot in displayed.Keys.Where(slot => slot.Category != 2).ToArray()) displayed.Remove(slot);
                home.storage?.PreviewDecorationWeather(displayed.TryGetValue((2, (int)HomeEnvironmentType.Weather), out int id) ? id : 0);
            }
            void Apply(int category, int type, int id, bool reset)
            {
                if (reset) displayed.Remove((category, type)); else displayed[(category, type)] = id;
                switch (category) {
                    case 0: home.storage?.PreviewDecorationFurniture((EFurniture)type, id); break;
                    case 1: home.storage?.PreviewDecorationTheme((HomeThemeType)type, id); break;
                    case 2:
                        if (type == (int)HomeEnvironmentType.Weather) RecreateForWeather();
                        break;
                }
            }
            void RenderLayers()
            {
                if (home.scene == null || !home.scene.Root || home.catalog == null) return;
                var selections = Saved();
                foreach (var pair in displayed) selections[pair.Key] = pair.Value;
                home.scene.ApplyHomeSkins(home.catalog.HomeSkins, selections.Select(pair => new OfflineHomeSkinSelection {
                    Category = pair.Key.Category, Type = pair.Key.Type, SkinItemId = pair.Value }).ToArray(), home.rules);
            }
            public void Preview(HomeSkinPreviewData data)
            {
                var info = catalog.GetItemInfo(data.ItemId);
                if (info == null) return;
                switch (catalog.GetItemType(info)) {
                    case HomeDecorationItemType.FurnitureSkin: Apply(0, (int)catalog.FurnitureParser.Get(data.ItemId).Type, data.ItemId, data.IsReset); break;
                    case HomeDecorationItemType.HomeThemeSkin: Apply(1, (int)catalog.ThemeParser.Get(data.ItemId).Type, data.ItemId, data.IsReset); break;
                    case HomeDecorationItemType.HomeEnvironmentSkin: Apply(2, (int)catalog.EnvironmentParser.Get(data.ItemId).Type, data.ItemId, data.IsReset); break;
                    default: return;
                }
                RenderLayers();
            }
            public void SelectionSaved()
            {
                var current = Saved();
                foreach (var pair in current)
                    if (!saved.TryGetValue(pair.Key, out int old) || old != pair.Value)
                        Apply(pair.Key.Category, pair.Key.Type, pair.Value, true);
                saved = current;
                RenderLayers();
            }
            public void Close()
            {
                if (displayed.Count == 0) return;
                var current = Saved();
                foreach (var slot in displayed.Keys.OrderBy(slot => slot.Category).ToArray()) {
                    int id;
                    if (!current.TryGetValue(slot, out id)) {
                        if (slot.Category == 0) id = catalog.FurnitureParser.GetDefaultSkin((EFurniture)slot.Type).SkinItemId;
                        else if (slot.Category == 1) id = catalog.ThemeParser.GetDefaultSkin((HomeThemeType)slot.Type).SkinItemId;
                        else id = catalog.EnvironmentParser.GetDefaultSkin((HomeEnvironmentType)slot.Type).SkinItemId;
                    }
                    Apply(slot.Category, slot.Type, id, true);
                }
                RenderLayers();
            }
        }

        internal sealed partial class NativeFurniture
        {
            int decorationPreviewWeatherId;
            int decorationPreviewGroundId;
            internal void PreviewDecorationFurniture(EFurniture type, int itemId)
            {
                if (disposed || room == null) throw new ObjectDisposedException(nameof(NativeFurniture));
                if (type == EFurniture.FruitTree) {
                    RewardPreviewFruitTree = itemId;
                    var weather = tables.GetWeatherOverride(itemId,
                        PreviewWeatherId != 0 ? PreviewWeatherId : GetEnvironmentSkinId(HomeEnvironmentType.Weather));
                    ReplaceNativeFruitTree(weather == null ? paths.GetFurniturePrefabPath(itemId)
                        : paths.GetFurniturePrefabPath(itemId, weather.PrefabName));
                } else if (SupportedFurniture.Contains(type)) room.ChangeFurniture(type, itemId);
                RefreshNativeRandomRewards();
            }
            internal void PreviewDecorationTheme(HomeThemeType type, int itemId)
            {
                if (type == HomeThemeType.Ground)
                {
                    decorationPreviewGroundId = itemId;
                    snowEffects?.Preview(itemId);
                    home.homePlayer?.RefreshGraphBindings();
                }
                if (type == HomeThemeType.House) room.ChangeHouse(itemId);
                if (type == HomeThemeType.HouseOutside) outdoorThemes.OnSkinChanged(type, itemId, this, out _);
                RefreshNativeRandomRewards();
            }
            internal void PreviewDecorationWeather(int previewId)
            {
                decorationPreviewWeatherId = previewId;
                decorationPreviewGroundId = 0;
                RewardPreviewFruitTree = 0;
                room.RefreshWeather();
                outdoorThemes.ReCreateAll(this);
                RefreshNativeFruitTree();
                snowEffects?.Refresh();
                home.homePlayer?.RefreshGraphBindings();
                RefreshNativeRandomRewards();
            }
        }
    }
}
