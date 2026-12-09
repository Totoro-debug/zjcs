using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Offline.CookingUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ProfessionUI;
using AwardItem = Zjcs.Official.HomeAwardUI.ItemInfo;
using AwardType = Zjcs.Official.HomeAwardUI.ItemType;

// The exercise supplies real item definitions and the same native icon pool as
// the cooking page. Save writes belong exclusively to the crafting transaction.
sealed class CookingAwardItems : IHomeAwardItemServices, IHomeAwardIconServices
{
    sealed class Info : AwardItem
    {
        internal Zjcs.Offline.ItemMergeUI.ItemMergeViewItem Row;
        public override int ClassId => Row.ClassId;
        public override string Icon => Row.RawIcon;
        public override string IconEffect => Row.IconEffect;
        public override Quality Quality => (Quality)Row.Quality;
        public override bool CanOverlap => Row.CanOverlap;
        public override AwardType ItemType => (AwardType)Row.ItemType;
        public override int Rank => Row.Rank;
        public override object PartInfo => null;
        public override bool IsEquip => false;
        public override bool IsSkill => false;
        public override bool IsSkillPiece => false;
        public override object GetFakeIcon() => Row.GetFakeIcon();
    }
    readonly OfflineCookingAssets assets;
    readonly OfflineNativeMaterialIcons icons;
    readonly OfflineInactiveUiFactory factory;
    readonly IProfessionItemIconContext context;
    readonly Func<string, string> text;
    public CookingAwardItems(OfflineCookingAssets assets, OfflineNativeMaterialIcons icons,
        OfflineInactiveUiFactory factory, IProfessionItemIconContext context, Func<string, string> text)
    { this.assets = assets; this.icons = icons; this.factory = factory; this.context = context; this.text = text; }
    public AwardItem GetItemInfo(int id)
    {
        var row = assets.Item(id);
        if (row.ItemType != (int)AwardType.Cooking) throw new InvalidOperationException("This receipt exercise requires an actual cooking item.");
        return new Info { Row = row };
    }
    public HomeAwardIcon InstantiateAward(Transform parent, AwardData data, Action<HomeAwardIcon, AwardData> init,
        bool autoTransition, bool isSelf, bool showOutputAddition)
    {
        var root = factory.Create(OfficialHomeAwardQueueAssetCatalog.LoadDefault().defaultIconPrefab, parent, active: false);
        var icon = root.GetComponent<HomeAwardIcon>(); icon.Services = this;
        icon.Init(data, init, autoTransition, isSelf, showOutputAddition); root.SetActive(true); return icon;
    }
    public ItemIcon GetIcon(AwardItem info, Transform parent) => icons.GetIcon(info.ClassId, parent);
    public ItemIcon GetIcon(IProfessionItemData item, Transform parent) => throw new InvalidOperationException("Craft receipts contain item class and amount, not equipment indices.");
    public void RecycleIcon(ItemIcon icon) => icons.RecycleIcon(icon);
    public IProfessionItemData GetItem(ulong index) => throw new InvalidOperationException("Craft receipts have no indexed item.");
    public object Compact(long count) => context.Compact(count);
    public string Text(string key) => text(key);
    public string GetItemNameKey(int id) => assets.Item(id).NameKey;
    public object CultureText(string key) => context.CultureText(key);
    public object DecorateExtra(object value, Color color) => throw new InvalidOperationException("Craft receipts contain no extra output.");
    public int MoneyId => throw new InvalidOperationException("Cooking output is not currency.");
    public int PlayerExpItemId => assets.Data.PlayerExpItemId;
    public double GetMoneyAdditionPercent() => throw new InvalidOperationException("Cooking output has no money addition.");
    public double GetExperienceAdditionPercent() => throw new InvalidOperationException("Cooking output has no experience addition.");
    public IHomeAwardAsset<Sprite> LoadSprite(string path) => throw new InvalidOperationException("No income illustration is requested by cooking output.");
    public IHomeAwardOutputAddition GetOutputAddition(ItemIcon icon) => throw new InvalidOperationException("Craft receipts contain no output addition.");
}

sealed class CookingAwardAttachments : IItemIconAttachmentManager
{
    readonly IItemIconAttachmentManager common;
    readonly OfflineInactiveUiFactory factory;
    public CookingAwardAttachments(IItemIconAttachmentManager common, OfflineInactiveUiFactory factory)
    { this.common = common; this.factory = factory; }
    public GameObject GetAttachment(ItemIconAttachmentType type, Transform parent, bool active)
        => type == ItemIconAttachmentType.ExtraGetTip
            ? factory.Create(OfficialHomeAwardQueueAssetCatalog.LoadDefault().extraGetPrefab, parent, active: active)
            : common.GetAttachment(type, parent, active);
    public void RecycleAttachment(ItemIconAttachmentType type, ItemIconAttachmentCell cell)
    {
        if (type == ItemIconAttachmentType.ExtraGetTip) UnityEngine.Object.Destroy(cell.gameObject);
        else common.RecycleAttachment(type, cell);
    }
}
