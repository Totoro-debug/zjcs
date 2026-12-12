using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.ItemMerge;

[InitializeOnLoad]
public static class ItemMergeSharedValidation
{
    private const string Active = "Zjcs.ItemMergeShared.Active";
    private static int checks;
    private static double readyAt;
    static ItemMergeSharedValidation() { EditorApplication.update += Update; }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_ITEM_MERGE_PROJECT");
        if (string.IsNullOrEmpty(project) || Path.GetFullPath(Application.dataPath) != Path.Combine(Path.GetFullPath(project), "Assets"))
            throw new InvalidOperationException("Use the explicit isolated source project.");
        readyAt = EditorApplication.timeSinceStartup + 12;
        SessionState.SetBool(Active, true);
    }
    private static void Update()
    {
        if (!SessionState.GetBool(Active, false) || EditorApplication.timeSinceStartup < readyAt) return;
        SessionState.SetBool(Active, false);
        string work = Environment.GetEnvironmentVariable("ZJCS_ITEM_MERGE_OUTPUT");
        try {
            Check(work);
            File.WriteAllText(Path.Combine(work, "result.json"), "{\"success\":true,\"checks\":" + checks + ",\"recipes\":38}");
            Debug.Log("ITEM_MERGE_SHARED_PASSED: " + checks);
            EditorApplication.Exit(0);
        }
        catch (Exception error) {
            File.WriteAllText(Path.Combine(work, "result.json"), JsonUtility.ToJson(new Failure { error = error.ToString(), checks = checks }));
            Debug.LogException(error); EditorApplication.Exit(1);
        }
    }
    [Serializable] private sealed class Failure { public bool success; public string error; public int checks; }
    private static void Require(bool value, string detail) { checks++; if (!value) throw new InvalidOperationException(detail); }
    private static void Check(string work)
    {
        CheckAwardRouting();
        var data = JsonUtility.FromJson<ItemMergeData>(Resources.Load<TextAsset>("ItemMerge/item-merge-rules").text);
        Require(data.Recipes.Length == 38 && data.Recipes.All(row => row.Count == 1 && row.LevelFactorId == 0),
            "Cover all verified original direct recipes and their actual unit outputs.");
        string root = Path.Combine(work, "isolated-saves");
        var creation = CharacterCreationOfflineService.OpenDefault(root);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "材料合成";
        Require(creation.TryCreateCharacter(slot, draft, out string error)
            && creation.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error), "Create isolated actual role: " + error);
        var profiles = new ProfileSlotCatalog(root);
        var profile = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        var catalog = OfflineItemMergeCatalog.LoadDefault();
        var recipes = catalog.CreateRecipes();
        Require(recipes.Length == data.Recipes.Length && recipes.Select(row => row.ProductId).SequenceEqual(data.Recipes.Select(row => row.ProductId)),
            "Native target selection shares the complete original recipe order.");
        int originalProduct = recipes[0].ProductId;
        recipes[0].ProductId = -1;
        Require(catalog.CreateRecipes()[0].ProductId == originalProduct,
            "A native window cannot mutate the shared recipe catalog through its recipe view.");
        if (Environment.GetEnvironmentVariable("ZJCS_ITEM_MERGE_NATIVE") == "1") { CheckNativeAssets(catalog); CheckLiveInventory(profile, profiles, slot); }
        bool blocked = false; int qualifications = 0;
        var merge = new OfflineItemMergeService(profile, catalog, (save, itemId) => { qualifications++; return blocked; });
        long now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        foreach (var row in data.Recipes) {
            int id = row.ProductId;
            var fees = merge.Rules.GetMaterials(id, 4);
            Require(profile.ApplyInventoryTransaction("seed:" + id, save => {
                save.Player.Inventory.RemoveAll(item => item.ItemId == id || fees.ContainsKey(item.ItemId));
                foreach (var fee in fees)
                    if (!OfflineInventoryOperations.Grant(save.Player, fee.Key, fee.Value, now).IsApplied)
                        throw new InvalidOperationException("Cannot fund original recipe: " + id);
            }).IsApplied, "Fund the exact actual direct recipe: " + id);
            string before = JsonUtility.ToJson(profile.Save);
            blocked = true;
            Require(merge.Merge(id, 2, now, "locked:" + id).Code == ItemMergeResultCode.Locked
                && JsonUtility.ToJson(profile.Save) == before, "Locked recipe writes neither costs nor products: " + id);
            blocked = false;
            Require(merge.Merge(id, 5, now, "short:" + id).Code == ItemMergeResultCode.NotReady
                && JsonUtility.ToJson(profile.Save) == before, "Insufficient direct materials do not auto-merge or write state: " + id);
            qualifications = 0;
            Require(merge.Merge(id, 3, now, "merge:" + id).IsApplied, "Commit actual recipe atomically: " + id);
            Require(qualifications == 2, "Recheck qualification against the exact candidate transaction: " + id);
            Require(profile.InventoryCount(id) == 3, "Grant the original requested output quantity: " + id);
            foreach (var fee in merge.Rules.GetMaterials(id, 3))
                Require(profile.InventoryCount(fee.Key) == fees[fee.Key] - fee.Value, "Debit exact original material quantity: " + id + "/" + fee.Key);
            var cold = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
            Require(JsonUtility.ToJson(cold.Save) == JsonUtility.ToJson(profile.Save), "Cold role reload preserves costs, products, counters and receipt: " + id);
            before = JsonUtility.ToJson(profile.Save); qualifications = 0; blocked = true;
            Require(merge.Merge(id, 3, now, "merge:" + id).Code == ItemMergeResultCode.Unchanged
                && qualifications == 0 && JsonUtility.ToJson(profile.Save) == before, "Replayed committed request is inert even after qualification changes: " + id);
            blocked = false;
        }
        int product = data.Recipes.First().ProductId;
        string saved = JsonUtility.ToJson(profile.Save);
        foreach (long amount in new[] { 0L, -1L, long.MaxValue })
            Require(!merge.Merge(product, amount, now, "invalid:" + amount).IsApplied && JsonUtility.ToJson(profile.Save) == saved,
                "Invalid or overflowing requested amounts preserve the complete actual save: " + amount);
        Require(merge.Merge(product, 1, now, " ").Code == ItemMergeResultCode.InvalidArgument, "Reject empty operation identity.");
        Require(merge.Merge(product, 1, -1, "negative-clock").Code == ItemMergeResultCode.InvalidArgument, "Reject invalid inventory clock.");
        Require(merge.Merge(-1, 1, now, "unknown").Code == ItemMergeResultCode.InvalidArgument, "Reject unknown recipe identity.");
        long maximum = data.MaxMergeAmountAtATime;
        Require(maximum > 0 && maximum < long.MaxValue, "Use the actual original per-request maximum with a representable next unit.");
        var boundaryFees = merge.Rules.GetMaterials(product, maximum + 1);
        Require(profile.ApplyInventoryTransaction("boundary-seed", save => {
            save.Player.Inventory.RemoveAll(item => item.ItemId == product || boundaryFees.ContainsKey(item.ItemId));
            foreach (var fee in boundaryFees)
                if (!OfflineInventoryOperations.Grant(save.Player, fee.Key, fee.Value, now).IsApplied) throw new InvalidOperationException("Boundary funding failed.");
        }).IsApplied, "Fund above the original maximum without changing that maximum.");
        saved = JsonUtility.ToJson(profile.Save);
        Require(merge.Merge(product, maximum + 1, now, "above-max").Code == ItemMergeResultCode.NotReady
            && JsonUtility.ToJson(profile.Save) == saved, "Original maximum rejects an otherwise fully funded request.");
        Require(merge.Merge(product, maximum, now, "at-max").IsApplied && profile.InventoryCount(product) == maximum,
            "Exactly the original maximum commits and restores its actual output quantity.");
        Require(profile.ApplyInventoryTransaction("rollback-seed", save => {
            save.Player.Inventory.RemoveAll(item => item.ItemId == product || boundaryFees.ContainsKey(item.ItemId));
            save.Player.Inventory.Add(new OfflineItemStack { ItemId = product, Count = long.MaxValue });
            foreach (var fee in merge.Rules.GetMaterials(product))
                if (!OfflineInventoryOperations.Grant(save.Player, fee.Key, fee.Value, now).IsApplied) throw new InvalidOperationException("Rollback funding failed.");
        }).IsApplied, "Prepare a product overflow after valid material debits.");
        saved = JsonUtility.ToJson(profile.Save);
        Require(merge.Merge(product, 1, now, "rollback").Code == ItemMergeResultCode.SaveRejected
            && JsonUtility.ToJson(profile.Save) == saved, "Failed product grant rolls back preceding material debits and counters.");
        Require(JsonUtility.ToJson(OfflineMainlineProgressSession.OpenCharacter(profiles, slot).Save) == saved,
            "Cold disk reload confirms no partial debit or failed-request receipt escaped rollback.");
        Require(typeof(Zjcs.Official.ItemMergeUI.MergeDetailPanel).GetMethod("Init") != null
            && typeof(Zjcs.Official.ItemMergeUI.ComposeTargetDialog).GetMethod("GuideToSelectItem") != null,
            "Complete original native merge controllers compile with the shared quantity, icon and loop-scroll controls.");
    }
    private static void CheckLiveInventory(OfflineMainlineProgressSession profile, ProfileSlotCatalog profiles, string slot)
    {
        var assets = Zjcs.Offline.ItemMergeUI.OfflineItemMergeAssets.LoadDefault();
        int first = assets.Data.Items[0].ClassId, second = assets.Data.Items[1].ClassId;
        using var live = new Zjcs.Offline.ProfessionUI.OfflineNativeInventoryView(profile, assets.Item,
            () => assets.Data.Items.Select(item => item.ClassId), id => id == first, location => Equals(location, "native-map"));
        var wrapper = live.GetItemData(first);
        Require(ReferenceEquals(wrapper, live.GetItemData(first)) && ReferenceEquals(wrapper.Info, assets.Item(first))
            && (int)wrapper.GetQuality() == assets.Item(first).Quality && wrapper.CanExpire()
            && live.CanGetItemFromMapLocation("native-map") && !live.CanGetItemFromMapLocation("unavailable"),
            "Shared native wrappers retain actual item metadata and owner-specific expiry/map qualification.");
        var notices = new System.Collections.Generic.List<int>();
        long previous = wrapper.Count;
        object source = new object();
        live.OnItemCountUpdate += (item, before, origin) => {
            notices.Add(item.Id);
            Require(item.Count == profile.InventoryCount(item.Id) && before != item.Count,
                "Every notification observes committed inventory with its previous count.");
            if (ReferenceEquals(origin, source) && item.Id == first) Require(before == previous, "The first commit retains its previous count.");
        };
        string unchanged = JsonUtility.ToJson(profile.Save);
        live.Synchronize(); live.PublishCounts(new[] { first, first }, source);
        Require(notices.Count == 0 && unchanged == JsonUtility.ToJson(profile.Save), "Read-only synchronization emits no phantom change and never writes role state.");
        Require(profile.ApplyInventoryTransaction("native-inventory:local", save => {
            foreach (int id in new[] { first, second })
                if (!OfflineInventoryOperations.Grant(save.Player, id, 2, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                    throw new InvalidOperationException("Cannot fund shared native inventory.");
        }).IsApplied, "Commit through the actual owning profile.");
        live.PublishCounts(new[] { second, first, second }, source);
        Require(notices.SequenceEqual(new[] { second, first }) && wrapper.Count == previous + 2,
            "Shared notifications preserve original transaction order, deduplicate IDs and keep existing wrappers live.");
        notices.Clear();
        var other = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        Require(other.ApplyInventoryTransaction("native-inventory:external", save => {
            if (!OfflineInventoryOperations.Grant(save.Player, first, 3, DateTimeOffset.UtcNow.ToUnixTimeSeconds()).IsApplied)
                throw new InvalidOperationException("Cannot commit external role inventory.");
        }).IsApplied, "Commit an external owner update to the same isolated role.");
        live.Synchronize();
        Require(notices.SequenceEqual(new[] { first }) && wrapper.Count == previous + 5,
            "Save reload propagates an external commit into an already-bound native item wrapper.");
        unchanged = JsonUtility.ToJson(OfflineMainlineProgressSession.OpenCharacter(profiles, slot).Save);
        live.Dispose(); notices.Clear(); live.PublishCounts(new[] { first }, source); live.Synchronize();
        Require(notices.Count == 0 && unchanged == JsonUtility.ToJson(OfflineMainlineProgressSession.OpenCharacter(profiles, slot).Save),
            "Closing the native owner releases callbacks without touching the saved inventory.");
    }
    private static void CheckNativeAssets(OfflineItemMergeCatalog catalog)
    {
        var assets = Zjcs.Offline.ItemMergeUI.OfflineItemMergeAssets.LoadDefault();
        Require(!string.IsNullOrEmpty(assets.Data.Manifest), "Native resources use the pinned official source.");
        Require(assets.Panel.GetComponent<Zjcs.Official.ItemMergeUI.MergePanel>()
            && assets.TargetDialog.GetComponent<Zjcs.Official.ItemMergeUI.ComposeTargetDialog>(),
            "Unity imports both original native roots with their actual controllers.");
        Require(assets.AttachmentConfig && assets.AttachmentConfig.Templates.Select(row => (int)row.Type).OrderBy(value => value).SequenceEqual(new[] { 2, 8, 11, 13 }),
            "The native page binds every consumed original selection, red-dot, limit and common icon hint attachment.");
        var attachmentImages = new Zjcs.Offline.ProfessionUI.OfflineProfessionImageResourceLoader(assets.Images);
        foreach (var attachment in assets.AttachmentConfig.Templates) {
            using var operation = attachmentImages.LoadAssetByGuid<GameObject>(attachment.GuidProxy.AssetGuid);
            Require(operation.Result && operation.Result.GetComponent<Zjcs.Official.ProfessionUI.ItemIconAttachmentCell>(),
                "The actual attachment GUID loads its native cell after Unity import: " + attachment.Type);
        }
        var ids = catalog.CreateRecipes().Select(row => row.ProductId).ToHashSet();
        foreach (var recipe in catalog.CreateRecipes())
            ids.UnionWith(catalog.CreateRules().GetMaterials(recipe.ProductId).Keys);
        Require(ids.SetEquals(assets.Data.Items.Select(item => item.ClassId)), "Every original product and direct material has a view definition.");
        foreach (int id in ids) {
            var item = assets.Item(id);
            Require(assets.IconPrefab(id).GetComponent<Zjcs.Official.ProfessionUI.ItemIcon>(), "Actual original icon controller imports: " + id);
            Require(assets.Texts.ContainsKey(item.NameKey), "Original item name is present: " + id);
            Require(item.GetFakeIcon() is Zjcs.Official.ItemMergeUI.RightSubstringArg ending && ending.Count == 4,
                "Retain the original four-character item-name fallback: " + id);
            Require(string.IsNullOrEmpty(item.RawIcon) || assets.Images.Entries.Any(entry => entry.Path == "Assets/Image/" + item.RawIcon && entry.Asset is Sprite),
                "Original item sprite survives Unity import: " + id);
            var image = assets.Images.Entries.Single(entry => entry.Path == "Assets/Image/" + item.RawIcon);
            Require(AssetDatabase.GetAssetPath(image.Asset).StartsWith("Assets/Game/Resources/ItemMerge/Native/", StringComparison.Ordinal),
                "Imported merge sprite resolves to this verified closure rather than another asset with the same old GUID: " + id);
        }
        var comparer = new Zjcs.Official.ItemMergeUI.ItemMergeViewComparer(
            item => (Zjcs.Official.TreasurePanelData.ItemType)assets.Item(item.ClassId).ItemType,
            item => assets.Item(item.ClassId).Rank, assets.Data.PlayerExpItemId);
        var all = assets.Data.Items;
        foreach (var x in all) foreach (var y in all) {
            int expected = y.ItemType.CompareTo(x.ItemType);
            if (expected == 0) expected = y.Quality.CompareTo(x.Quality);
            if (expected == 0) expected = y.ClassId.CompareTo(x.ClassId);
            Require(Math.Sign(comparer.DefaultComparer(x, y)) == Math.Sign(expected),
                "Original default priority sorts all actual material/product pairs: " + x.ClassId + "/" + y.ClassId);
        }
    }
    private static void CheckAwardRouting()
    {
        var calls = new System.Collections.Generic.List<int>();
        var routing = new Zjcs.Official.ProfessionUI.ProfessionAwardManager<int>(_ => throw new InvalidOperationException("Presentation cannot grant inventory."), id => id);
        routing.ShowAward(7);
        Require(routing.GetPlayerAwardMsgListByMatch(_ => true).SequenceEqual(new[] { 7 }), "Unhandled source rewards retain their original history.");
        Func<int, bool> history = id => { calls.Add(id); return true; };
        routing.RegisterHandler(history);
        Require(calls.SequenceEqual(new[] { 7 }) && routing.GetPlayerAwardMsgListByMatch(_ => true).Count == 0,
            "Registering a handler immediately drains matching historical rewards without re-granting them.");
        routing.RemoveHandler(history); calls.Clear();
        Func<int, bool> low = id => { calls.Add(-id); return true; };
        Func<int, bool> high = id => { calls.Add(id); return true; };
        routing.RegisterHandler(low, Zjcs.Official.ProfessionUI.ProfessionAwardManager<int>.AwardHandlerPriority.Low);
        routing.RegisterHandler(high, Zjcs.Official.ProfessionUI.ProfessionAwardManager<int>.AwardHandlerPriority.High);
        routing.ShowAward(9);
        Require(calls.SequenceEqual(new[] { 9 }), "Original descending priority stops presentation at the first consuming handler.");
        routing.RemoveHandler(low); routing.RemoveHandler(high); calls.Clear();
        Func<int, bool> repeated = id => { calls.Add(id); return false; };
        routing.RegisterHandler(repeated); routing.RegisterHandler(repeated); routing.ShowAward(12);
        Require(calls.SequenceEqual(new[] { 12, 12 }), "Presentation handler registration preserves original duplicate registrations.");
        routing.RemoveHandler(repeated); calls.Clear(); routing.ShowAward(13);
        Require(calls.SequenceEqual(new[] { 13 }), "Removal removes one original handler occurrence.");
        routing.RemoveHandler(repeated);
        var selected = new System.Collections.Generic.List<int> { 99 };
        routing.HandlePlayerAwardMsgListByType(12, ref selected);
        Require(selected.SequenceEqual(new[] { 12 }) && routing.GetPlayerAwardMsgListByMatch(_ => true).SequenceEqual(new[] { 13 }),
            "Source extraction clears its destination and removes only matching queued packets.");
        var order = new System.Collections.Generic.List<string>();
        var sync = new Zjcs.Official.ProfessionUI.ProfessionAwardManager<int>(id => order.Add("sync:" + id), id => id);
        sync.RegisterHandler(id => { order.Add("show:" + id); return true; });
        Func<int, bool> allow = id => { order.Add("allow:" + id); return true; };
        Func<int, bool> veto = id => { order.Add("veto:" + id); return false; };
        sync.RegisterSyncAwardDataHandler(allow); sync.RegisterSyncAwardDataHandler(allow);
        sync.RegisterSyncAwardDataHandler(veto, Zjcs.Official.ProfessionUI.ProfessionAwardManager<int>.AwardHandlerPriority.Highest);
        sync.Award(14);
        Require(order.SequenceEqual(new[] { "veto:14", "show:14" }), "Original synchronization veto keeps presentation and skips lower sync handlers and inventory mutation.");
        sync.RemoveSyncAwardDataHandler(veto); order.Clear(); sync.Award(15);
        Require(order.SequenceEqual(new[] { "allow:15", "sync:15", "show:15" }), "Original sync registration deduplicates and synchronizes data before showing its reward.");
        var nested = new Zjcs.Official.ProfessionUI.ProfessionAwardManager<int>(_ => { }, id => id);
        nested.ShowAward(1); nested.ShowAward(2); bool added = false;
        nested.RegisterHandler(id => {
            if (!added) { added = true; nested.RegisterHandler(other => other == 2); }
            return id == 1;
        });
        Require(nested.GetPlayerAwardMsgListByMatch(_ => true).Count == 0,
            "Original recursive history handling tolerates another registration consuming queued packets during its callback.");
    }
}
