using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.HomeTaskWindowUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeDelegateTaskDetailUI;
using Zjcs.Official.HomeTaskCostUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using TaskUI = Zjcs.Official.HomeTaskUI;

// Actual persisted instances drive the native task/description/condition model.
// Navigation and submissions are deliberately not exercised by this text probe.
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    IEnumerator CheckSavedDelegateDescriptions(OfflineHomeTaskNpcFigures figures, OfflinePartnerDetailConfiguration config, JObject fixture)
    {
        var words = ((JArray)JObject.Parse(assets.texts.text)["texts"]).ToDictionary(row => (string)row["key"], row => (string)row["text"]);
        foreach (var pair in OfflineHomeDelegateTaskTexts.Words) words[pair.Key] = pair.Value;
        LanguageManager.Initialize(new Language(words));
        Func<string, string> text = key => words.TryGetValue(key, out var value) ? value : key;
        var data = OfflineHomeDelegateTaskData.Load(Resources.Load<TextAsset>("Home/home-delegate-task-data").text);
        string root = Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-delegate-description-profile-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(root);
        string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot); draft.name = "委托文字验证";
        Require(creation.TryCreateCharacter(slot, draft, out string error), error);
        var slots = new ProfileSlotCatalog(root);
        var profile = OfflineMainlineProgressSession.Open(slots, slot, OfficialMainlineTaskCatalog.LoadDefault());
        DateTime now = new DateTime(2026, 12, 2, 12, 0, 0, DateTimeKind.Local);
        var monster = data.Tasks.First(row => (string)row.CopyOriginalRow()["FinishCondition"]["_type"] == "GameMonsterDestroyCondition"
            && row.CopyOriginalRow()["NpcFriendshipReward"]["10608"] != null);
        long monsterTarget = (long)monster.CopyOriginalRow()["FinishCondition"]["Count"];
        var state = new OfflineHomeDelegateTaskRefresh.State { LastRefreshBoundaryTicks = OfflineRefreshClock.DayStart(now).Ticks,
            RandomState = 123, NextTaskId = 4 };
        state.Daily.LastUpdate = now;
        for (int i = 0; i < 3; i++) state.Tasks.Add(new OfflineHomeDelegateTaskRefresh.Instance {
            TaskId = i + 1, TaskClassId = i < 2 ? 24397 : monster.ClassId, TaskState = OfflineDelegateTaskState.Processing, CreateTime = now });
        OfflineTaskParameters.Write(state.Tasks[2].AdditionParams, "Int64", Math.Max(0, monsterTarget - 1));
        Require(profile.ApplyInventoryTransaction("native-delegate-description-seed", save => {
            save.Tasks.DelegateStateJson = OfflineHomeDelegateTaskRefresh.Write(state, data);
            var stack = save.Player.Inventory.FirstOrDefault(value => value.ItemId == 43072);
            if (stack != null) stack.Count = 0;
        }).IsApplied, "commit isolated source-backed material/duplicate/monster instances");
        var session = DescriptionSession(profile, data);
        var failures = new List<Exception>();
        using var player = new OfflineHomeDelegateTaskPlayer(profile, session, data, new DescriptionOperations(), () => now, () => 0, () => TaskUI.SubRank.Norank, failures.Add);
        var giftPlayer = new OfflinePartnerGiftPlayer(profile, OfficialPartnerAssetCatalog.LoadDefault(), OfficialPartnerGiftAssetCatalog.LoadDefault(),
            id => new OfflinePartnerItemInfo(OfficialPartnerAssetCatalog.LoadDefault(), id), () => false);
        Require(giftPlayer.GetNpcByClassId(10608) == null, "selected source publisher is actually unmet in the isolated profile");
        var shared = new DetailPorts(this, figures, config, fixture, text, player);
        var services = new SavedDescriptionServices(shared, player, data, giftPlayer);
        var detail = new OfflineHomeDelegateTaskDetailWindow(windows, text);
        var material = player.GetTaskData(-1); var duplicate = player.GetTaskData(-2); var monsterTask = player.GetTaskData(-3);
        string path = slots.GetProgressPath(slot);
        string saved = File.ReadAllText(path);
        Require(player.Description(material) == "提交3个布偶填充棉", "actual model resolves the original material description and required quantity");
        Require((long)material.Info().FinishCondition.GetDescComponent(null, null, "met", "not").Args[0] == 0,
            "native material description reads actual empty inventory");
        yield return OpenSavedDescription(detail, services, material, "0/3", DelegateTaskDetailDialog.TaskStatus.GoTo, "home-delegate-profile-empty.png");
        Require(File.ReadAllText(path) == saved, "opening/querying/closing actual native task text creates no save write or reward");
        Require(profile.ApplyInventoryTransaction("native-delegate-description-inventory", save => {
            var stack = save.Player.Inventory.FirstOrDefault(value => value.ItemId == 43072);
            if (stack == null) save.Player.Inventory.Add(stack = new OfflineItemStack { ItemId = 43072 });
            stack.Count = 8;
        }).IsApplied, "commit actual surplus material inventory");
        player.RefreshTasks();
        Require(player.Status(material).CanHandIn() && !material.Info().FinishCondition.IsMet(player)
            && !duplicate.Info().FinishCondition.IsMet(player), "inventory readiness cannot replace either instance's saved delivery scalar");
        var component = material.Info().FinishCondition.GetDescComponent(null, null, "met", "not");
        Require((long)component.Args[0] == 3 && component.Args[2] is CultureTextArg && component.Args[2].ToString() == "布偶填充棉"
            && component.TextProcessor.Process("<color={c}>value</color>") == "<color=not>value</color>",
            "original inventory clamp, delayed culture argument and unsubmitted condition color");
        saved = File.ReadAllText(path);
        yield return OpenSavedDescription(detail, services, material, "3/3", DelegateTaskDetailDialog.TaskStatus.HandIn, "home-delegate-profile-ready.png");
        Require(File.ReadAllText(path) == saved, "ready native material text leaves the shared profile unchanged");
        yield return OpenSavedDescription(detail, services, monsterTask, (monsterTarget - 1) + "/" + monsterTarget,
            DelegateTaskDetailDialog.TaskStatus.GoTo, "home-delegate-profile-monster.png");
        var next = session.Read();
        OfflineTaskParameters.Write(next.Tasks.Single(value => value.TaskId == 1).AdditionParams, "Int64", 1L);
        OfflineTaskParameters.Write(next.Tasks.Single(value => value.TaskId == 3).AdditionParams, "Int64", monsterTarget + 7);
        Require(profile.ApplyInventoryTransaction("native-delegate-description-progress-fixture", save =>
            save.Tasks.DelegateStateJson = OfflineHomeDelegateTaskRefresh.Write(next, data)).IsApplied,
            "persist distinct instance progress fixtures without submitting or granting rewards");
        player.RefreshTasks();
        Require(material.Info().FinishCondition.IsMet(player) && !duplicate.Info().FinishCondition.IsMet(player), "duplicate definitions retain their independent committed progress");
        component = monsterTask.Info().FinishCondition.GetDescComponent(null, null, "met", "not");
        Require((long)component.Args[0] == monsterTarget && component.Args[2] is CultureTextArg
            && component.TextProcessor.Process("{c}") == "met" && player.Status(monsterTask).Progress().current == monsterTarget + 7,
            "original monster description clamps display without rewriting actual saved progress");
        var reopened = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
        using var restored = new OfflineHomeDelegateTaskPlayer(reopened, DescriptionSession(reopened, data), data, new DescriptionOperations(),
            () => now, () => 0, () => TaskUI.SubRank.Norank, failures.Add);
        saved = File.ReadAllText(path);
        Require(restored.Description(restored.GetTaskData(-1)) == player.Description(material)
            && restored.Status(restored.GetTaskData(-1)).Progress().current == 1
            && restored.Status(restored.GetTaskData(-2)).Progress().current == 0
            && restored.Status(restored.GetTaskData(-3)).Progress().current == monsterTarget + 7,
            "actual profile reopening restores descriptions and each original task scalar");
        var descriptions = new OfflineHomeDelegateTaskDescriptions(data, profile.InventoryCount);
        foreach (var row in data.Tasks) {
            _ = descriptions.Description(row.ClassId);
            var original = row.CopyOriginalRow();
            long count = (string)original["FinishCondition"]["_type"] == "HandInItemCondition" ? 1 : (long)original["FinishCondition"]["Count"];
            var label = descriptions.Progress(row.ClassId, count, null, null);
            _ = string.Format(label.TextProcessor.Process(text(label.Key)), label.Args);
        }
        Require(File.ReadAllText(path) == saved && failures.Count == 0 && shared.LiveHandles == 0 && shared.Observers == 0,
            "all selected descriptions format from actual source text without profile writes or leaked native owners");
        next = session.Read();
        next.Tasks.Single(value => value.TaskId == 1).AdditionParams["RandomRewardTaskParam"] =
            "{\"Reward\":{\"1\":1500,\"18\":150},\"RewardWithProbability\":{\"1\":7,\"8200\":4}}";
        next.Tasks.Single(value => value.TaskId == 2).AdditionParams["RandomRewardTaskParam"] =
            "{\"Reward\":{\"1\":2400},\"RewardWithProbability\":null}";
        long goldBefore = profile.InventoryCount(1);
        Require(profile.ApplyInventoryTransaction("native-delegate-saved-rewards-fixture", save =>
            save.Tasks.DelegateStateJson = OfflineHomeDelegateTaskRefresh.Write(next, data)).IsApplied,
            "seed isolated persisted reward parameters without granting inventory or choosing a generation policy");
        player.RefreshTasks(); saved = File.ReadAllText(path);
        Require(player.RewardCounts(material, false)[1] == 1500 && player.RewardCounts(material, true)[1] == 1507
            && !player.RewardCounts(material, false).ContainsKey(8200)
            && player.RewardCounts(duplicate, false)[1] == 2400,
            "duplicate definitions expose their own committed ordinary/probability reward parameters");
        reopened = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
        using var rewardRestored = new OfflineHomeDelegateTaskPlayer(reopened, DescriptionSession(reopened, data), data,
            new DescriptionOperations(), () => now, () => 0, () => TaskUI.SubRank.Norank, failures.Add);
        Require(rewardRestored.RewardCounts(rewardRestored.GetTaskData(-1), true)[8200] == 4
            && rewardRestored.RewardCounts(rewardRestored.GetTaskData(-2), false)[1] == 2400
            && profile.InventoryCount(1) == goldBefore && File.ReadAllText(path) == saved,
            "actual profile cold restoration retains reward identity and browsing neither grants nor rewrites rewards");
        bool foreignRejected = false;
        try { player.RewardCounts(rewardRestored.GetTaskData(-1), false); }
        catch (ArgumentException) { foreignRejected = true; }
        Require(foreignRejected, "reward queries require the current instance owned by their actual leaf player");
    }

    static OfflineHomeDelegateTaskSession DescriptionSession(OfflineMainlineProgressSession profile, OfflineHomeDelegateTaskData data)
        => new OfflineHomeDelegateTaskSession(profile, data, _ => true,
            _ => throw new NotSupportedException("This saved-instance probe never generates or refreshes delegates."));

    IEnumerator OpenSavedDescription(OfflineHomeDelegateTaskDetailWindow detail, SavedDescriptionServices services, TaskUI.PlayerTask task,
        string progress, DelegateTaskDetailDialog.TaskStatus status, string screenshot)
    {
        services.Current = task;
        yield return Open(detail.Show(task, services));
        var dialog = active.GetComponent<DelegateTaskDetailDialog>();
        var goal = Field<TaskUI.TaskGoal>(dialog, "mTaskGoal");
        Require(goal.ConditionItems.Single().GetComponentInChildren<TMP_Text>().text.Contains(progress), "native condition label reads committed inventory/instance progress: " + progress);
        Require(Field<WorldMultiLanguageText>(dialog, "mDescText").Text == services.Player.Description(task), "native description uses the actual owning task player");
        Require(Field<WorldStateSwitcher<DelegateTaskDetailDialog.TaskStatus>>(dialog, "mStateSwitcher").State == status, "native status follows actual saved task readiness");
        CaptureDelegateDetail(screenshot);
        var mask = canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value => value.AttachWindow == popup);
        yield return new WaitForSeconds(.55f); Click(mask.Button, new Vector2(5, 5)); yield return WaitClosed();
    }

    sealed class DescriptionOperations : IOfflineHomeDelegateTaskOperations
    {
        public bool CanNavigate(long instance, int classId) => true;
        public void Navigate(long instance, int classId, TaskUI.IMapInputSupportHandlerProxy input, TaskUI.INavigateManager navigation, object context) => throw new NotSupportedException();
        public TaskUI.ITaskTraceTarget TraceTarget(long instance, int classId) => throw new NotSupportedException();
        public void Submit(long instance, long count) => throw new NotSupportedException();
        public void ShowError(int code) => throw new NotSupportedException();
        public void PopulateRewardIcons(long instance, int classId, TaskUI.IItemIconManager icons, Transform parent, List<TaskUI.ItemIcon> result) => throw new NotSupportedException();
    }
    sealed class SavedDescriptionServices : IHomeDelegateTaskDetailServices
    {
        readonly DetailPorts shared; readonly OfflineHomeDelegateTaskData data;
        public readonly OfflineHomeDelegateTaskPlayer Player; public TaskUI.PlayerTask Current;
        public OfflineHomeTaskItemAssets ItemAssets;
        public OfflineHomeTaskRewardIcons ItemIcons;
        public SavedDescriptionServices(DetailPorts shared, OfflineHomeDelegateTaskPlayer player, OfflineHomeDelegateTaskData data, OfflinePartnerGiftPlayer gifts)
        {
            this.shared = shared; Player = player; this.data = data;
            Cost = DelegateDetailProbeProxy.Create<IHomeTaskCostServices>((method, args) => method.Name switch {
                "get_Player" => player, "GetTaskRemainCompleteCount" => player.RemainingCount,
                _ => throw new NotSupportedException(method.Name) });
            Friendship = DelegateDetailProbeProxy.Create<IPartnerGiftUiServices>((method, args) => method.Name == "get_Player" ? gifts : throw new NotSupportedException(method.Name));
        }
        public TaskUI.IHomeTaskServices Tasks => shared.Tasks;
        public IHomeTaskCostServices Cost { get; }
        public IPartnerGiftUiServices Friendship { get; }
        public string Description(TaskUI.PlayerTask task) => Player.Description(task);
        public int PublishNpcId(TaskUI.PlayerTask task) => Player.RowInfo(task).PublishNpcId;
        public PartnerGiftNpcInfo NpcInfo(int id) => shared.NpcInfo(id);
        public NpcRoleType NpcRole(int id) => shared.NpcRole(id);
        public IProfessionAssetOperation<GameObject> LoadNpcFigure(int id) => shared.LoadNpcFigure(id);
        public GameObject InstantiateNpcFigure(GameObject prefab, Transform parent) => shared.InstantiateNpcFigure(prefab, parent);
        public void InitializeNpcFigureAnimation(GameObject model, int id) => shared.InitializeNpcFigureAnimation(model, id);
        public bool TryFriendshipReward(TaskUI.PlayerTask task, int id, out int amount) {
            var value = data.Task(task.TaskClassId).CopyOriginalRow()["NpcFriendshipReward"][id.ToString()];
            amount = value == null ? 0 : (int)value; return value != null;
        }
        public bool IsFinished(TaskUI.PlayerTask task) => Player.IsReceived(task);
        public bool CanHandIn(TaskUI.PlayerTask task) => Player.Status(task).CanHandIn();
        public bool IsHandInCondition(TaskUI.ICondition condition) => Current.IsHandInItemsTask();
        public void HandIn(TaskUI.PlayerTask task, Action success) => throw new NotSupportedException();
        public void Submit(TaskUI.PlayerTask task, long count, Action success) => throw new NotSupportedException();
        public IReadOnlyList<(int Key, long Value)> SortedRewards(TaskUI.PlayerTask task) => ItemAssets
            ? ItemAssets.SortRewards(Player.RewardCounts(task, true)).Select(row => (row.Key, row.Value)).ToArray()
            : Array.Empty<(int, long)>();
        public ItemIcon GetRewardIcon(int id, Transform parent) => ((OfflineHomeTaskRewardIcon)ItemIcons.GetIcon(id, parent)).Native;
        public void RecycleRewardIcon(ItemIcon icon) => ItemIcons.RecycleIcon(icon.GetComponent<OfflineHomeTaskRewardIcon>());
        public void Close(GameObject root) => shared.Close(root);
    }
}
