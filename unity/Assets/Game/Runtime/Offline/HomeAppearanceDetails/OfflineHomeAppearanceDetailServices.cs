using System;
using System.Collections.Generic;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.AppearanceDetailUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeAppearanceItems;

namespace Zjcs.Offline.HomeAppearanceDetails
{
    // The original detail only queries metadata. The owning window supplies
    // the actual player sex, preview destination and system-message channel.
    public sealed class OfflineHomeAppearanceDetailServices : IAppearanceItemDetailServices
    {
        readonly OfflineHomeAppearanceItemIcons items;
        readonly OfficialAppearanceDetailAssets assets;
        readonly Func<Sex> sex;
        readonly Action<int> preview;
        readonly Action<string> message;
        readonly Dictionary<ItemType, Dictionary<Quality, long>> fashion = new Dictionary<ItemType, Dictionary<Quality, long>>();
        public OfflineHomeAppearanceDetailServices(OfflineHomeAppearanceItemIcons items, Func<Sex> sex,
            Action<int> preview, Action<string> message, OfficialAppearanceDetailAssets assets = null)
        {
            this.items = items ?? throw new ArgumentNullException(nameof(items));
            this.sex = sex ?? throw new ArgumentNullException(nameof(sex));
            this.preview = preview ?? throw new ArgumentNullException(nameof(preview));
            this.message = message ?? throw new ArgumentNullException(nameof(message));
            this.assets = assets ? assets : OfficialAppearanceDetailAssets.LoadDefault();
            var data = JObject.Parse(this.assets.data.text);
            if (string.IsNullOrEmpty((string)data["manifest"])) throw new InvalidOperationException("Use the fixed-source fashion groups.");
            // FashionExpGroupInfoParser.PostParse preserves duplicate-key errors
            // and shares the same quality dictionary for every type in a group.
            foreach (var group in data["FashionGroups"])
            {
                var values = new Dictionary<Quality, long>();
                var qualities = (JArray)group["FashionQualityList"];
                var amounts = (JArray)group["FashionExpList"];
                for (int i = 0; i < qualities.Count; i++) values.Add((Quality)(int)qualities[i], (long)amounts[i]);
                foreach (var type in group["FashionItemTypeList"]) fashion.Add((ItemType)(int)type, values);
            }
        }
        public Sex Sex => sex();
        public ItemInfo GetItemInfo(int id) => items.TryGetInfo(id) ?? throw new ArgumentOutOfRangeException(nameof(id));
        public AppendAppearanceInfo GetAppearanceInfo(int id) => (AppendAppearanceInfo)GetItemInfo(id).PartInfo;
        public bool IsTimeLimit(ItemInfo info) => ((IAppendAppearanceItemInfo)info).IsTimeLimit;
        public bool HasConfigFashionExp(int itemId, ItemType type, Quality quality)
        {
            RequireSelected(itemId, type);
            return fashion.TryGetValue(type, out var values) && values.ContainsKey(quality);
        }
        public long GetConfigFashionExp(int itemId, ItemType type, Quality quality)
        {
            RequireSelected(itemId, type);
            return fashion.TryGetValue(type, out var values) && values.TryGetValue(quality, out long value) ? value : 0;
        }
        void RequireSelected(int id, ItemType type)
        {
            // The selected rebate costumes use FashionExpUtil's default group
            // provider. Other item providers must retain their own original rule.
            if ((int)type != 319 || GetItemInfo(id).ItemType != type)
                throw new ArgumentOutOfRangeException(nameof(type));
        }
        public bool GetAppearanceCanUseBySex(int id, Sex value)
        {
            var info = items.TryGetInfo(id)?.PartInfo as AppendAppearanceInfo;
            if (info == null) return false;
            if (!info.IsUseSpine) return true;
            if (info.SkinDict == null || info.SkinDict.Count <= 0) return false;
            return info.SkinDict.ContainsKey(value);
        }
        public void SetUIGray(GameObject target, bool gray) => ItemDetailUiGray.Apply(target, gray, assets.imageGray, assets.textGray);
        public void PopupPreviewAppearance(int id) => preview(id);
        public void SystemMessage(string key) => message(key);
    }
}
