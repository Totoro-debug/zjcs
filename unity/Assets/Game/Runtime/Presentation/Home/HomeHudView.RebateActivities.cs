using System;
using System.Collections.Generic;
using System.Linq;
using Cysharp.Threading.Tasks;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Offline.HomeActivityEntryUI;
using Zjcs.Offline.HomeAppearanceItems;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeNativeAssets;
using Zjcs.Offline.HomeRebateEntries;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.HomeActivityEntryUI;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeHudInfrastructureUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Commerce;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeHudView
    {
        NativeRebateActivities nativeRebateActivities;
        internal OfflineHomeRebateActivityData NativeActivityData => nativeRebateActivities?.Data;
        internal bool OpenNativeRebateActivity(ActivityEntryType type, int id) => nativeRebateActivities.TryOpen(type, id);
        internal string NativeRebateText(string key) => nativeRebateActivities.EntryText(key);
        internal TipDotNodeGraph NativeActivityTipGraph => nativeRebateActivities?.Graph;
        internal bool NativeRebatePresentationsReleased => nativeRebateActivities == null || nativeRebateActivities.Released;
        private void ReleaseNativePlayerActorsAfterRebate(OfflinePartnerActorUiRuntime owner)
        {
            if (nativeRebateActivities != null && nativeRebateActivities.Disposing && !nativeRebateActivities.Released)
                nativeRebateActivities.DeferParentActors(owner);
            else owner?.Dispose();
        }

        internal void InitializeNativeRebateActivities()
        {
            EnsureNativeMenuConditions();
            nativeRebateActivities = new NativeRebateActivities(this);
        }
        internal void BindNativeRebateActivities(IHomePlayerUiServices player, ILanguageTypeService language, LanguageGroupConfig groups)
            => nativeRebateActivities.AttachUi(player, language, groups);
        internal void BindActivityTipNode(TipDotNodeBase node)
        {
            if (node is TipDotActivityEntryHasTipConditionNode condition) condition.Services = NativeActivityData;
            if (node is TipDotLinkActivityNode link) link.Services = NativeActivityData;
        }

        // One actual home/profile owns the durable commerce reader and shared
        // entry records. Native windows borrow them and release their graphics
        // before the appearance/texture owners are disposed.
        sealed class NativeRebateActivities : IDisposable
        {
            readonly HomeHudView view;
            readonly OfflineMainlineProgressSession profile;
            readonly CommerceFeatureRuntime commerce;
            readonly Zjcs.Offline.Commerce.OfflineCommerceSession session;
            readonly OfflineHomeRebateEntryState state;
            readonly CommerceCashRebateAvailability availability;
            readonly GameObject commerceRoot;
            readonly List<OfflineHomePayRebateTake> takes = new List<OfflineHomePayRebateTake>();
            OfflineHomeRebateActivityWindow list;
            OfflineHomePayRebateIntroduction introduction;
            OfflinePartnerActorUiRuntime actors;
            OfflinePartnerActorUiRuntime parentActors;
            OfflineNativePlayerSequenceBindings sequences;
            OfflineNativeUiPartBindings parts;
            ProfessionAppearanceTables tables;
            OfflineHomeBedAwards items;
            FontAssetFontService entryFonts;
            IDisposable skinClipBinding;
            GameObject button;
            bool disposed, released, partsRegistered;
            string ledger;
            public OfflineHomeRebateActivityData Data { get; }
            public TipDotNodeGraph Graph { get; }
            public bool Released => released;
            public bool Disposing => disposed;
            public void DeferParentActors(OfflinePartnerActorUiRuntime owner) => parentActors = owner;
            public CommerceFeatureRuntime Commerce => commerce;
            bool Current => !disposed && commerce && commerce.OwnsProfile(profile)
                && ReferenceEquals(commerce.Session, session) && ReferenceEquals(view.host.Profile, profile);

            public NativeRebateActivities(HomeHudView view)
            {
                this.view = view;
                profile = view.host.Profile;
                Graph = Resources.Load<TipDotNodeGraph>("HomeActivities/Rebate/ActivityTipGraph");
                if (!Graph) throw new InvalidOperationException("The complete original activity tip graph is unavailable.");
                commerceRoot = new GameObject("HomeRebateCommerce");
                commerceRoot.transform.SetParent(view.host.transform, false);
                commerce = commerceRoot.AddComponent<CommerceFeatureRuntime>();
                commerce.PersistentRoot = view.host.SavesRoot;
                try {
                    commerce.OpenProfile(view.host.ActiveProfileSlotId, profile);
                    session = commerce.Session;
                    availability = new CommerceCashRebateAvailability(commerce);
                    ledger = profile.Save.Player.CommerceStateJson;
                    state = new OfflineHomeRebateEntryState(view.nativeMenuConditions, () => Current,
                        () => availability.HasPending, OpenPage);
                    Data = new OfflineHomeRebateActivityData(state, () => Current);
                }
                catch { commerce.CloseProfile(); Object.Destroy(commerceRoot); throw; }
            }

            string Text(string key) => view.catalog.LocalizedText(key,
                view.host.HomeLocalization?.GetText(key, LanguageType.zh_CN) ?? key);

            public void AttachUi(IHomePlayerUiServices player, ILanguageTypeService language, LanguageGroupConfig groups)
            {
                if (disposed || list != null) throw new InvalidOperationException("Attach the actual home activity UI once.");
                list = new OfflineHomeRebateActivityWindow(view.nativeCurrencyWindows, state, player, language, groups, Text, view.Notify, Data);
                var assets = OfflineHomeActivityEntryAssets.LoadDefault();
                var texts = JObject.Parse(assets.Texts.text)["texts"].ToDictionary(row => (string)row["key"], row => (string)row["text"]);
                var slot = view.homePanel.transform.Find("Content/Right/EventEntry");
                if (!slot || !slot.GetComponent<UnityEngine.UI.VerticalLayoutGroup>())
                    throw new InvalidOperationException("The original HomeUI activity layout slot is unavailable.");
                using (var factory = new HomeNativePrefabFactory(root => {
                    root.GetComponent<ActivityEntryBtn>().Services = list;
                    foreach (var text in root.GetComponentsInChildren<TMP_Text>(true)) if (text.font) view.nativeMenuFonts.SetupFont(text.font);
                    foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
                        text.Localizer = key => texts.TryGetValue(key, out string value) ? value : list.Text(key);
                    foreach (var control in root.GetComponentsInChildren<MultiLanguageTMPControler>(true)) {
                        control.LanguageTypeService = language; control.LanguageGroupConfig = groups;
                    }
                    foreach (var item in root.GetComponentsInChildren<HomePlayerUIBase>(true)) item.PlayerServices = player;
                    foreach (var item in root.GetComponentsInChildren<TipDotObject>(true)) item.TipDotSystem = player.TipDotSystem;
                    foreach (var linker in root.GetComponentsInChildren<TipDotNodeLinker>(true)) view.host.PartnerTipDots.Bind(linker);
                    foreach (var sound in root.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = view.PostPartnerPromptSound;
                })) button = factory.Instantiate(assets.EntryPrefab, slot, false);
                button.name = assets.EntryPrefab.name;
                button.SetActive(true);
            }

            public void Refresh()
            {
                if (!Current) { state.Refresh(); return; }
                if (commerce.Session.Refresh()) ledger = profile.Save.Player.CommerceStateJson;
                state.Refresh();
            }
            public void Tick()
            {
                if (disposed) return;
                if (Current && ledger != profile.Save.Player.CommerceStateJson) Refresh();
                else state.Refresh();
                introduction?.Tick();
                foreach (var take in takes) take.Tick();
                takes.RemoveAll(value => value.Released);
            }
            public bool TryOpen(ActivityEntryType type, int id) => state.TryOpen(type, id);
            public string EntryText(string key) => list == null ? Text(key) : list.Text(key);
            public GameObject ShowList()
            {
                if (list == null || disposed) throw new InvalidOperationException("The actual home activity UI is unavailable.");
                Refresh(); return list.Show();
            }
            public IHomeMenuPrefabHandle LoadMenuPrefab(string path)
                => new MenuPrefab(OfflineHomeRebateActivityWindow.EntryPrefab(path));
            sealed class MenuPrefab : IHomeMenuPrefabHandle
            {
                public GameObject Result { get; private set; }
                public MenuPrefab(GameObject prefab) { Result = prefab; }
                public void Dispose() { Result = null; }
            }
            public GameObject InstantiateMenuContent(GameObject prefab, Transform parent)
            {
                if (disposed || list == null) throw new InvalidOperationException("The actual activity entry content owner is unavailable.");
                if (entryFonts == null) { entryFonts = OfflineHomeHudAssets.LoadDefault().CreateFontService(); entryFonts.Initialize(); }
                using var factory = new HomeNativePrefabFactory(root => {
                    list.BindEntryContent(root);
                    foreach (var text in root.GetComponentsInChildren<TMP_Text>(true)) if (text.font) entryFonts.SetupFont(text.font);
                    foreach (var sound in root.GetComponentsInChildren<WorldButtonSound>(true)) sound.Post = view.PostPartnerPromptSound;
                });
                return factory.Instantiate(prefab, parent, false);
            }
            void EnsureActors()
            {
                if (actors != null) return;
                try {
                var resources = Resources.Load<ProfessionNativeSceneAppearanceResources>("Partners/appearance-resources");
                var config = ProfessionNativePortraitStudioResources.LoadDefault().AppearanceConfig;
                tables = ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
                sequences = new OfflineNativePlayerSequenceBindings(resources);
                parts = new OfflineNativeUiPartBindings(config, tables.SpineSkinInfoParser,
                    Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/preview-part-catalog"),
                    Resources.Load<ProfessionNativeWeaponCatalog>("ProfessionUI/weapon-resources"),
                    Resources.Load<ProfessionNativeWeaponTextureResources>("ProfessionUI/weapon-texture-resources"));
                actors = new OfflinePartnerActorUiRuntime(profile, view.host.DailyDungeonProgression, view.host.PartnerCatalog,
                    new OfflineProfessionImageResourceLoader(OfflineHomeCurrencyAssets.LoadDefault().images), Text,
                    view.host.OpenPartnerDetail, view.OpenCharacterPage, parts, sequences.CreatePose);
                parts.RegisterTextures(); partsRegistered = true;
                skinClipBinding = OfflineUiBindingModule.Register(view.canvas.transform, new OfflineUiBindings {
                    SkinClip = new OfflineProfessionCurrentUiSkinClipBindings(ProfessionAppearanceSkinClipBindings.Current) });
                var images = Resources.Load<OfflineProfessionImageCatalog>("HomeAirship/Rebate/RebateItemImages");
                items = new OfflineHomeBedAwards(view.host, view.canvas, view.PostPartnerPromptSound, new[] { 16, 36000, 36100 }, images);
                var factory = new OfflineHomeAppearanceItemIcons(() => actors.PlayerAppearance.MainPlayer.Sex, () => DateTime.UtcNow);
                items.ExtraItemInfo = factory.TryGetInfo; items.ExtraItemIconPrefab = factory.TryGetPrefab;
                items.BindExtraItemIcon = icon => {
                    factory.BindIcon(icon);
                    if (icon.ClickSound && icon.ClickSound.AkEvent != null) icon.ClickSound.AkEvent.InstanceHost = items;
                };
                items.TryExtraText = factory.TryText; items.ExtraAudioClip = factory.TrySound;
                introduction = new OfflineHomePayRebateIntroduction(commerce, profile, actors, sequences, view.nativeCurrencyWindows,
                    items, view.host.SubscribeHomeGlobalPointerDown, view.host.Scene.Camera, Text, view.Notify);
                }
                catch {
                    introduction?.Dispose(); introduction = null;
                    skinClipBinding?.Dispose(); skinClipBinding = null;
                    items?.Dispose(); items = null;
                    parts?.Dispose(); parts = null; partsRegistered = false;
                    actors?.Dispose(); actors = null;
                    sequences?.Dispose(); sequences = null;
                    throw;
                }
            }
            void OpenPage(ActivityEntryType type)
            {
                if (!Current || list == null) return;
                EnsureActors();
                if (type == ActivityEntryType.TopUpRebate) introduction.Show();
                else if (type == ActivityEntryType.PayRebate) {
                    var open = takes.FirstOrDefault(value => value.Main);
                    if (open != null) return;
                    var take = new OfflineHomePayRebateTake(commerce, profile, view.host, actors, sequences,
                        view.nativeCurrencyWindows, view.canvas, tables, view.PostPartnerPromptSound, Text, view.Notify);
                    takes.Add(take); take.Show();
                }
                else throw new NotSupportedException("Bind the original native activity page: " + type);
            }
            public void Dispose()
            {
                if (disposed) return; disposed = true;
                if (button) { button.SetActive(false); Object.Destroy(button); }
                list?.Dispose(); introduction?.Dispose();
                foreach (var take in takes) take.Dispose();
                Data.Dispose(); state.Dispose(); commerce.CloseProfile();
                ReleaseAfterWindows().Forget();
            }
            async UniTaskVoid ReleaseAfterWindows()
            {
                while (button || !(list?.Released ?? true) || !(introduction?.Released ?? true) || takes.Any(value => !value.Released))
                    await UniTask.NextFrame();
                // End-of-frame native OnDestroy precedes texture/pose release.
                await UniTask.NextFrame();
                skinClipBinding?.Dispose();
                if (parts != null) {
                    while (partsRegistered && !ReferenceEquals(ProfessionAppearanceTextureBindings.Current, parts)) await UniTask.NextFrame();
                    parts.Dispose();
                }
                actors?.Dispose(); sequences?.Dispose(); items?.Dispose(); entryFonts?.Dispose();
                parentActors?.Dispose(); parentActors = null;
                if (commerceRoot) Object.Destroy(commerceRoot);
                released = true;
            }
        }
    }
}
