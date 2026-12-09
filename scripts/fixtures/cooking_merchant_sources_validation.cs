using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.CookingUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ItemSources;
using O = CookingSourceOriginal;

public static partial class CookingItemSourceValidation
{
    sealed class MerchantAgent : O.IItemSourceNationShopAgent
    {
        public IReadOnlyList<O.NationShopItemSourceData> Rows;
        public bool TryGetOrderedSources(int item, out IReadOnlyList<O.NationShopItemSourceData> rows) { rows = Rows; return rows != null && rows.Count > 0; }
    }
    sealed class MerchantBoundary : INationShopSourceTables, INationShopSourcePlayer, INationShopSourcePlayerShops
    {
        public long Count;
        public NationShopSourceGoods Good;
        public NationShopSourceRuntimeGoods Runtime;
        public HashSet<int> Accessible = new HashSet<int>();
        public IReadOnlyDictionary<int, NationShopSourceLevel> GetLevelInfos(int id) => id < 0 ? null
            : new SortedDictionary<int, NationShopSourceLevel> { [1] = new NationShopSourceLevel { ShopId = 1 } };
        public NationShopSourceShop GetShop(int id) => new NationShopSourceShop { FixedGoodsList = new List<int> { 17 } };
        public NationShopSourceGoods GetGoods(int id) => Good;
        public bool IsMapAccessible(int id) => Accessible.Contains(id);
        public INationShopSourcePlayerShops PlayerShop => this;
        public IReadOnlyDictionary<int, NationShopSourceRecord> ShopRecordManager => new Dictionary<int, NationShopSourceRecord> {
            [1] = new NationShopSourceRecord { BuyCounts = new Dictionary<int, long> { [17] = Count } }
        };
        public bool TryGetItemShopGoodsDataByShopId(int shop, int item, bool inventoryLimit, out NationShopSourceRuntimeGoods value) { value = Runtime; return value != null && (!inventoryLimit || value.Inventory > 0); }
        public long GetShopGoodsTotalBuyCount(NationShopSourceRuntimeGoods value) => Count;
        public bool IsShopGoodsSoldOut(NationShopSourceRuntimeGoods value) => NationShopSourceStock.IsSoldOut(this, value);
    }

