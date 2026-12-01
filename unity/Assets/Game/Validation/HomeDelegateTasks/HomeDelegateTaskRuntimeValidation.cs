using System;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;

public static partial class HomeDelegateTaskRuntimeValidation
{
    static int checks;
    static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); checks++; }

    public static void Run()
    {
        int exit = 1;
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        try {
            var marker = JObject.Parse(File.ReadAllText(Path.Combine(work, ".zjcs-validation.json")));
            string repository = Path.GetFullPath((string)marker["repository"]);
            Require((int)marker["format"] == 1 && work.StartsWith(Path.Combine(repository, "output", "validation")
                    + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase), "Require an owned validation directory");
            string project = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_DELEGATE_PROJECT"));
            Require(Path.GetFullPath(Application.dataPath) == Path.Combine(project, "Assets")
                && project.StartsWith(Path.Combine(repository, "output", "validation") + Path.DirectorySeparatorChar,
                    StringComparison.OrdinalIgnoreCase), "Require the isolated validation project");
            AudioListener.volume = 0;
            Check(Path.Combine(work, "isolated-saves"));
            File.WriteAllText(Path.Combine(work, "delegate-result.json"), new JObject {
                ["passed"] = true, ["checks"] = checks, ["scope"] = "Delegate profile transactions, original qualification owners and native per-instance model/events; detached eligibility and service dispatch probes; no native prefab or building acceptance"
            }.ToString());
            Debug.Log("HOME_DELEGATE_PROFILE_TRANSACTIONS_PASSED " + checks);
            exit = 0;
        }
        catch (Exception error) {
            File.WriteAllText(Path.Combine(work, "delegate-result.json"), new JObject {
                ["passed"] = false, ["checks"] = checks, ["error"] = error.ToString()
            }.ToString());
            Debug.LogException(error);
        }
        finally { EditorApplication.Exit(exit); }
    }

    static void Check(string root)
    {
        var slots = new ProfileSlotCatalog(root);
        Require(slots.Contains("slot-1"), "The launcher copied an actual isolated character fixture");
        var profile = OfflineMainlineProgressSession.OpenCharacter(slots, "slot-1");
        var data = OfflineHomeDelegateTaskData.Load(Resources.Load<TextAsset>("Home/home-delegate-task-data").text);
        CheckWorld(profile, Resources.Load<TextAsset>("Home/home-delegate-task-data").text);
        CheckRewardPreviews(data);
        CheckMaterials(profile, Resources.Load<TextAsset>("Home/home-delegate-task-data").text,
            Resources.Load<TextAsset>("Home/home-delegate-task-sources").text);
        Require(string.IsNullOrEmpty(profile.Save.Tasks.DelegateStateJson), "Select a fixture before its first delegate refresh");
        DateTime now = new DateTime(2026, 12, 1, 6, 0, 0, DateTimeKind.Local);
        bool unlocked = false, broken = false;
        int seeds = 0, notifications = 0;
        bool durableNotifications = true;
        Func<OfflineMainlineSave, OfflineHomeDelegateTaskConditionContext> context = _ => broken ? null : new OfflineHomeDelegateTaskConditionContext {
            Level = () => int.MaxValue, ItemCount = __ => long.MaxValue, NpcFriendshipLevel = __ => int.MaxValue,
            RegionActive = (__, ___) => true, CanGetItem = __ => true, CanFightMonster = __ => true
        };
        var session = new OfflineHomeDelegateTaskSession(profile, data, _ => unlocked, context, () => { seeds++; return 7391; });
        string path = slots.GetProgressPath("slot-1");
        byte[] before = File.ReadAllBytes(path);
        Require(session.Read().Tasks.Count == 0 && File.ReadAllBytes(path).SequenceEqual(before),
            "Reading a legacy profile with no ledger generates no tasks or save write");
        Require(session.Refresh(now).Status == ProgressionResultStatus.NotReady && seeds == 0
            && File.ReadAllBytes(path).SequenceEqual(before), "A locked delegate function performs no mutation or random draw");
        unlocked = true; broken = true;
        Require(session.Refresh(now).Status == ProgressionResultStatus.InvalidState
            && seeds == 0 && File.ReadAllBytes(path).SequenceEqual(before), "Unbound acquisition owners cannot create a partial ledger");
        broken = false;
        using (OfflinePlayerSessionNotifications.Subscribe(slots, "slot-1", () => {
            notifications++;
            durableNotifications = false;
            durableNotifications = OfflineMainlineProgressSession.OpenCharacter(slots, "slot-1").Save.Tasks.DelegateStateJson.Length > 0;
        })) {
            string inventory = Inventory(profile);
            Require(session.Refresh(now).IsApplied && seeds == 1 && notifications == 1 && durableNotifications,
                "A real profile commit publishes the initial refresh exactly once");
            var initial = session.Read();
            Require(initial.Tasks.Count == 10 && Inventory(profile) == inventory,
                "Task creation saves instances and randomness without granting inventory");
            var coldProfile = OfflineMainlineProgressSession.OpenCharacter(slots, "slot-1");
            var cold = new OfflineHomeDelegateTaskSession(coldProfile, data, _ => true, context);
            Require(OfflineHomeDelegateTaskRefresh.Write(cold.Read(), data) == OfflineHomeDelegateTaskRefresh.Write(initial, data),
                "A separate profile session restores exact task identities and random state");
            before = File.ReadAllBytes(path);
            Require(cold.Refresh(now.AddHours(1)).Status == ProgressionResultStatus.Unchanged
                && File.ReadAllBytes(path).SequenceEqual(before) && notifications == 1,
                "Repeated opening causes no extra commit or notification");
            Require(cold.Refresh(now.AddDays(-1)).Status == ProgressionResultStatus.Unchanged
                && File.ReadAllBytes(path).SequenceEqual(before), "Clock rollback cannot refresh an older day in the profile");
            Require(coldProfile.ApplyInventoryTransaction("delegate-validation:other:" + Guid.NewGuid().ToString("N"), save => {
                var item = save.Player.Inventory.First(stack => stack.Count > 0); item.Count = checked(item.Count + 7);
            }).IsApplied, "An independent feature commits its own inventory change");
            profile.Reload(); inventory = Inventory(profile);
            int beforeRefreshNotifications = notifications;
            Require(session.Refresh(now.AddDays(1)).IsApplied && notifications == beforeRefreshNotifications + 1
                && Inventory(profile) == inventory, "Refreshing a stale task owner preserves another session's latest inventory");
            var replaced = session.Read();
            Require(replaced.Tasks.Count == 10 && replaced.Tasks.All(task => initial.Tasks.All(old => old.TaskId != task.TaskId)),
                "A cold-readable daily transaction replaces all old instances");
            before = File.ReadAllBytes(path);
            string ledgerBefore = profile.Save.Tasks.DelegateStateJson;
            beforeRefreshNotifications = notifications;
            string temporary = path + ".tmp";
            Require(!File.Exists(temporary), "The failure probe owns a fresh save temporary path");
            bool failed = false;
            try {
                using (var blocker = new FileStream(temporary, FileMode.CreateNew, FileAccess.Write, FileShare.None)) {
                    try { session.Refresh(now.AddDays(2)); }
                    catch (IOException) { failed = true; }
                }
            }
            finally { if (File.Exists(temporary)) File.Delete(temporary); }
            Require(failed && File.ReadAllBytes(path).SequenceEqual(before) && notifications == beforeRefreshNotifications
                && profile.Save.Tasks.DelegateStateJson == ledgerBefore, "A real save-write failure publishes no new tasks, random state or notification");
            Require(session.Refresh(now.AddDays(2)).IsApplied && session.Read().Tasks.Count == 10
                && Inventory(profile) == inventory && durableNotifications, "The failed refresh can be retried without losing unrelated state");
        }
        CheckNativePlayer(profile, slots, data);
        CheckSavedParameters(profile, slots, data);
    }

    static string Inventory(OfflineMainlineProgressSession profile)
        => string.Join(";", profile.Save.Player.Inventory.Select(item => item.ItemId + ":" + item.Count));
}
