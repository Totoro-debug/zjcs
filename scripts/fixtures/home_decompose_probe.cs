using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Official.HomeDecomposeUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;
using Object = UnityEngine.Object;

public sealed class DecomposeProbe : IHomeDecomposeViewServices, IHomeDecomposePlayer, IHomeDecomposeItemComparer
{
    public sealed class Info : IHomeDecomposeItemInfo
    {
        public int ClassId { get; set; }
        public ItemType ItemType { get; set; }
        public Quality Quality { get; set; }
        public string Icon => string.Empty;
        public string IconEffect => string.Empty;
        public bool CanOverlap => ItemType != ItemType.Sword;
        public object GetFakeIcon() => null;
        public Dictionary<int, long> RecycleReward { get; set; }
        public int Group = 1;
        public int GetRecycleGroupCount() => Group;
    }
    public sealed class Item : HomeDecomposeItemData
    {
        public Info Definition;
        public ulong Index;
        public long Amount;
        public bool Locked, Worn, Better, Show = true;
        public override int Id => Definition.ClassId;
        public override ulong ItemIndex => Index;
        public override long Count => Amount;
        public override IHomeDecomposeItemInfo Info => Definition;
        public override Quality GetQuality() => Definition.Quality;
        public override bool CanExpire() => false;
        public override HomeDecomposeItemData CloneWrapForAnother() => (Item)MemberwiseClone();
        public override void SetCount(long count) { Amount = count; }
    }
    sealed class Token : IDisposable
    {
        Action release;
        public Token(Action release) { this.release = release; }
        public void Dispose() { var action = release; release = null; action?.Invoke(); }
    }
    public readonly List<Item> Inventory = new List<Item>();
    public readonly Dictionary<int, Info> Definitions = new Dictionary<int, Info>();
    public readonly List<string> Messages = new List<string>(), Requests = new List<string>(), Trace = new List<string>();
    public readonly Queue<Action> Replies = new Queue<Action>();
    public Action Confirmation;
    public int Mask, Subscribers, Conditions;
    public bool TreasureValid = true;
    Action<ulong, bool> locks;
    Action<int, ulong, ulong> equipped;
    Action<HomeDecomposeItemData, int> status;
    public IHomeDecomposePlayer Player => this;
    public IReadOnlyCollection<ItemType> EquipTypes { get; } = new[] { ItemType.Sword };
    public IReadOnlyCollection<ItemType> SplitItemTypes { get; } = new[] { ItemType.Sword, ItemType.PetPiece, ItemType.TreasurePiece, ItemType.PetAbilityFood, ItemType.CommonEquipPiece };
    public IReadOnlyList<object> SplitFunctionConditions { get; } = new object[] { "quality-1", "quality-2" };
    public static string Format(string key, object[] args) => key + (args == null || args.Length == 0 ? string.Empty : ":" + string.Join(",", args));
    public static DecomposeProbe Create(int count, int mask)
    {
        var probe = new DecomposeProbe { Mask = mask };
        for (int i = 0; i < count; i++) probe.Add((ulong)i + 1, ItemType.Sword, (Quality)(i % 7 + 1), 1);
        probe.Add(1001, ItemType.PetPiece, Quality.Blue, 7);
        probe.Add(1002, ItemType.TreasurePiece, Quality.Purple, 13);
        probe.Add(1003, ItemType.PetAbilityFood, Quality.Orange, 9);
        probe.Add(1004, ItemType.CommonEquipPiece, Quality.Gold, 6);
        foreach (var item in probe.Inventory.Where(row => row.Index < 1000)) {
            item.Locked = item.Index % 13 == 0;
            item.Worn = item.Index % 31 == 0;
            item.Better = item.Index % 17 == 0;
        }
        probe.Definitions[501] = new Info { ClassId = 501, ItemType = ItemType.PetPiece, Quality = Quality.Purple };
        probe.Definitions[502] = new Info { ClassId = 502, ItemType = ItemType.Sword, Quality = Quality.Blue };
        return probe;
    }
    void Add(ulong index, ItemType type, Quality quality, long count)
    {
        var info = new Info { ClassId = (int)index + 2000, ItemType = type, Quality = quality,
            Group = type == ItemType.Sword ? 1 : 3, RecycleReward = new Dictionary<int, long> { [501] = 2, [502] = 1 } };
        Definitions.Add(info.ClassId, info); Inventory.Add(new Item { Definition = info, Index = index, Amount = count });
    }
    public IDisposable SubscribeCondition(object condition, Action changed)
    { Conditions++; Trace.Add("subscribe:" + condition); return new Token(() => { Conditions--; Trace.Add("unsubscribe:" + condition); }); }
    public IHomeDecomposeItemComparer CreateComparer(IHomeDecomposePlayer player) { Trace.Add("comparer"); return this; }
    public long GetFinallyCanSplitCount(HomeDecomposeItemData item)
    { Trace.Add("count:" + item.ItemIndex); return item is Item data && data.Worn ? 0 : item.Count; }
    public bool CheckCanShow(HomeDecomposeItemData item, long count, out int errorCode)
    { errorCode = 0; Trace.Add("show:" + item.ItemIndex + ":" + count); return ((Item)item).Show; }
    public bool CheckTreasurePieceCountValid(IHomeDecomposePlayer player, Dictionary<ulong, long> items, out int groupCount, out int itemId)
    { Trace.Add("treasure-check"); groupCount = 3; itemId = 3002; return TreasureValid; }
    public IEnumerable<KeyValuePair<int, long>> GetPieceGroupSplitAward(IEnumerable<HomeDecomposeItemData> items)
    {
        Trace.Add("treasure-preview");
        return items.Where(item => item.Info.ItemType == ItemType.TreasurePiece)
            .Select(item => new KeyValuePair<int, long>(501, item.Count / 3 * 7));
    }
    public IHomeDecomposeItemInfo GetItemInfo(int id) => Definitions.TryGetValue(id, out var value) ? value : null;
    public string GetItemName(int id) => "name-" + id;
    public void Broadcast(string key, params object[] args) => Messages.Add(Format(key, args));
    public void Confirm(string key, Action confirmed) { Messages.Add("confirm:" + key); Confirmation = confirmed; }
    public void Decompose(Dictionary<ulong, long> items, Action succeeded)
    { Requests.Add(string.Join(",", items.Select(pair => pair.Key + "=" + pair.Value))); Replies.Enqueue(succeeded); }
    public void ReportInvalidIndex(ulong index) => Trace.Add("invalid:" + index);
    public int GetEquipPosition(ItemType type) => (int)type;
    public void PopupEquipmentCompare(int position, ulong index) => Trace.Add("compare:" + position + ":" + index);
    public GameObject InstantiateUi(GameObject prefab, Transform parent, bool worldPositionStays)
        => throw new InvalidOperationException("The controller oracle does not replace native preview resource validation.");
    public HomeDecomposeItemData GetItem(ulong index) => Inventory.FirstOrDefault(item => item.Index == index);
    public IReadOnlyCollection<HomeDecomposeItemData> FindItemsByType(IEnumerable<ItemType> types)
    { Trace.Add("find:" + string.Join(",", types.Select(type => (int)type))); return Inventory.Where(item => types.Contains(item.Info.ItemType)).Cast<HomeDecomposeItemData>().ToArray(); }
    public bool IsFunctionLimit(int quality) => (Mask & (1 << (quality - 1))) != 0;
    public bool IsEquipLocked(ulong index) => ((Item)GetItem(index)).Locked;
    public bool IsEquipWorn(ulong index) => ((Item)GetItem(index)).Worn;
    public bool IsBetterEquipItem(HomeDecomposeItemData item, IHomeDecomposeItemComparer comparer, out int position)
    { position = 200; return ((Item)item).Better; }
    public bool IsEquipItemCanEquiped(HomeDecomposeItemData item) => item.Info.ItemType == ItemType.Sword;
    public event Action<ulong, bool> OnEquipLockedUpdate { add { locks += value; Subscribers++; } remove { locks -= value; Subscribers--; } }
    public event Action<int, ulong, ulong> OnEquipUpdate { add { equipped += value; Subscribers++; } remove { equipped -= value; Subscribers--; } }
    public event Action<HomeDecomposeItemData, int> OnItemStatusChanged { add { status += value; Subscribers++; } remove { status -= value; Subscribers--; } }
    public void Lock(ulong index, bool value) { ((Item)GetItem(index)).Locked = value; locks?.Invoke(index, value); }
    public void Equip(ulong index) { ((Item)GetItem(index)).Worn = true; equipped?.Invoke(200, 0, index); }
    public void Status(ulong index) => status?.Invoke(GetItem(index), 0);
    public int DecomposeComparer(HomeDecomposeItemData left, HomeDecomposeItemData right) => right.Id.CompareTo(left.Id);
    public void ClearEquiptScoreCache() => Trace.Add("clear-score");
}
