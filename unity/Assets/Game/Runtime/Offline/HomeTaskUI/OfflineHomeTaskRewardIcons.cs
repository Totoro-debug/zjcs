using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.HomeScreenUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using TaskUI = Zjcs.Official.HomeTaskUI;
using Object = UnityEngine.Object;

namespace Zjcs.Offline.HomeTaskUI
{
    public sealed class OfflineHomeTaskRewardIcons : TaskUI.IItemIconManager, IDisposable
    {
        readonly GameObject root;
        readonly GameObjectPool<ItemIcon> pool, piecePool;
        readonly ItemIconAttachmentManager attachments;
        readonly IDisposable registration;
        readonly OfflineHomeMainlineTaskData tasks;
        readonly OfflineHomeTaskItemAssets itemAssets;
        readonly Dictionary<GameObjectPool<ItemIcon>, RectTransform> defaultTransforms = new Dictionary<GameObjectPool<ItemIcon>, RectTransform>();
        readonly Dictionary<TaskUI.ItemIcon, GameObjectPool<ItemIcon>> borrowed = new Dictionary<TaskUI.ItemIcon, GameObjectPool<ItemIcon>>();
        readonly List<IDisposable> instanceBindings = new List<IDisposable>();
        readonly AttachmentLanguage language;
        bool disposed;

