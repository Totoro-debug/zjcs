using System;
using System.Collections.Generic;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.AppearancePreviewUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ItemAppearanceUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;

namespace Zjcs.Offline.AppearancePreviewUI
{
    // Read-only adapters for the original preview. Current formal parsers own
    // skin compatibility/conflicts; the actual saved player owns the source.
    public sealed class OfflineAppearancePreviewServices : IAppearancePreviewServices, IAppearancePreviewProfessions
    {
        sealed class PlayerSource : IAppearancePreviewPlayer
        {
            readonly IProfessionPlayerAppearanceBindings source;
            internal PlayerSource(IProfessionPlayerAppearanceBindings source) { this.source = source; }
            public long Id => source.MainPlayer.Id;
            public Sex Sex => source.MainPlayer.Sex;
            public Profession Profession => (Profession)source.MainPlayer.Profession;
            public AppearanceData AppearanceData => source.MainPlayer.AppearanceData as AppearanceData
                ?? throw new InvalidOperationException("Bind the actual saved player appearance.");
            public Profession GetSafeProfession() => Profession != Profession.None ? Profession : (Profession)source.GetBaseProfession(0);
        }
        readonly IProfessionPlayerAppearanceBindings source;
        readonly Func<int, ItemInfo> item;
        readonly Func<int, AppendAppearanceInfo> appearance;
        readonly Action<Component, string, bool> play;
        readonly HashSet<ItemType> honorTypes;
        readonly Dictionary<int, HashSet<Profession>> ranks = new Dictionary<int, HashSet<Profession>>();
        readonly Dictionary<(Profession, Sex), int> professionBodyRewards = new Dictionary<(Profession, Sex), int>();
        readonly Dictionary<Profession, List<EquipPos>> equipment = new Dictionary<Profession, List<EquipPos>>();
        readonly ProfessionAppearanceResolver resolver;
        public IAppearancePreviewPlayer Player { get; }
        public ProfessionAppearanceTables Tables { get; }
        public IAppearancePreviewProfessions Professions => this;
        public IEnumerable<SkinType> ProfessionSkinTypeList { get; }

        public OfflineAppearancePreviewServices(IProfessionPlayerAppearanceBindings source, ProfessionAppearanceTables tables,
            Func<int, ItemInfo> item, Func<int, AppendAppearanceInfo> appearance, Action<Component, string, bool> play,
            OfficialAppearancePreviewAssets assets = null)
        {
            this.source = source ?? throw new ArgumentNullException(nameof(source));
            Tables = tables ?? throw new ArgumentNullException(nameof(tables));
            this.item = item ?? throw new ArgumentNullException(nameof(item));
            this.appearance = appearance ?? throw new ArgumentNullException(nameof(appearance));
            this.play = play ?? throw new ArgumentNullException(nameof(play));
            Player = new PlayerSource(source); resolver = new ProfessionAppearanceResolver(tables);
            var selected = assets ? assets : OfficialAppearancePreviewAssets.LoadDefault();
            var data = JObject.Parse(selected.data.text);
            if (string.IsNullOrEmpty((string)data["manifest"])) throw new InvalidOperationException("Use the fixed-source original preview configuration.");
            honorTypes = new HashSet<ItemType>(data["HonorItemTypes"].Select(value => (ItemType)(int)value));
            ProfessionSkinTypeList = data["ProfessionSkinTypes"].Select(value => (SkinType)(int)value).ToList();
            // The original post-parse maps preserve configuration traversal,
            // HashSet insertion order, duplicate-key errors and null fallback.
            foreach (var row in data["Professions"])
            {
                var profession = (Profession)(int)row["Profession"]; int rank = (int)row["Rank"];
                if (!ranks.TryGetValue(rank, out var list)) ranks.Add(rank, list = new HashSet<Profession>());
                list.Add(profession);
                foreach (var pair in Get(profession).AppendAppearanceRewards)
                    if (pair.Value.TryGetValue(SkinType.body, out int reward)) professionBodyRewards.Add((profession, pair.Key), reward);
            }
            foreach (var row in data["EquipTypes"])
                foreach (var value in row["Professions"])
                {
                    var profession = (Profession)(int)value;
                    if (!equipment.TryGetValue(profession, out var list)) equipment.Add(profession, list = new List<EquipPos>());
                    list.Add((EquipPos)(int)row["EquipPos"]);
                }
        }
        public ItemInfo GetItemInfo(int id) => item(id);
        public AppendAppearanceInfo GetAppearanceInfo(int id) => appearance(id);
        public bool IsHonorItemType(ItemType type) => honorTypes.Contains(type);
        public List<EquipPos> GetEquipPosByProfession(Profession profession) => equipment.TryGetValue(profession, out var list) ? list : null;
        public SkinType ToSkinType(ItemType type)
        {
            int mapped = OfflineWardrobeRules.SkinTypeForItemType((int)type);
            if (mapped == 0) throw new NotSupportedException("It is no supported type(" + type + ") to skin type");
            return (SkinType)mapped;
        }
        public AppearanceData CloneAppearance() => OfflineProfessionAppearanceBindings.Clone(Player.AppearanceData);
        public bool IsFilterSkinInfo(SpineSkinInfo current, SpineSkinInfo target) => resolver.IsFilterSkinInfo(current, target);
        public string GetProfessionIdStr(Profession profession) => source.GetProfessionIdStr((int)profession);
        public void PlayAnimation(Component graphic, string name, bool loop) => play(graphic, name, loop);
        public ProfessionAppearanceBaseInfo Get(Profession profession) => Tables.ProfessionBaseInfoParser.Get(profession);
        public Profession GetProfessionsSerial(Profession profession)
        {
            var info = Get(profession);
            while (info.PrePro != Profession.None) info = Get(info.PrePro);
            return info.Profession;
        }
        public bool BodyClotheIsProfessionAppearance(int id) => professionBodyRewards.ContainsValue(id);
        public IEnumerable<Profession> GetProfessionsByRank(int rank) => ranks.TryGetValue(rank, out var list) ? list : null;
        public bool TryGetAppendAppearanceRewardItemId(Profession profession, Sex sex, SkinType type, out int result)
        {
            result = 0; var info = Get(profession);
            return info != null && info.AppendAppearanceRewards.TryGetValue(sex, out var values) && values.TryGetValue(type, out result);
        }
    }
}
