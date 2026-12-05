using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.Commerce;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeRebateEntries;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeFunctionMenuUI;
using Zjcs.Presentation.Commerce;

public static partial class HomeCurrencyWindowsNativeValidation
{
    internal static int EntryStateChecks;
    internal static bool EntryStateFinished;
    static partial void AdditionalResult(ref string message)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "rebate-entrystate-result.json"),
            new JObject { { "passed", EntryStateFinished }, { "checks", EntryStateChecks },
                { "scope", "Original personal conditions and real isolated cash orders, atomic claims, save failure and cold profile/session ownership. Entry widgets, production menu/billboard wiring and Player remain pending." } }.ToString());
        message = "REBATE_ENTRYSTATE_NATIVE_PASSED: " + EntryStateChecks;
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise) => exercise = ExerciseEntryState();
    void EntryRequire(bool value, string message)
    { Require(value, message); Debug.Log("REBATE_ENTRYSTATE_CHECK(" + (++HomeCurrencyWindowsNativeValidation.EntryStateChecks) + "): " + message); }

    IEnumerator ExerciseEntryState()
    {
        string saves = Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "entry-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        var profiles = new ProfileSlotCatalog(saves);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "返利入口";
        EntryRequire(creation.TryCreateCharacter(slot, draft, out string error), "Create an actual isolated character: " + error);
        EntryRequire(creation.TrySetInitialWeapon(slot, 200, out error), "Commit the real initial weapon: " + error);
        var session = OfflineMainlineProgressSession.OpenCharacter(profiles, slot);
        var commerceRoot = new GameObject("EntryStateCommerce");
        var runtime = commerceRoot.AddComponent<CommerceFeatureRuntime>(); runtime.PersistentRoot = saves; runtime.OpenProfile(slot, session);
        var originalSession = runtime.Session;
        var availability = new CommerceCashRebateAvailability(runtime);
        var rules = Resources.Load<OfficialCurrentHomeRuleAssetCatalog>("Home/OfficialCurrentHomeRuleAssetCatalog");
        using var conditions = new OfflineHomeHudConditions(session, rules, OfficialPartnerAssetCatalog.LoadDefault().Conditions,
            0, _ => false, () => false, () => false);
        session.Save.Player.Level = 9; session.Save.Player.UnlockedMapClassIds.Remove(11);
        var opened = new List<ActivityEntryType>();
        using var entries = new OfflineHomeRebateEntryState(conditions,
            () => runtime && runtime.IsOpen && runtime.OwnsProfile(session) && ReferenceEquals(originalSession, runtime.Session),
            () => availability.HasPending, opened.Add);
        int added = 0, removed = 0, changed = 0;
        entries.Opened += _ => added++; entries.Closed += _ => removed++; entries.Changed += () => changed++;
        EntryRequire(entries.Records.Count == 0 && !availability.HasPending, "Locked fresh profiles have no entry or pending award");
        var product = runtime.Catalog.Data.vouchers.OrderByDescending(value => runtime.Catalog.Data.moneyCosts.Single(cost => cost.id == value.moneyCostId).currencyCost).First();
        void Purchase() => EntryRequire(runtime.Purchase(runtime.Quote("voucher", product.id, 0), CommercePaymentMethod.CashConfirmation).Code == CommerceTransactionCode.Applied,
            "Commit an actual simulated cash voucher purchase");
        Purchase(); entries.Refresh();
        EntryRequire(availability.HasPending && entries.Records.Count == 0 && !entries.TryOpen(ActivityEntryType.PayRebate), "Cash entitlements cannot bypass original personal gates");
        EntryRequire(session.ApplyInventoryTransaction("entry-level-fixture", save => save.Player.Level = 10).Status == ProgressionResultStatus.Applied,
            "Persist the isolated level fixture through the actual profile transaction"); conditions.NotifyLevelUpdate();
        EntryRequire(entries.Records.Count == 0, "Level ten alone cannot bypass map eleven");
        EntryRequire(session.ApplyInventoryTransaction("entry-map-fixture", save => save.Player.UnlockedMapClassIds.Add(11)).Status == ProgressionResultStatus.Applied,
            "Persist the isolated map fixture through the actual profile transaction");
        conditions.NotifyMapDataAdd(); conditions.NotifyMapStatusUpdate(); conditions.NotifyWorldMapProgressUpdate();
        EntryRequire(entries.Records.Select(value => value.Type).SequenceEqual(new[] { ActivityEntryType.TopUpRebate, ActivityEntryType.PayRebate })
            && added == 2 && changed == 1, "Actual native condition notifications expose both original ordered entries once");
        var introduction = entries.Records[0]; var take = entries.Records[1];
        EntryRequire(introduction.HasBanner && !take.HasBanner && !introduction.HasRedDot && take.HasRedDot
            && entries.Records.All(value => value.Category == 0 && value.EndDateTime == null), "Original banner membership, category and pending red dot coexist with permanent local entries");
        EntryRequire(entries.TryOpen(ActivityEntryType.TopUpRebate) && entries.TryOpen(ActivityEntryType.PayRebate)
            && opened.SequenceEqual(new[] { ActivityEntryType.TopUpRebate, ActivityEntryType.PayRebate }), "Both available records dispatch their exact original page types");
        entries.Refresh();
        EntryRequire(added == 2 && removed == 0 && changed == 1 && ReferenceEquals(introduction, entries.Records[0]), "An unchanged refresh retains record identity and emits no duplicate events");
        string path = profiles.GetProgressPath(slot); string before = File.ReadAllText(path);
        using (var locked = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read)) {
            EntryRequire(runtime.ClaimCashRebate().Code == CommerceTransactionCode.PersistenceFailed, "A real locked save rejects the claim");
            entries.Refresh();
            EntryRequire(entries.CanOpen(ActivityEntryType.PayRebate) && File.ReadAllText(path) == before && removed == 0, "Failed persistence keeps the pending entry and durable claims intact");
        }
        EntryRequire(runtime.ClaimCashRebate().Code == CommerceTransactionCode.Applied, "Commit the actual first rebate difference"); entries.Refresh();
        EntryRequire(!availability.HasPending && entries.Records.Count == 1 && ReferenceEquals(introduction, entries.Records[0])
            && removed == 1 && !entries.TryOpen(ActivityEntryType.PayRebate), "A successful claim removes only the take entry and rejects stale clicks");
        while (runtime.CurrentCashRechargeValue < 3600) Purchase(); entries.Refresh();
        EntryRequire(entries.CanOpen(ActivityEntryType.PayRebate) && added == 3, "Later actual cash restores the pending entry");
        EntryRequire(runtime.ClaimCashRebate().Code == CommerceTransactionCode.Applied && session.InventoryCount(36000) == 1 && session.InventoryCount(36100) == 1,
            "The real threshold claim commits both original costume entitlements once"); entries.Refresh();
        long voucher = session.InventoryCount(16); Purchase(); entries.Refresh();
        EntryRequire(entries.CanOpen(ActivityEntryType.PayRebate) && runtime.ClaimCashRebate().Code == CommerceTransactionCode.Applied,
            "Further spending permits a new actual difference claim"); entries.Refresh();
        EntryRequire(session.InventoryCount(16) > voucher && session.InventoryCount(36000) == 1 && session.InventoryCount(36100) == 1
            && !availability.HasPending && entries.Records.Count == 1, "Subsequent differences do not duplicate either costume");
        before = File.ReadAllText(path);
        runtime.CloseProfile(); runtime.OpenProfile(slot, session); entries.Refresh();
        EntryRequire(entries.Records.Count == 0 && !entries.TryOpen(ActivityEntryType.TopUpRebate) && File.ReadAllText(path) == before,
            "A same-slot reopened commerce session invalidates the old owner without writing");
        entries.Dispose(); int afterDispose = changed; conditions.NotifyLevelUpdate(); conditions.NotifyMapDataAdd(); entries.Refresh();
        EntryRequire(changed == afterDispose && entries.Records.Count == 0, "Disposed entries deregister original condition callbacks");
        runtime.CloseProfile(); var cold = OfflineMainlineProgressSession.OpenCharacter(profiles, slot); runtime.OpenProfile(slot, cold);
        using var coldConditions = new OfflineHomeHudConditions(cold, rules, OfficialPartnerAssetCatalog.LoadDefault().Conditions, 0, _ => false, () => false, () => false);
        var coldSession = runtime.Session;
        using var coldEntries = new OfflineHomeRebateEntryState(coldConditions, () => runtime.IsOpen && ReferenceEquals(coldSession, runtime.Session), () => availability.HasPending, opened.Add);
        EntryRequire(cold.Save.Player.Level == 10 && cold.Save.Player.UnlockedMapClassIds.Contains(11) && coldEntries.Records.Count == 1
            && coldEntries.Records[0].Type == ActivityEntryType.TopUpRebate, "Cold save recovery restores personal gates and consumed claims with a permanent introduction");
        Purchase(); coldEntries.Refresh();
        EntryRequire(coldEntries.Records.Count == 2 && coldEntries.CanOpen(ActivityEntryType.PayRebate), "A cold profile exposes its later genuine cash difference");
        coldEntries.Dispose(); runtime.CloseProfile(); UnityEngine.Object.Destroy(commerceRoot); yield return null;
        HomeCurrencyWindowsNativeValidation.EntryStateFinished = true;
    }
}