        public OfflineHomeTaskRewardIcons(Transform parent, IProfessionItemIconContext context,
            FontAssetFontService fonts, Action<AudioClip, GameObject> postSound,
            OfflineHomeMainlineTaskData tasks = null, OfflineHomeCurrencyAssets assets = null,
            OfflineHomeTaskItemAssets itemAssets = null, IProfessionSoundHost sound = null)
        {
            if (!parent || context == null || fonts == null || postSound == null)
                throw new ArgumentException("Original task icon services must be bound before activation.");
            this.tasks = tasks ?? OfflineHomeMainlineTaskData.LoadDefault();
            this.itemAssets = itemAssets;
            if (itemAssets && context.Config != itemAssets.IconConfig)
                throw new ArgumentException("Bind the current original task item quality configuration.", nameof(context));
            if (itemAssets && sound == null) throw new ArgumentNullException(nameof(sound));
            assets = assets ?? OfflineHomeCurrencyAssets.LoadDefault();
            var rewards = itemAssets ? itemAssets.Images : Resources.Load<OfflineProfessionImageCatalog>("Home/OfflineHomeTaskRewardImages");
            if (!rewards || rewards.Entries == null || (itemAssets ? rewards.Entries.Length == 0 : rewards.Entries.Length != 7))
                throw new InvalidOperationException("Original mainline reward images are unbound.");
            var rewardAttachments = itemAssets ? itemAssets.Images : Resources.Load<OfflineProfessionImageCatalog>("Home/OfflineHomeTaskRewardAttachments");
            if (!rewardAttachments || rewardAttachments.Entries == null || (!itemAssets && rewardAttachments.Entries.Length != 2))
                throw new InvalidOperationException("Original mainline reward attachments are unbound.");
            language = new AttachmentLanguage(Resources.Load<TextAsset>("Home/home-task-attachment-language"));
            var merged = ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();
            merged.Entries = rewards.Entries.Concat(rewardAttachments.Entries).Concat(assets.images.Entries)
                .GroupBy(entry => entry.AssetGuid).Select(group => group.First()).ToArray();
            OfflineProfessionImageResourceLoader images;
            try { images = new OfflineProfessionImageResourceLoader(merged); }
            finally { Object.Destroy(merged); }
            attachments = new ItemIconAttachmentManager(images, () => itemAssets ? itemAssets.AttachmentConfig : assets.attachmentConfig, new GAction());
            root = new GameObject("HomeTaskRewardIconPools", typeof(RectTransform));
            root.transform.SetParent(parent, false);
            OfflineUiBindings binding = null;
            binding = new OfflineUiBindings {
                Localize = Text,
                Font = () => OfflineHomeHudAssets.LoadDefault().defaultFont,
                Images = _ => images,
                Pool = (scope, prefab, slot, keepWorld) => Create(prefab, slot, keepWorld)
            };
            registration = OfflineUiBindingModule.Register(root.transform, binding);
            pool = MakePool(itemAssets ? itemAssets.DefaultPrefab : assets.itemIconPrefab, "HomeTaskItemIconDefault");
            if (itemAssets) piecePool = MakePool(itemAssets.PiecePrefab, "HomeTaskItemIconPiece");

            string Text(string key) => itemAssets && itemAssets.ContainsText(key) ? itemAssets.Text(key)
                : this.tasks.Texts.ContainsKey(key) ? this.tasks.Text(key) : language.Text(key, assets.Text);
            GameObjectPool<ItemIcon> MakePool(GameObject prefab, string name)
                => new GameObjectPool<ItemIcon>(root.transform, (slot, _, active) => {
                    var icon = Create(prefab, slot, false);
                    if (active) icon.SetActive(true);
                    return icon;
                }, name);

            GameObject Create(GameObject prefab, Transform slot, bool keepWorld)
            {
                var staging = new GameObject("InactiveTaskIconBindings", typeof(RectTransform));
                staging.SetActive(false);
                staging.transform.SetParent(root.transform, false);
                try {
                    var instance = Object.Instantiate(prefab, staging.transform, false);
                    instance.SetActive(false);
                    instanceBindings.Add(OfflineUiBindingModule.Register(instance.transform, binding));
                    foreach (var text in instance.GetComponentsInChildren<TMP_Text>(true))
                        if (text.font) fonts.SetupFont(text.font);
                    foreach (var text in instance.GetComponentsInChildren<WorldMultiLanguageText>(true)) {
                        text.Localizer = Text;
                        var originalFont = text.GetComponent<TMP_Text>()?.font;
                        if (originalFont) text.FontProvider = () => originalFont;
                    }
                    foreach (var icon in instance.GetComponentsInChildren<ItemIcon>(true)) {
                        icon.Bind(context);
                        if (icon.gameObject == instance) {
                            var bridge = icon.gameObject.AddComponent<OfflineHomeTaskRewardIcon>();
                            bridge.Bind(icon);
                        }
                    }
                    foreach (var piece in instance.GetComponentsInChildren<ItemIconItemPiece>(true))
                        piece.Services = new PieceServices(itemAssets, context.Player);
                    foreach (var attachment in instance.GetComponentsInChildren<ItemIconAttachment>(true)) attachment.Bind(attachments);
                    foreach (var controller in instance.GetComponentsInChildren<TaskUI.MultiLanguageTransformControler>(true)) {
                        controller.LanguageTypeService = language;
                        controller.GetLanguageGroup = language.Group;
                    }
                    foreach (var buttonSound in instance.GetComponentsInChildren<WorldButtonSound>(true)) buttonSound.Post = postSound;
                    if (sound != null) {
                        foreach (var click in instance.GetComponentsInChildren<UIClickSound>(true)) click.AkEvent.InstanceHost = sound;
                        foreach (var effect in instance.GetComponentsInChildren<AkEvent>(true)) effect.data.InstanceHost = sound;
                    }
                    foreach (var progress in instance.GetComponentsInChildren<WorldItemProgress>(true))
                        progress.Compact = value => CultureNumberArg.Compact(value).ToString();
                    instance.transform.SetParent(slot, keepWorld);
                    return instance;
                }
                finally { Object.Destroy(staging); }
            }
        }