    static void CheckMerchantSources(JObject input, OfflineCookingItemSources sources, string output, ref int total)
    {
        int checks = 0, frame = 10;
        void Check(bool value, string message) { checks++; if (!value) throw new InvalidOperationException(message); }
        // Compile the entire original source class, including the original
        // runtime-stock helper, against controlled parser/player/frame inputs.
        foreach (int cap in new[] { -1, 0, 1, 4 }) {
            var boundary = new MerchantBoundary();
            var nativeRows = new List<NationShopSourceData>();
            var scope = new NationShopSourceScope(boundary, cap, () => frame, _ => nativeRows);
            var originalRows = new List<O.NationShopItemSourceData>();
            for (int index = 0; index < 6; index++) {
                nativeRows.Add(new NationShopSourceData(8101, 11 + index, index + 1, 1, scope));
                originalRows.Add(new O.NationShopItemSourceData(11 + index, index + 1, 1, 8101, O.ItemSourceType.NationShop));
            }
            O.ItemSourceDataManager.Instance.Agent = new MerchantAgent { Rows = originalRows };
            O.Parsers.GameSettings.NationShopItemSourceMaxShowCount = cap;
            O.Parsers.Instance.ShopLevelGroupInfoParser.Rows = new[] { new O.ShopLevelGroupInfo { Id = 1, Level = 1, ShopId = 1 } };
            O.Parsers.Instance.ShopInfoParser.Rows = new Dictionary<int, O.ShopInfo> { [1] = new O.ShopInfo { FixedGoodsList = new List<int> { 17 } } };
            foreach (long inventory in new[] { -1L, 0L, 1L, 10L })
            foreach (long limit in new[] { -1L, 0L, 1L, 5L })
            foreach (long bought in new[] { 0L, 1L, 4L, 5L, 10L })
            foreach (int runtime in new[] { 0, 1, 2, 3 }) {
                frame++; O.Time.frameCount = frame;
                var original = new O.Player();
                boundary.Accessible.Clear();
                foreach (int id in new[] { 11, 13, 14, 15, 16 }) { boundary.Accessible.Add(id); original.Accessible.Add(id); }
                boundary.Count = bought;
                boundary.Good = new NationShopSourceGoods { Id = 17, ItemId = 8101, Inventory = inventory, TotalBuyCountLimit = limit };
                var good = new O.ShopGoodsInfo { Id = 17, ItemId = 8101, Inventory = inventory, TotalBuyCountLimit = limit };
                O.Parsers.Instance.ShopGoodsInfoParser.Rows = new Dictionary<int, O.ShopGoodsInfo> { [17] = good };
                original.PlayerShop.ShopRecordManager[1] = new O.PlayerShopRecord { BuyCounts = new Dictionary<int, long> { [17] = bought } };
                boundary.Runtime = runtime == 0 ? null : new NationShopSourceRuntimeGoods { Info = boundary.Good, GoodId = 17, ShopId = 1, Inventory = runtime - 2 };
                if (runtime != 0) original.PlayerShop.Runtime[(1, 8101)] = new O.PlayerShopGoodsDataWrap { Info = good, ShopId = 1, GoodId = 17, Inventory = runtime - 2 };
                for (int index = 0; index < nativeRows.Count; index++)
                    Check(nativeRows[index].IsHide(boundary) == originalRows[index].IsHide(original), "Original merchant stock, map order, cap and frame-cache boundary.");
                boundary.Count = 100;
                original.PlayerShop.ShopRecordManager[1].BuyCounts[17] = 100;
                for (int index = 0; index < nativeRows.Count; index++)
                    Check(nativeRows[index].IsHide(boundary) == originalRows[index].IsHide(original), "Original same-frame stock change retains the cached visible identities.");
            }
            Check(nativeRows[0].IsHide(null) == originalRows[0].IsHide(null), "Original missing-player source visibility.");
        }

        string saves = Path.Combine(output, "merchant-saves");
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "料理来源";
        Check(creation.TryCreateCharacter(slot, draft, out string error)
            && creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), "Create an actual isolated source role: " + error);
        var profiles = new ProfileSlotCatalog(saves); var role = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        var entry = sources.Catalog.ItemIds.SelectMany(id => sources.Catalog.GetSources(id)).First(row => row.Type == ItemSourceType.NationShop);
        var merchant = sources.GetMerchant(entry);
        int shopId = (int)input["Tables"]["shop_level_group"].Where(row => (int)row["Id"] == merchant.ShopLevelGroupId).OrderBy(row => (int)row["Level"]).First()["ShopId"];
        // The saved adapter reads metadata from its installed current resource.
        var goods = input["Tables"]["shop_goods"].ToDictionary(row => (int)row["Id"]);
        var shop = input["Tables"]["shop"].Single(row => (int)row["Id"] == shopId);
        int goodId = shop["FixedGoodsList"].Values<int>().First(id => (int)goods[id]["ItemId"] == entry.ItemId);
        long stock = (long)goods[goodId]["Inventory"];
        Check(role.ApplyInventoryTransaction("merchant-source:initial", save => save.World.Maps.RemoveAll(map => map.MapClassId == merchant.MapClassId)).IsApplied,
            "Prepare the isolated role before merchant-map activation.");
        var reader = new OfflineCookingMerchantSources(sources, profiles, slot, () => role?.Save,
            (_, __) => throw new Exception("Merchant map access does not query the map function gate."),
            method => throw new Exception("Unexpected map-source diagnostic: " + method), () => frame);
        string before = JsonUtility.ToJson(role.Save);
        Check(reader.IsHidden(entry), "A real role without the merchant map keeps its source hidden.");
        Check(before == JsonUtility.ToJson(role.Save), "Reading source state does not mutate the real profile.");
        var definition = JObject.Parse(Resources.Load<TextAsset>("Cooking/cooking-item-sources-current").text);
        var regionIds = definition["MerchantMapSources"]["Regions"].Where(row => (int)row["ClassId"] == merchant.MapClassId).Select(row => (int)row["Region"]).ToArray();
        Check(role.InitializeMap(merchant.MapClassId, regionIds).IsApplied, "Save actual merchant-map accessibility with complete original regions.");
        frame++;
        Check(!reader.IsHidden(entry), "The actual saved map makes an unpurchased merchant source visible.");
        before = JsonUtility.ToJson(role.Save);
        var absent = OfflineCommerceSession.ReadSavedState(profiles, slot, role.Save.Player);
        Check(before == JsonUtility.ToJson(role.Save) && string.IsNullOrEmpty(role.Save.Player.CommerceStateJson), "Read-only commerce initialization never creates an embedded ledger.");
        var commerce = OfflineCommerceSession.Open(profiles, slot, DateTime.Now, role);
        Check(commerce.UpdateState(state => state.Bought.Add(new CommerceCounter { Key = "nation-shop-good:" + goodId, Count = stock })), "Commit the isolated role's actual saved stock-record setup.");
        Check(!reader.IsHidden(entry), "Original source visibility keeps its same-frame cache after a committed stock change.");
        frame++; before = JsonUtility.ToJson(role.Save);
        Check(reader.IsHidden(entry) && before == JsonUtility.ToJson(role.Save), "Next frame reads the committed exhausted stock without modifying inventory or the ledger.");
        role = OfflineMainlineProgressSession.OpenCharacter(profiles, slot); frame++;
        Check(reader.IsHidden(entry), "Independent cold profile restore retains exhausted merchant stock.");
        var live = new MerchantBoundary { Count = 3 };
        var generated = new OfflineCookingMerchantSources(sources, profiles, slot, () => role?.Save,
            (_, __) => throw new Exception("Unexpected live-stock map gate."), _ => throw new Exception("Unexpected map diagnostic."), () => frame, live);
        Check(generated.GetShopGoodsTotalBuyCount(new NationShopSourceRuntimeGoods { GoodId = goodId, ShopId = shopId }) == 3
            && generated.ShopRecordManager[1].BuyCounts[17] == 3, "An actual generated-goods owner retains authority over its live purchase records.");
        var activeRole = role; role = null;
        Check(reader.IsHidden(entry), "The role-owned source adapter hides rows after the player becomes unavailable.");
        role = activeRole;
        string legacySlot = creation.CreateSlot(); var legacyDraft = creation.OpenDraft(legacySlot); legacyDraft.name = "旧账本";
        Check(creation.TryCreateCharacter(legacySlot, legacyDraft, out error)
            && creation.TrySetInitialWeapon(legacySlot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), "Create a separate actual legacy-ledger role.");
        var legacyProfiles = new ProfileSlotCatalog(saves);
        var legacyRole = OfflineMainlineProgressSession.OpenCharacter(legacyProfiles, legacySlot);
        string legacyPath = legacyProfiles.GetCommercePath(legacySlot);
        var legacy = new OfflineCommerceSave(); legacy.State.Bought.Add(new CommerceCounter { Key = "nation-shop-good:" + goodId, Count = stock });
        string legacyJson = JsonUtility.ToJson(legacy); File.WriteAllText(legacyPath, legacyJson);
        before = JsonUtility.ToJson(legacyRole.Save);
        var restoredLedger = OfflineCommerceSession.ReadSavedState(legacyProfiles, legacySlot, legacyRole.Save.Player);
        Check(OfflineNationShopService.ReadPurchasedCount(restoredLedger, goodId) == stock
            && before == JsonUtility.ToJson(legacyRole.Save) && File.ReadAllText(legacyPath) == legacyJson,
            "The shared read-only ledger reader preserves legacy stock and leaves both files untouched.");
        restoredLedger.Bought.Clear();
        Check(OfflineNationShopService.ReadPurchasedCount(OfflineCommerceSession.ReadSavedState(legacyProfiles, legacySlot, legacyRole.Save.Player), goodId) == stock,
            "Mutating a detached query snapshot cannot change durable stock.");
        File.WriteAllText(legacyPath, "{\"Version\":99}");
        bool invalid = false;
        try { OfflineCommerceSession.ReadSavedState(legacyProfiles, legacySlot, legacyRole.Save.Player); }
        catch (InvalidDataException) { invalid = true; }
        Check(invalid && File.ReadAllText(legacyPath) == "{\"Version\":99}", "Invalid legacy stock fails without replacing the existing ledger.");
        total += checks;
    }
}
