using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.ProfessionUI
{
    // Share the original use-item control with a window's actual inventory,
    // material pool and verified money/source queries. Profession state remains
    // with the enclosing common player rather than a second local snapshot.
    public sealed class OfflineNativeUseItemBindings : IProfessionUpgradeBindings
    {
        private readonly IProfessionUpgradeBindings common;
        private readonly IProfessionMaterialServices materials;
        private readonly Func<IProfessionItemInfo, int> itemType;
        private readonly Action<int, long> lack;
        private readonly Func<int, bool> sourceFromMerge;
        private readonly Func<int, bool, long> mergeAmount;
        public IProfessionUpgradePlayer MainPlayer { get; }
        public int MoneyId { get; }
        public OfflineNativeUseItemBindings(IProfessionUpgradeBindings common, IProfessionItemPlayer inventory,
            IProfessionMaterialServices materials, Func<IProfessionItemInfo, int> itemType, int moneyId,
            Action<int, long> lack, Func<int, bool> sourceFromMerge, Func<int, bool, long> mergeAmount)
        {
            this.common = common ?? throw new ArgumentNullException(nameof(common));
            this.materials = materials ?? throw new ArgumentNullException(nameof(materials));
            this.itemType = itemType ?? throw new ArgumentNullException(nameof(itemType));
            this.lack = lack ?? throw new ArgumentNullException(nameof(lack));
            this.sourceFromMerge = sourceFromMerge ?? throw new ArgumentNullException(nameof(sourceFromMerge));
            this.mergeAmount = mergeAmount ?? throw new ArgumentNullException(nameof(mergeAmount));
            MoneyId = moneyId;
            MainPlayer = new Player(common.MainPlayer ?? throw new ArgumentException("Bind the actual common player."),
                inventory ?? throw new ArgumentNullException(nameof(inventory)));
        }
        public bool ManagerAvailable => common.ManagerAvailable;
        public SafeAction OnPlayerUpdate => common.OnPlayerUpdate;
        public IProfessionTipDotSystem TipDotSystem => common.TipDotSystem;
        public ProfessionDetailDefinition GetProfession(int id) => common.GetProfession(id);
        public int GetLevelPropId(int id) => common.GetLevelPropId(id);
        public bool TryGetLevelInfo(int id, int level, out ProfessionUpgradeCostDefinition info) => common.TryGetLevelInfo(id, level, out info);
        public IReadOnlyDictionary<int, long> GetProps(int id, int level) => common.GetProps(id, level);
        public Dictionary<int, long> GetProfessionLevelPropDiff(int id, int from, int to) => common.GetProfessionLevelPropDiff(id, from, to);
        public string GetPropNameText(int type) => common.GetPropNameText(type);
        public string FormatPropValue(int type, long value) => common.FormatPropValue(type, value);
        public void InitPropItem(ProfessionPlayerPropItem row, int type, long value, long next) => common.InitPropItem(row, type, value, next);
        public int GetItemType(IProfessionItemInfo item) => itemType(item);
        public long CalcAwardBadge(ProfessionDetailDefinition profession, IProfessionUpgradePlayer player) => common.CalcAwardBadge(profession, player);
        public ItemIcon GetIcon(int id, Transform parent) => materials.GetIcon(id, parent);
        public void RecycleIcon(ItemIcon icon) => materials.RecycleIcon(icon);
        public void Upgrade(int profession, Action complete) => common.Upgrade(profession, complete);
        public void ShowLackOfItem(int id, long amount) => lack(id, amount);
        public bool IsItemSourceFromMerge(IProfessionUpgradePlayer player, int id)
        { RequirePlayer(player); return sourceFromMerge(id); }
        public long CalcCanMergeAmount(IProfessionUpgradePlayer player, int id, bool recursion)
        { RequirePlayer(player); return mergeAmount(id, recursion); }
        private void RequirePlayer(IProfessionUpgradePlayer player)
        { if (!ReferenceEquals(player, MainPlayer)) throw new ArgumentException("Use the bound native window inventory."); }
        private sealed class Player : IProfessionUpgradePlayer
        {
            private readonly IProfessionUpgradePlayer common;
            private readonly IProfessionItemPlayer inventory;
            public Player(IProfessionUpgradePlayer common, IProfessionItemPlayer inventory) { this.common = common; this.inventory = inventory; }
            public int Profession => common.Profession;
            public bool IsProfessionFunctionLimit => common.IsProfessionFunctionLimit;
            public bool IsProfessionUnlocked(int id) => common.IsProfessionUnlocked(id);
            public int GetProfessionLevel(int id) => common.GetProfessionLevel(id);
            public long GetItemAmount(int id) => inventory.GetItemAmount(id);
            public event Action<IProfessionItemData, long, object> OnItemCountUpdate { add => inventory.OnItemCountUpdate += value; remove => inventory.OnItemCountUpdate -= value; }
            public event Action<int, int> OnProfessionUpgrade { add => common.OnProfessionUpgrade += value; remove => common.OnProfessionUpgrade -= value; }
            public event Action<int, int> OnSkillRankRewardUpdate { add => common.OnSkillRankRewardUpdate += value; remove => common.OnSkillRankRewardUpdate -= value; }
            public event Action<IProfessionItemData, int, int> OnSkillRankUp { add => common.OnSkillRankUp += value; remove => common.OnSkillRankUp -= value; }
            public event Action<Dictionary<int, int>, Dictionary<int, int>> OnSkillRankUpBatch { add => common.OnSkillRankUpBatch += value; remove => common.OnSkillRankUpBatch -= value; }
        }
    }
}