        public TaskUI.ItemIcon GetIcon(int classId, Transform parent)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeTaskRewardIcons));
            RefreshLanguage();
            GameObjectPool<ItemIcon> owner;
            if (itemAssets) owner = itemAssets.Prefab(classId) == itemAssets.PiecePrefab ? piecePool : pool;
            else { tasks.CopyItemRow(classId); owner = pool; }
            var icon = owner.Borrow(parent);
            icon.SetUIGray(false);
            var rect = icon.GetComponent<RectTransform>();
            if (defaultTransforms.TryGetValue(owner, out var defaultTransform)) Copy(rect, defaultTransform);
            else {
                defaultTransform = new GameObject("TaskIconDefaultTransform", typeof(RectTransform)).GetComponent<RectTransform>();
                defaultTransform.SetParent(root.transform, false);
                Copy(defaultTransform, rect);
                defaultTransforms.Add(owner, defaultTransform);
            }
            icon.Init(classId);
            var bridge = icon.GetComponent<OfflineHomeTaskRewardIcon>();
            borrowed.Add(bridge, owner);
            return bridge;
        }

        // Selected UIUtils.CopyRectTransform, preserving assignment order.
        static void Copy(RectTransform target, RectTransform source)
        {
            target.pivot = source.pivot; target.sizeDelta = source.sizeDelta;
            target.anchorMax = source.anchorMax; target.anchorMin = source.anchorMin;
            target.anchoredPosition = source.anchoredPosition; target.localScale = source.localScale;
            target.localRotation = source.localRotation; target.localPosition = source.localPosition;
        }
        public void RecycleIcon(TaskUI.ItemIcon icon)
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeTaskRewardIcons));
            if (!(icon is OfflineHomeTaskRewardIcon bridge) || !borrowed.TryGetValue(icon, out var owner))
                throw new ArgumentException("An active icon borrowed from this task owner is required.", nameof(icon));
            owner.Return(bridge.Native); borrowed.Remove(icon);
        }
        sealed class PieceServices : IProfessionItemPieceIconServices
        {
            readonly OfflineHomeTaskItemAssets assets;
            readonly IProfessionItemPlayer player;
            public PieceServices(OfflineHomeTaskItemAssets assets, IProfessionItemPlayer player)
            { this.assets = assets ? assets : throw new ArgumentNullException(nameof(assets)); this.player = player ?? throw new ArgumentNullException(nameof(player)); }
            public int? PieceMergeCount(int id) => assets.PieceMergeCount(id);
            public bool CanMergeItemPiece(int id) => assets.CanMergeItemPiece(id, player.GetItemAmount);
        }
        // The enclosing language owner also calls this after a language change.
        public void RefreshLanguage()
        {
            if (disposed) throw new ObjectDisposedException(nameof(OfflineHomeTaskRewardIcons));
            language.CurrentLanguage = LanguageManager.Instance.CurrentLanguage;
        }
        sealed class AttachmentLanguage : ILanguageTypeService
        {
            readonly Dictionary<LanguageType, int> groups = new Dictionary<LanguageType, int>();
            readonly JObject texts;
            LanguageType current;
            public AttachmentLanguage(TextAsset configuration)
            {
                if (!configuration) throw new InvalidOperationException("Original attachment language groups are unbound.");
                var data = JObject.Parse(configuration.text); texts = (JObject)data["texts"];
                foreach (var row in data["configuration"]["LanguageGroupMappingDict"]["mSerializeBuffer"])
                    foreach (int type in row["Value"].Values<int>()) groups.Add((LanguageType)type, (int)row["Key"]);
                current = LanguageManager.Instance.CurrentLanguage;
            }
            // Original LanguageGroupConfig.GetLanguageGroupByType fallback: Zh=0.
            public int Group(LanguageType type) => groups.TryGetValue(type, out int value) ? value : 0;
            public string Text(string key, Func<string, string> fallback) => (string)texts[key] ?? fallback(key);
            public LanguageType CurrentLanguage {
                get => current;
                set { if (current == value) return; current = value; OnLanguageChanged?.Invoke(value); }
            }
            public bool IsShowLanguageKey { get; set; }
            public bool IsShowMissingKeyText { get; set; }
            public event Action<LanguageType> OnLanguageChanged;
        }
        public void Dispose()
        {
            if (disposed) return;
            disposed = true;
            pool.Destory(); piecePool?.Destory(); borrowed.Clear(); defaultTransforms.Clear(); attachments.Dispose();
            foreach (var binding in instanceBindings) binding.Dispose();
            instanceBindings.Clear(); registration.Dispose(); Object.Destroy(root);
        }
    }
}
