using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Zjcs.Validation.HomeCommon;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class GemItemIconValidation {
    const string Active = "Zjcs.GemItemIcon.Active";
    static HomeFeatureRuntime home;
    static FontAssetFontService fonts;
    static int checks;
    static string Work => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    [Serializable] sealed class Data { public string manifest; public Info[] items; public TextRow[] texts; }
    [Serializable] sealed class TextRow { public string key, text; }
    [Serializable] sealed class Info : IProfessionItemInfo {
        public int ClassId, Rank, Quality;
        public string RawIcon, IconEffect;
        public bool CanOverlap;
        int IProfessionItemInfo.ClassId => ClassId;
        string IProfessionItemInfo.Icon => RawIcon;
        string IProfessionItemInfo.IconEffect => IconEffect;
        Quality IProfessionItemInfo.Quality => (Quality)Quality;
        bool IProfessionItemInfo.CanOverlap => CanOverlap;
        public object GetFakeIcon() => null;
    }
    sealed class Services : IGemItemIconServices {
        public IProfessionImageResourceLoader Resources { get; set; }
        public int GetRank(IProfessionItemInfo info) => ((Info)info).Rank;
    }
    sealed class Leases : IProfessionImageResourceLoader {
        public IProfessionImageResourceLoader Inner;
        public int Loaded, Released;
        sealed class Lease<T> : IProfessionAssetOperation<T> where T : Object {
            public IProfessionAssetOperation<T> Inner; public Leases Owner;
            public bool IsValid => Inner.IsValid; public int Status => Inner.Status; public T Result => Inner.Result;
            public event Action<IProfessionAssetOperation<T>> Completed { add { throw new NotSupportedException(); } remove { throw new NotSupportedException(); } }
            public void Dispose() { Owner.Released++; Inner.Dispose(); }
        }
        public IProfessionAssetOperation<T> LoadAsset<T>(string path) where T : Object {
            Loaded++; return new Lease<T> { Inner = Inner.LoadAsset<T>(path), Owner = this };
        }
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string path) where T : Object => throw new NotSupportedException();
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string path) where T : Object => throw new NotSupportedException();
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string path) where T : Object => throw new NotSupportedException();
    }
    static GemItemIconValidation() => HomeValidationRuntime.RegisterEditor(Active, "result.json", () =>
        HomeValidationRuntime.Begin(Work, Active, "result.json", "GEM_ITEM_ICON_PASSED", Steps, () => checks,
            () => { try { home?.Close(); } finally { home = null; fonts?.Dispose(); fonts = null; } }));
    public static void Run() => HomeValidationRuntime.StartEditor(Active, "ZJCS_GEM_ICON_PROJECT");
    static void Require(bool value, string text) { if (!value) throw new InvalidOperationException(text); checks++; }
    static IEnumerator Steps() {
        var data = JsonUtility.FromJson<Data>(Resources.Load<TextAsset>("Home/Gem/icon-data").text);
        Require(!string.IsNullOrEmpty(data.manifest) && data.items.Length == 360, "Complete selected gem item catalog");
        var texts = data.texts.ToDictionary(row => row.key, row => row.text);
        string Localize(string key) => texts.TryGetValue(key, out var text) ? text : key;
        var creation = CharacterCreationOfflineService.OpenDefault(Path.Combine(Work, "isolated-saves"));
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "宝石图标";
        Require(creation.TryCreateCharacter(slot, draft, out string error)
            && creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), error);
        home = HomeFeatureRuntime.BeginWithNativePointer(slot, Path.Combine(Work, "isolated-saves"), null, new HomeValidationScenePointer());
        home.TutorialAutoStartEnabled = false;
        for (int i = 0; i < 15; i++) yield return null;
        var parent = new GameObject("Native gem icon component", typeof(RectTransform), typeof(Canvas), typeof(GraphicRaycaster));
        var windows = (OfflineHomeCurrencyWindows)typeof(HomeHudView).GetField("nativeCurrencyWindows", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(home.Hud);
        var binding = (OfflineHomeCurrencyWindowBindings)typeof(OfflineHomeCurrencyWindows).GetField("bindings", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(windows);
        parent.transform.SetParent(binding.Canvas.transform, false);
        var canvas = parent.GetComponent<Canvas>(); canvas.overrideSorting = true; canvas.sortingOrder = 30000;
        var rect = (RectTransform)parent.transform; rect.anchorMin = Vector2.zero; rect.anchorMax = Vector2.one; rect.sizeDelta = Vector2.zero;
        var inactive = new GameObject("Inactive native binding", typeof(RectTransform)); inactive.transform.SetParent(parent.transform, false); inactive.SetActive(false);
        var images = new OfflineProfessionImageResourceLoader(Resources.Load<OfflineProfessionImageCatalog>("Home/Gem/Images"));
        var leases = new Leases { Inner = images };
        var config = AssetDatabase.LoadAssetAtPath<ItemIconConfig>("Assets/Official/Home/GemIcon/ScriptableConfig/Modules/ItemIcon/ItemIconConfig.asset");
        fonts = OfflineHomeHudAssets.LoadDefault().CreateFontService(); fonts.Initialize();
        using var scope = OfflineUiBindingModule.Register(parent.transform, new OfflineUiBindings {
            Localize = Localize, Font = () => OfflineHomeHudAssets.LoadDefault().defaultFont, Images = _ => images });
        var common = (IProfessionItemIconContext)home.PartnerGiftBindings;
        int popups = 0;
        var context = new OfflineSceneItemIconContext(common, config, common.Player,
            id => data.items.Single(row => row.ClassId == id),
            (prefab, owner, flags) => Object.Instantiate(prefab, owner, false),
            (_, _, _, _) => throw new InvalidOperationException("Info-only gem icon"),
            (info, owner, count, ready) => { Require(owner is ItemIconGem && count == 0 && info != null, "Original popup arguments"); popups++; }) {
                ItemNameKey = id => "item_" + id + "_name" };
        var sound = (IProfessionSoundHost)typeof(HomeHudView).GetMethod("GetBedAwards", BindingFlags.Instance | BindingFlags.NonPublic).Invoke(home.Hud, null);
        var prefab = Resources.Load<GameObject>("Home/Gem/ItemIconGem");
        Require(prefab && prefab.GetComponent<ItemIconGem>(), "Original prefab binds actual shared gem controller");
        foreach (var info in data.items) {
            var root = Object.Instantiate(prefab, inactive.transform, false); root.SetActive(false);
            var icon = root.GetComponent<ItemIconGem>(); icon.Bind(context); icon.Services = new Services { Resources = leases };
            foreach (var text in root.GetComponentsInChildren<TMP_Text>(true)) fonts.SetupFont(text.font);
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer = Localize;
            foreach (var attachment in root.GetComponentsInChildren<ItemIconAttachment>(true)) attachment.Bind((IItemIconAttachmentManager)sound);
            foreach (var click in root.GetComponentsInChildren<UIClickSound>(true)) click.AkEvent.InstanceHost = sound;
            root.transform.SetParent(parent.transform, false); root.SetActive(true);
            icon.Init(info); icon.SetRank(); icon.SetBottmRank();
            Require(icon.myInfo == info && icon.IconSprite, "Actual selected gem image: " + info.ClassId);
            Require(icon.myTextGo.activeSelf && icon.BottomGo.activeSelf, "Original rank text regions");
            foreach (EquipPos position in Enum.GetValues(typeof(EquipPos))) {
                icon.ShowInlaid(position, true);
                Require(icon.InlaidObj.activeSelf && icon.InlaidIconImage.sprite, "Original inlaid position: " + position);
            }
            icon.ShowInlaid(EquipPos.Weapon, false); Require(!icon.InlaidObj.activeSelf, "Unlaid state hides marker");
            if (info == data.items[0] || info == data.items[data.items.Length - 1]) {
                icon.ShowInlaid(EquipPos.Weapon, true); icon.SetClickPopupInfoDialog(); yield return null;
                yield return HomeValidationRuntime.Capture(Work, "gem-" + info.ClassId, Require);
                HomeValidationInput.ClickVisible(icon.Button, Require);
            }
            icon.Clear(); icon.Clear();
            Require(leases.Loaded == leases.Released, "Each retained original inlaid resource releases exactly once");
            Require(!icon.InlaidObj.activeSelf && icon.myInfo == null && !icon.Button.enabled, "Original idempotent pool cleanup");
            Object.Destroy(root);
        }
        Require(popups == 2, "Original native button dispatches once per pointer click");
        Object.Destroy(parent); yield return null;
    }
}
