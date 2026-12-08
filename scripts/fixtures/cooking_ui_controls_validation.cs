using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.CookingUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.CookingUI;
using Zjcs.Offline.Cooking;
using Zjcs.Official.ProfessionUI;

public static class CookingUIControlsValidation
{
    static int checks;
    static void Require(bool value, string message)
    {
        checks++;
        if (!value) throw new InvalidOperationException(message);
    }
    public static void Run()
    {
        try {
            string project = Environment.GetEnvironmentVariable("ZJCS_COOKING_UI_PROJECT");
            string work = Environment.GetEnvironmentVariable("ZJCS_COOKING_UI_OUTPUT");
            Require(!string.IsNullOrEmpty(work) && !string.IsNullOrEmpty(project)
                && Path.GetFullPath(Application.dataPath) == Path.Combine(Path.GetFullPath(project), "Assets"),
                "Use the owned isolated cooking UI source project.");
            const string root = "Assets/Game/Resources/Cooking/Native";
            var panelPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(root + "/CookingPanel.prefab");
            var rowPrefab = AssetDatabase.LoadAssetAtPath<GameObject>(root + "/CookingPanelItem.prefab");
            Require(panelPrefab && rowPrefab, "Both exact original cooking prefabs import.");
            bool animatorState = false;
            foreach (string asset in AssetDatabase.FindAssets("t:Prefab", new[] { root }).Select(AssetDatabase.GUIDToAssetPath)) {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(asset);
                foreach (var node in prefab.GetComponentsInChildren<Transform>(true))
                    Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject) == 0,
                        "Original cooking dependency has no missing native component: " + asset + "/" + node.name);
                foreach (var renderer in prefab.GetComponentsInChildren<CanvasRenderer>(true))
                    Require(renderer, "Serialized cooking graphics import.");
                foreach (var component in prefab.GetComponentsInChildren<MonoBehaviour>(true)) {
                    var property = new SerializedObject(component).GetIterator();
                    while (property.Next(true)) {
                        if (property.propertyType != SerializedPropertyType.ManagedReference
                            || string.IsNullOrEmpty(property.managedReferenceFullTypename)) continue;
                        var value = property.managedReferenceValue;
                        Require(value != null, "Original cooking managed state configuration imports: " + property.propertyPath);
                        animatorState |= value.GetType().Name == "StateAnimatorConfig";
                    }
                }
            }
            var panel = panelPrefab.GetComponentInChildren<CookingPanel>(true);
            Require(panel && panel.ItemIcon && panel.Btn && panel.ItemDesc && panel.BtnRedDot,
                "Original cooking item, action, description and red-dot fields remain bound.");
            Require(panel.SetCountSlider && panel.StateSwitcher != null && panel.ScrollRect,
                "Original count slider, state switcher and loop scroll remain bound.");
            var configs = (IList)typeof(WorldStateSwitcher<int>).GetField("mStateConfigs", BindingFlags.NonPublic | BindingFlags.Instance)
                .GetValue(panel.StateSwitcher);
            Require(configs != null && configs.Count > 0 && configs.Cast<object>().All(value => value is IWorldStateConfig),
                "Original material-state configurations survive native managed-reference import.");
            Require(animatorState, "The original animator state configuration retains its migrated implementation.");
            var assets = OfflineCookingAssets.LoadDefault();
            var cooking = OfficialCookingCatalog.LoadDefault();
            Require(assets.Data.Items.Select(item => item.ClassId).OrderBy(id => id)
                .SequenceEqual(cooking.Data.items.Select(item => item.id).OrderBy(id => id)),
                "Native item definitions cover the complete configured cooking item closure.");
            foreach (var item in assets.Data.Items) {
                Require(assets.Texts.ContainsKey(item.NameKey), "Original cooking item name resolves: " + item.ClassId);
                Require(assets.IdPrefab(item.ClassId) || assets.TypePrefab(item.ItemType),
                    "Original cooking item manager selects a real prefab: " + item.ClassId);
                if (string.IsNullOrEmpty(item.RawIcon)) continue;
                var image = assets.Images.Entries.Single(entry => entry.Path == "Assets/Image/" + item.RawIcon);
                Require(image.Asset is Sprite sprite && sprite.texture && sprite.rect.width > 0,
                    "Original configured cooking icon resolves to its real sprite: " + item.ClassId);
            }
            Require(assets.Data.Effects.Select(value => value.Id).OrderBy(id => id)
                .SequenceEqual(cooking.Recipes.Select(value => value.id).OrderBy(id => id)),
                "Native effect badges cover every original cooking recipe.");
            foreach (var recipe in cooking.Recipes) {
                var effect = assets.Effect(recipe.id);
                Require(effect.EffectIcon == recipe.effectIcon && effect.EffectIconColor == recipe.effectIconColor,
                    "Original cooking effect badge and color remain unchanged: " + recipe.id);
                if (string.IsNullOrEmpty(effect.EffectIcon)) continue;
                var image = assets.Images.Entries.Single(entry => entry.Path == "Assets/Image/" + effect.EffectIcon);
                Require(image.Asset is Sprite sprite && sprite.texture, "Original cooking effect badge sprite imports: " + recipe.id);
            }
            foreach (var prefab in assets.ItemTypes.Where(row => row.Prefab).Select(row => row.Prefab).Append(assets.DefaultIconPrefab))
                foreach (var icon in prefab.GetComponentsInChildren<ItemIconCooking>(true))
                    Require(icon.EffectIcon && icon.EffectIconSlot, "Original cooking icon badge fields remain bound.");
            foreach (var kind in new[] { ItemIconAttachmentType.GotTip, ItemIconAttachmentType.RedDotTip,
                ItemIconAttachmentType.Limit, ItemIconAttachmentType.HintTip, ItemIconAttachmentType.NewTip,
                ItemIconAttachmentType.Learnable, ItemIconAttachmentType.Mask }) {
                var template = assets.AttachmentConfig.Templates.Single(value => value.Type == kind);
                Require(assets.Images.Entries.Any(entry => entry.AssetGuid == template.GuidProxy.AssetGuid && entry.Asset is GameObject),
                    "Original cooking attachment loads through its actual GUID: " + kind);
            }
            Require(panel.ScrollRect.content && panel.ScrollRect.viewport,
                "The original loop content and clipping viewport remain bound.");
            Require(panel.MaterialsList != null && panel.MaterialsList.Count > 0 && panel.MaterialsList.All(icon => icon),
                "Every original material slot remains bound.");
            Require(rowPrefab.GetComponent<CookingPanelItem>(), "The original recycled row controller imports.");
            foreach (string asset in AssetDatabase.FindAssets("t:Sprite", new[] { root }).Select(AssetDatabase.GUIDToAssetPath).Distinct())
                foreach (var sprite in AssetDatabase.LoadAllAssetsAtPath(asset).OfType<Sprite>())
                    Require(sprite.texture && sprite.texture.width > 0 && sprite.rect.width > 0,
                        "Original cooking sprite texture and geometry import: " + asset);
            CookingViewServicesValidation.Check(assets, cooking, Require, work);
            File.WriteAllText(Path.Combine(work, "result.json"), "{\"success\":true,\"checks\":" + checks + "}");
            Debug.Log("COOKING_UI_CONTROLS_PASSED: " + checks);
            EditorApplication.Exit(0);
        }
        catch (Exception exception) { Debug.LogException(exception); EditorApplication.Exit(1); }
    }
}
