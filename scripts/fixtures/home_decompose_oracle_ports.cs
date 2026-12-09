using System;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using Zjcs.Official.HomeDecomposeUI;
using Zjcs.Official.ProfessionUI;
using ItemType = Zjcs.Official.TreasurePanelData.ItemType;

namespace OriginalHomeDecompose
{
    // Parser/player/transport inputs only. The selected original controllers
    // retain their own selection, filtering, preview and callback algorithms.
    public static class Oracle { public static IHomeDecomposeViewServices Services; }
    public static class MeManager
    {
        public static IHomeDecomposePlayer MainPlayer => Oracle.Services.Player;
        public static readonly ConditionHandler ConditionHandler = new ConditionHandler();
        public static IHomeDecomposeItemComparer CreateComparer(IHomeDecomposePlayer player) => Oracle.Services.CreateComparer(player);
    }
    public sealed class ConditionHandler
    {
        public ConditionHandlerRegistration Subscribe(object condition, Action changed)
            => new ConditionHandlerRegistration(Oracle.Services.SubscribeCondition(condition, changed));
    }
    public sealed class ConditionHandlerRegistration : IDisposable
    {
        readonly IDisposable value;
        public ConditionHandlerRegistration(IDisposable value) { this.value = value; }
        public void Dispose() => value.Dispose();
    }
    public sealed class FunctionLimitInfo { public object Condition; }
    public sealed class LimitParser
    {
        public List<FunctionLimitInfo> GetInfoListByType(FunctionType type)
            => Oracle.Services.SplitFunctionConditions.Select(value => new FunctionLimitInfo { Condition = value }).ToList();
    }
    public sealed class ItemInfoParser
    {
        public IHomeDecomposeItemInfo Get(int id) => Oracle.Services.GetItemInfo(id);
    }
    public sealed class ParserSet
    {
        public readonly LimitParser FunctionLimitInfoParser = new LimitParser();
        public readonly ItemInfoParser ItemInfoParser = new ItemInfoParser();
        public readonly EquipTypeInfoParser EquipTypeInfoParser = new EquipTypeInfoParser();
    }
    public sealed class SplitSettings { public IReadOnlyCollection<ItemType> SplitItemTypes => Oracle.Services.SplitItemTypes; }
    public sealed class Settings
    {
        public IReadOnlyCollection<ItemType> EquipTypes => Oracle.Services.EquipTypes;
        public readonly SplitSettings SplitSetting = new SplitSettings();
    }
    public static class Parsers
    {
        public static readonly ParserSet Instance = new ParserSet();
        public static readonly Settings GameSettings = new Settings();
    }
    public static class PlayerExtension
    {
        public static bool IsFunctionLimit(this IHomeDecomposePlayer player, FunctionType type, int key)
            => player.IsFunctionLimit(key);
    }
    public sealed class PlayerItemSplitStrategyContext
    {
        public IHomeDecomposePlayer Player;
        public HomeDecomposeItemData ItemData;
        public long SplitCount;
    }
    public sealed class PlayerItemSplitStrategyBase
    {
        public long GetFinallyCanSplitCount(PlayerItemSplitStrategyContext context)
            => Oracle.Services.GetFinallyCanSplitCount(context.ItemData);
        public bool CheckCanShow(PlayerItemSplitStrategyContext context, out int errorCode)
            => Oracle.Services.CheckCanShow(context.ItemData, context.SplitCount, out errorCode);
    }
    public static class PlayerItemSplitStrategyUtil
    {
        public static PlayerItemSplitStrategyBase SelectSplitStrategy(PlayerItemSplitStrategyContext context)
            => new PlayerItemSplitStrategyBase();
    }
    public static class PlayerItemTreasurePieceGroupSplitUtil
    {
        public static bool CheckTreasurePieceCountVaild(IHomeDecomposePlayer player, Dictionary<ulong, long> items,
            out object ignored, out int groupCount, out int itemId)
        { ignored = null; return Oracle.Services.CheckTreasurePieceCountValid(player, items, out groupCount, out itemId); }
        public static IEnumerable<KeyValuePair<int, long>> GetPieceGroupSplitAward(IEnumerable<HomeDecomposeItemData> items)
            => Oracle.Services.GetPieceGroupSplitAward(items);
    }
    public sealed class PlayerItemSplitRequest { public Dictionary<ulong, long> ItemIndexDict; }
    public sealed class Reply
    {
        Action<object> complete;
        public Reply(PlayerItemSplitRequest request)
            => Oracle.Services.Decompose(request.ItemIndexDict, () => complete?.Invoke(null));
        public event Action<object> OnSuccess { add { complete += value; } remove { complete -= value; } }
    }
    public sealed class PlayerServiceProxyImpl
    {
        public Reply OperPlayerDecomposeSplit(PlayerItemSplitRequest request) => new Reply(request);
    }
    public static class ServiceProxyBase<T> where T : new() { public static readonly T Instance = new T(); }
    public sealed class ConfirmDialog { public void Init(string key, Action action) => Oracle.Services.Confirm(key, action); }
    public sealed class CharacterPanelEquipComparePanel
    {
        public void Init(int position, ulong index) => Oracle.Services.PopupEquipmentCompare(position, index);
    }
    public sealed class Windows
    {
        public void Popup(Action<ConfirmDialog> configure) => configure(new ConfirmDialog());
        public void Popup(Action<CharacterPanelEquipComparePanel> configure) => configure(new CharacterPanelEquipComparePanel());
    }
    public static class WindowManager { public static readonly Windows Instance = new Windows(); }
    public sealed class EquipTypeInfoParser { public int GetEquipPosByItemType(ItemType type) => Oracle.Services.GetEquipPosition(type); }
    public static class LanguageUtils
    {
        public static string GetEnumKey(object value) => value.GetType().Name + "." + value;
        public static string GetItemNameKey(int id) => "item_" + id + "_name";
    }
    public sealed class Language
    {
        public string GetText(string key) => key.StartsWith("item_", StringComparison.Ordinal)
            ? Oracle.Services.GetItemName(int.Parse(key.Split('_')[1])) : key;
        public string GetTextFormated(string key, params object[] args) => DecomposeProbe.Format(key, args);
    }
    public static class LanguageManager { public static readonly Language Instance = new Language(); }
    public sealed class Broadcast { public void SystemMsg(string text) => ((DecomposeProbe)Oracle.Services).Messages.Add(text); }
    public static class BroadcastManager { public static readonly Broadcast Instance = new Broadcast(); }
    public struct DisposableBag : IDisposable
    {
        public ProfessionResourceOperationBag Values;
        public void Dispose() => Values?.Dispose();
    }
    public static class Disposable
    {
        public static T AddTo<T>(T value, ref DisposableBag bag) where T : IDisposable
        { if (bag.Values == null) bag.Values = new ProfessionResourceOperationBag(); return bag.Values.Add(value); }
    }
    public static class ServiceProviderExtensions
    {
        public static T Instantiate<T>(IServiceProvider owner, T prefab, Transform parent, bool world) where T : Component
            => Oracle.Services.InstantiateUi(prefab.gameObject, parent, world).GetComponent<T>();
    }
}
