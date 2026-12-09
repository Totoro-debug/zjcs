using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.ProfessionUI
{
    // A scene supplies its actual catalog/player/window owners while the shared
    // native ItemIcon keeps its original colors, source queries and interaction.
    public sealed class OfflineSceneItemIconContext : IProfessionItemIconContext
    {
        readonly IProfessionItemIconContext common;
        readonly Func<int, IProfessionItemInfo> readInfo;
        readonly Func<GameObject, Transform, EUIInstantiateFlag, GameObject> instantiate;
        readonly Action<IProfessionItemData, IWindowOperator, long, Action<GameObject>> popupData;
        readonly Action<IProfessionItemInfo, IWindowOperator, long, Action<GameObject>> popupInfo;
        public Action<GameObject, bool> Gray { get; set; }
        public Func<int, IReadOnlyList<IProfessionItemSource>> SourceData { get; set; }
        public Func<int, string> ItemNameKey { get; set; }
        public Func<string, object> CultureTextOverride { get; set; }
        public Func<int, object> LocationInfos { get; set; }
        public Func<int, bool, bool> MergeAvailability { get; set; }
        public ItemIconConfig Config { get; }
        public IProfessionItemPlayer Player { get; }
        public UnityEngine.Object GrayConfig => common.GrayConfig;
        public IProfessionItemColors Colors => common.Colors;

        public OfflineSceneItemIconContext(IProfessionItemIconContext common, ItemIconConfig config,
            IProfessionItemPlayer player, Func<int, IProfessionItemInfo> readInfo,
            Func<GameObject, Transform, EUIInstantiateFlag, GameObject> instantiate,
            Action<IProfessionItemData, IWindowOperator, long, Action<GameObject>> popupData,
            Action<IProfessionItemInfo, IWindowOperator, long, Action<GameObject>> popupInfo)
        {
            this.common = common ?? throw new ArgumentNullException(nameof(common));
            Config = config ? config : throw new ArgumentNullException(nameof(config));
            Player = player ?? throw new ArgumentNullException(nameof(player));
            this.readInfo = readInfo ?? throw new ArgumentNullException(nameof(readInfo));
            this.instantiate = instantiate ?? throw new ArgumentNullException(nameof(instantiate));
            this.popupData = popupData ?? throw new ArgumentNullException(nameof(popupData));
            this.popupInfo = popupInfo ?? throw new ArgumentNullException(nameof(popupInfo));
        }
        public IProfessionItemInfo GetItemInfo(int itemId) => readInfo(itemId)
            ?? throw new InvalidOperationException("Original scene item definition is absent: " + itemId);
        public object Compact(long count) => common.Compact(count);
        public object CultureText(string key) => CultureTextOverride != null ? CultureTextOverride(key) : common.CultureText(key);
        public string GetItemNameKey(int itemId) => ItemNameKey != null ? ItemNameKey(itemId) : common.GetItemNameKey(itemId);
        public bool TryGetSourceData(int itemId, out IReadOnlyList<IProfessionItemSource> sources)
        {
            if (SourceData == null) return common.TryGetSourceData(itemId, out sources);
            sources = SourceData(itemId); return sources != null;
        }
        public bool CanMerge(int itemId, bool recursion) => MergeAvailability != null ? MergeAvailability(itemId, recursion) : common.CanMerge(itemId, recursion);
        public object GetLocationInfos(int itemId) => LocationInfos != null ? LocationInfos(itemId) : common.GetLocationInfos(itemId);
        public void SetUIGray(UnityEngine.Object config, GameObject target, bool gray) { if (Gray != null) Gray(target, gray); else common.SetUIGray(config, target, gray); }
        public void SetSoundSwitch(ProfessionItemSoundSwitch value, GameObject emitter) => common.SetSoundSwitch(value, emitter);
        public GameObject Instantiate(GameObject prefab, Transform parent, EUIInstantiateFlag flag = EUIInstantiateFlag.All)
            => instantiate(prefab, parent, flag);
        public void InstantiateAsync(string prefab, Transform parent, Action<GameObject> callback)
            => common.InstantiateAsync(prefab, parent, callback);
        public void PopupInfoDialog(IProfessionItemData data, IWindowOperator owner, long required, Action<GameObject> callback)
            => popupData(data, owner, required, callback);
        public void PopupInfoDialog(IProfessionItemInfo info, IWindowOperator owner, long required, Action<GameObject> callback)
            => popupInfo(info, owner, required, callback);
    }
}
