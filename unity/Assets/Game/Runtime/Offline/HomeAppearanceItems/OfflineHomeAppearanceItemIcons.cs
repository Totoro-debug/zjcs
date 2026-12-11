using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.HomeAppearanceItems
{
    // The selected original factory and item records augment the actual icon
    // owner. Inventory, item-detail navigation and recycling stay with that owner.
    public sealed class OfflineHomeAppearanceItemIcons
    {
        sealed class Info : ItemInfo, IAppendAppearanceItemInfo
        {
            readonly JObject row, flags;
            readonly Func<Sex> sex;
            readonly AppendAppearanceInfo appearance;
            public Info(JObject row, JObject flags, JObject part, JObject time, Func<Sex> sex)
            {
                this.row = row; this.flags = flags; this.sex = sex;
                appearance = new AppendAppearanceInfo {
                    ClassId = (int)part["ClassId"], IsUseSpine = (bool)part["IsUseSpine"], ItemInfo = this,
                    SkinDict = part["SkinDict"] is JObject skins ? skins.Properties().ToDictionary(value => (Sex)int.Parse(value.Name), value => (int)value.Value) : null,
                    IconDict = part["IconDict"] is JObject icons ? icons.Properties().ToDictionary(value => (Sex)int.Parse(value.Name), value => (string)value.Value) : null
                };
                ItemTimeLimitInfo = time == null ? null : new ItemTimeLimitInfo { Duration = (int)time["Duration"] };
            }
            public override int ClassId => (int)row["ClassId"];
            public override string Icon => appearance.IconDict != null && appearance.IconDict.TryGetValue(sex(), out string path)
                ? path : (string)row["RawIcon"];
            public override string IconEffect => (string)row["IconEffect"];
            public override Quality Quality => (Quality)(int)row["Quality"];
            public override bool CanOverlap => (bool)row["CanOverlap"];
            public override ItemType ItemType => (ItemType)(int)row["ItemType"];
            public override int Rank => (int)row["Rank"];
            public override object PartInfo => appearance;
            public override bool IsSkillPiece => (bool)flags["IsSkillPiece"];
            public override bool IsSkill => (bool)flags["IsSkill"];
            public override bool IsEquip => (bool)flags["IsEquip"];
            public override object GetFakeIcon() => null;
            public bool IsTimeLimit => ItemTimeLimitInfo != null;
            public ItemTimeLimitInfo ItemTimeLimitInfo { get; }
        }

        readonly OfficialHomeAppearanceItemAssets assets;
        readonly Dictionary<int, Info> items;
        readonly Dictionary<string, string> texts;
        readonly JObject factory;
        readonly Func<DateTime> clock;

        public OfflineHomeAppearanceItemIcons(Func<Sex> sex, Func<DateTime> clock,
            OfficialHomeAppearanceItemAssets assets = null)
        {
            if (sex == null) throw new ArgumentNullException(nameof(sex));
            this.clock = clock ?? throw new ArgumentNullException(nameof(clock));
            this.assets = assets ? assets : OfficialHomeAppearanceItemAssets.LoadDefault();
            var data = JObject.Parse(this.assets.data.text);
            if (string.IsNullOrEmpty((string)data["manifest"])) throw new InvalidOperationException("Use the fixed original appearance item records.");
            factory = (JObject)data["Factory"];
            var parts = data["AppendAppearances"].ToDictionary(value => (int)value["ClassId"], value => (JObject)value);
            var times = data["ItemTimeLimits"].ToDictionary(value => (int)value["ClassId"], value => (JObject)value);
            items = data["Items"].ToDictionary(value => (int)value["ClassId"], value => {
                int id = (int)value["ClassId"];
                times.TryGetValue(id, out var time);
                return new Info((JObject)value, (JObject)data["ItemFlags"][id.ToString()], parts[id], time, sex);
            });
            if (!items.Keys.OrderBy(value => value).SequenceEqual(parts.Keys.OrderBy(value => value)))
                throw new InvalidOperationException("Bind every selected original appearance part.");
            texts = JObject.Parse(this.assets.texts.text).Properties().ToDictionary(value => value.Name, value => (string)value.Value);
        }

        public ItemInfo TryGetInfo(int id) => items.TryGetValue(id, out var info) ? info : null;

        // ItemIconManager.GetIconGameObject and IconConfigPool.GetGoPrefab keep
        // their original first-ID-match, first-type-match, default order.
        public string OriginalPrefabGuid(ItemInfo info)
        {
            if (info != null) {
                var ids = factory["IdList"].Values<int>().ToList();
                int index = ids.IndexOf(info.ClassId);
                if (index >= 0) return (string)factory["IdPrefabList"][index]["guid"];
            }
            var types = factory["TypeList"].Values<int>().ToList();
            int selected = types.IndexOf(info == null ? 0 : (int)info.ItemType);
            return (string)(selected < 0 ? factory["DefPrefab"]["guid"] : factory["PrefabList"][selected]["guid"]);
        }

        public GameObject TryGetPrefab(ItemInfo info)
        {
            if (info == null || !items.ContainsKey(info.ClassId)) return null;
            if (OriginalPrefabGuid(info) != (string)factory["SelectedPrefabGuid"])
                throw new InvalidOperationException("Bind the changed original appearance icon selection.");
            return assets.iconPrefab;
        }

        public void BindIcon(ItemIcon icon)
        {
            if (icon is ItemIconAppendAppearance appearance) appearance.BindClock(clock);
        }
        public string TryText(string key) => key != null && texts.TryGetValue(key, out string text) ? text : null;
        public AudioClip TrySound(uint id) => assets.sounds.FirstOrDefault(value => value.eventId == id)?.clip;
    }
}
