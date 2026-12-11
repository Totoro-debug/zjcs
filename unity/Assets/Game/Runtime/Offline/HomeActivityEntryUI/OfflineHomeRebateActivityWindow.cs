using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeRebateEntries;
using Zjcs.Official.HomeActivityEntryUI;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomeHudInfrastructureUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Offline.HomeActivityEntryUI
{
    // One native list owner supplies the same records to both original pools.
    // The selected player's existing HUD services retain global dot visibility.
    public sealed class OfflineHomeRebateActivityWindow : IDisposable, IHomeActivityEntryServices, IHomeActivityEntryTipServices, IHomeActivityEntryButtonServices
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly OfflineHomeRebateEntryState state;
        readonly IHomePlayerUiServices player;
        readonly ILanguageTypeService language;
        readonly LanguageGroupConfig languageGroups;
        readonly Action<string> message;
        readonly Func<string, string> fallback;
        readonly Dictionary<string, string> texts;
        readonly OfflineHomeRebateActivityData entries;
        readonly bool ownsEntries;
        bool disposed, subscribed = true;
        GameObject root;
        public GameObject Root => root;
        public bool Released => disposed && !root;
        public bool HasPlayer => !disposed && player.HasPlayer;
        public IReadOnlyList<IHomeActivityEntryData> ActivityEntryDatas => entries.ActivityEntryDatas;
        public IEnumerable<HomeMenuConfigurationRules.ActivityCategoryType> ActivityCategories
            => entries.ActivityCategories;
        public event Action ActivitiesUpdated { add => entries.ActivitiesUpdated += value; remove => entries.ActivitiesUpdated -= value; }
        public event Action<IHomeActivityEntryData> ActivityAdded { add => entries.ActivityAdded += value; remove => entries.ActivityAdded -= value; }
        public event Action<IHomeActivityEntryData> ActivityRemoved { add => entries.ActivityRemoved += value; remove => entries.ActivityRemoved -= value; }
        public DateTime Now => DateTime.Now;
        public int TopUpRebateShowTimeBeforeEndDays { get; }

        public OfflineHomeRebateActivityWindow(OfflineHomeCurrencyWindows windows, OfflineHomeRebateEntryState state,
            IHomePlayerUiServices player, ILanguageTypeService language, LanguageGroupConfig languageGroups,
            Func<string, string> fallback, Action<string> message)
            : this(windows, state, player, language, languageGroups, fallback, message, null) { }

        public OfflineHomeRebateActivityWindow(OfflineHomeCurrencyWindows windows, OfflineHomeRebateEntryState state,
            IHomePlayerUiServices player, ILanguageTypeService language, LanguageGroupConfig languageGroups,
            Func<string, string> fallback, Action<string> message, OfflineHomeRebateActivityData entries)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.state = state ?? throw new ArgumentNullException(nameof(state));
            this.player = player ?? throw new ArgumentNullException(nameof(player));
            this.language = language ?? throw new ArgumentNullException(nameof(language));
            this.languageGroups = languageGroups ? languageGroups : throw new ArgumentNullException(nameof(languageGroups));
            this.fallback = fallback ?? throw new ArgumentNullException(nameof(fallback));
            this.message = message ?? throw new ArgumentNullException(nameof(message));
            var textAsset = Resources.Load<TextAsset>("HomeActivities/Rebate/entry-texts");
            var settings = Resources.Load<TextAsset>("HomeActivities/Rebate/entry-settings");
            if (!textAsset || !settings) throw new InvalidOperationException("Original rebate entry texts or settings are unavailable.");
            texts = JObject.Parse(textAsset.text).Properties().ToDictionary(row => row.Name, row => (string)row.Value);
            var configuration = JObject.Parse(settings.text);
            if (string.IsNullOrEmpty((string)configuration["manifest"])) throw new InvalidOperationException("Use the selected original entry settings.");
            TopUpRebateShowTimeBeforeEndDays = (int)configuration["TopUpRebateShowTimeBeforeEndDays"];
            if (entries != null && !entries.Owns(state)) throw new ArgumentException("Use the same actual entry state.", nameof(entries));
            ownsEntries = entries == null;
            this.entries = entries ?? new OfflineHomeRebateActivityData(state, () => player.HasPlayer);
            windows.WindowClosed += Closed;
        }

        public string Text(string key) => texts.TryGetValue(key, out string value) ? value : fallback(key);
        public void OpenActivityEntryPanel() => Show();
        public void Tick() { if (!disposed) state.Refresh(); }
        public GameObject Show()
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeRebateActivityWindow));
            if (root) return root;
            var prefab = Resources.Load<GameObject>("HomeActivities/Rebate/ActivityEntryPanel");
            if (!prefab) throw new InvalidOperationException("The original activity entry panel is unavailable.");
            return windows.Popup(prefab, Text, value => { root = value; Bind(value); },
                value => value.GetComponent<ActivityEntryPanel>().Init());
        }

        void Bind(GameObject tree)
        {
            BindEntryContent(tree);
            foreach (var scroll in tree.GetComponentsInChildren<LoopScrollRect>(true))
                scroll.DefaultPrefabSource.InstantiatePrefab = (template, parent, world) =>
                    windows.InstantiateWindowContent(root, template, parent, world, Bind);
        }

        public void BindEntryContent(GameObject tree)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeRebateActivityWindow));
            foreach (var text in tree.GetComponentsInChildren<Zjcs.Official.WorldUI.WorldMultiLanguageText>(true)) text.Localizer = Text;
            foreach (var control in tree.GetComponentsInChildren<MultiLanguageTMPControler>(true)) {
                control.LanguageTypeService = language; control.LanguageGroupConfig = languageGroups;
            }
            foreach (var item in tree.GetComponentsInChildren<HomePlayerUIBase>(true)) item.PlayerServices = player;
            foreach (var linker in tree.GetComponentsInChildren<TipDotNodeLinker>(true)) {
                if (linker.ConfiguredNodeKey.IsValid()) throw new NotSupportedException("Bind the newly configured original rebate graph node.");
                linker.TipDotSystem = player.TipDotSystem;
            }
            foreach (var item in tree.GetComponentsInChildren<ActivityEntryCommonItem>(true)) item.Services = this;
            foreach (var item in tree.GetComponentsInChildren<ActivityEntryBaseClicker>(true)) item.Services = this;
            foreach (var item in tree.GetComponentsInChildren<ActivityEntryOverview>(true)) item.Services = this;
            foreach (var item in tree.GetComponentsInChildren<ActivityEntryPanel>(true)) item.Services = this;
        }

        public static GameObject EntryPrefab(string path)
        {
            string resource;
            if (path == "UI/ActivityEntry/EntryItem/ActivityEntryTopUpRebateItem") resource = "ActivityEntryTopUpRebateItem";
            else if (path == "UI/ActivityEntry/EntryItem/ActivityEntryPayRebateItem") resource = "ActivityEntryPayRebateItem";
            else throw new NotSupportedException("Bind the original activity entry prefab: " + path);
            var prefab = Resources.Load<GameObject>("HomeActivities/Rebate/" + resource);
            if (!prefab) throw new InvalidOperationException("Original entry prefab is unavailable: " + path);
            return prefab;
        }
        public ActivityEntryBaseItem InstantiateEntry(string path, Transform parent)
            => windows.InstantiateWindowContent(root, EntryPrefab(path), parent, false, Bind).GetComponent<ActivityEntryBaseItem>();

        public string GetEntryMainTitleKey(ActivityEntryType type, int id) => $"activity_entry_{type}_{id}_mainTitle";
        public string GetEntrySubTitleKey(ActivityEntryType type, int id) => $"activity_entry_{type}_{id}_subTitle";
        public bool CheckActivityDisabled(int type, int id) => false; // No remote disabled-activity records.
        public bool CheckFunctionDisabled(string function) => false; // The selected offline policy retains these functions.
        public void ShowError(int id, object args, bool translate) => message(Text(id.ToString()));
        public void Navigate(string key, Action<HomeActivityNavigateResult> callback)
            => throw new NotSupportedException("Neither selected original rebate entry has a navigation key.");
        public bool IsValidNavigateTip(string text)
            => throw new NotSupportedException("Neither selected original rebate entry has a navigation callback.");
        public void BroadcastNavigateTip(string text) => message(text);
        public void OpenIntroduction() => state.TryOpen(ActivityEntryType.TopUpRebate);
        public void OpenTake() => state.TryOpen(ActivityEntryType.PayRebate);
        public void RefreshProducts() => state.Refresh(); // Current local products require no server refresh.
        void Closed(GameObject value)
        {
            if (value != root) return;
            root = null; ReleaseSubscription();
        }
        void ReleaseSubscription()
        {
            if (!Released || !subscribed) return;
            subscribed = false; windows.WindowClosed -= Closed;
        }
        public void Dispose()
        {
            if (disposed) return; disposed = true;
            if (ownsEntries) entries.Dispose();
            if (root) windows.Close(root);
            ReleaseSubscription();
        }
    }
}
