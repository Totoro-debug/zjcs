using System;
using System.IO;
using System.Linq;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;

public static partial class HomeDelegateTaskRuntimeValidation
{
    static void CheckSavedParameters(OfflineMainlineProgressSession profile, ProfileSlotCatalog slots,
        OfflineHomeDelegateTaskData data)
    {
        const long count = 9007199254740993L;
        string inventory = Inventory(profile);
        Require(profile.ApplyInventoryTransaction("delegate-validation:parameters:" + Guid.NewGuid().ToString("N"), save => {
            var state = OfflineHomeDelegateTaskRefresh.Read(save.Tasks.DelegateStateJson, data);
            OfflineTaskParameters.Write(state.Tasks[0].AdditionParams, "Int64", count);
            OfflineTaskParameters.Write(state.Tasks[1].AdditionParams, "Int64", 1L);
            save.Tasks.DelegateStateJson = OfflineHomeDelegateTaskRefresh.Write(state, data);
        }).IsApplied, "Original named task parameters commit through the shared actual profile transaction");
        var cold = OfflineMainlineProgressSession.OpenCharacter(slots, "slot-1");
        var ledger = OfflineHomeDelegateTaskRefresh.Read(cold.Save.Tasks.DelegateStateJson, data);
        Func<OfflineHomeDelegateTaskRefresh.Instance, OfflineHomeDelegateTaskStatus> bind = task =>
            new OfflineHomeDelegateTaskStatus(data, task,
                id => cold.Save.Player.Inventory.Where(item => item.ItemId == id).Sum(item => item.Count), () => true, () => 4);
        Require(bind(ledger.Tasks[0]).Progress().current == count && bind(ledger.Tasks[1]).Progress().current == 1,
            "Actual Unity profile JSON and cold reload preserve separate exact 64-bit instance counters");
        string path = slots.GetProgressPath("slot-1");
        byte[] before = File.ReadAllBytes(path);
        string parameters = Newtonsoft.Json.JsonConvert.SerializeObject(ledger.Tasks.Select(task => task.AdditionParams));
        foreach (var task in ledger.Tasks) { bind(task).RemainingSubmissions(); bind(task).CanHandIn(); }
        Require(File.ReadAllBytes(path).SequenceEqual(before)
            && Newtonsoft.Json.JsonConvert.SerializeObject(ledger.Tasks.Select(task => task.AdditionParams)) == parameters,
            "Reading the native row model initializes no task parameter and writes no profile");
        Require(Inventory(cold) == inventory, "Persisting per-instance task counters grants or consumes no inventory");
    }
}
