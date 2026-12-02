using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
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
using Zjcs.Official.HomeTaskActivityUI;
using Zjcs.Official.HomeTaskCostUI;
using Zjcs.Official.HomeTaskHonorUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using TaskUI = Zjcs.Official.HomeTaskUI;

// Saved monster instances drive complete original list rows. Request ports are
// controlled; no acquisition, progress accumulation, reward or map travel occurs.
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    IEnumerator CheckSavedDelegateRows(OfflineHomeTaskNpcFigures figures, OfflinePartnerDetailConfiguration config, JObject fixture)
    {
        var rowAssets = OfflineHomeDelegateTaskRowAssets.LoadDefault();
        var source = JObject.Parse(rowAssets.Data.text);
        foreach (var path in ((JObject)source["spriteGuids"]).Properties())
        {
            using var image = rowAssets.LoadSprite(path.Name);
            Require(image.Status == 2 && image.Result && image.Result.texture && image.Result.rect.width > 0
                && image.Result.vertices.Length > 0 && image.Result.triangles.Length > 0,
                "actual original delegate row sprite resolves: " + path.Name);
        }
        var data = OfflineHomeDelegateTaskData.Load(Resources.Load<TextAsset>("Home/home-delegate-task-data").text);
        var world = new OfflineHomeDelegateTaskWorldData(Resources.Load<TextAsset>("Home/home-delegate-task-data").text);
        var multi = ((JArray)source["monsters"]).Cast<JObject>().First(row => ((JArray)row["Maps"]).Count > 1);
        int monsterId = (int)multi["Id"];
        var maps = ((JArray)multi["Maps"]).Cast<JObject>().Select(row => (int)row["MapClassId"]).ToArray();
        Require(rowAssets.FirstMapForMonster(monsterId, world, (_, __) => true) == maps.Max(), "original monster map preference uses descending map IDs");
        Require(rowAssets.FirstMapForMonster(monsterId, world, (map, _) => map == maps.Min()) == maps.Min(), "inactive higher monster maps do not mask a lower active source");
        Require(rowAssets.FirstMapForMonster(monsterId, world, (_, __) => false) == 0, "no actual active source retains the original zero sentinel");
        string root = Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "native-delegate-row-profile-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(root); string slot = creation.CreateSlot(); var draft = creation.OpenDraft(slot);
        draft.name = "委托列表验证"; Require(creation.TryCreateCharacter(slot, draft, out string error), error);
        var slots = new ProfileSlotCatalog(root); var profile = OfflineMainlineProgressSession.Open(slots, slot, OfficialMainlineTaskCatalog.LoadDefault());
        DateTime now = new DateTime(2026, 12, 2, 12, 0, 0, DateTimeKind.Local);
        var definition = data.Task(24401); var original = definition.CopyOriginalRow();
        long targetCount = (long)original["FinishCondition"]["Count"];
        var state = new OfflineHomeDelegateTaskRefresh.State { LastRefreshBoundaryTicks = OfflineRefreshClock.DayStart(now).Ticks, RandomState = 123, NextTaskId = 2 };
        state.Daily.LastUpdate = now;
        var instance = new OfflineHomeDelegateTaskRefresh.Instance { TaskId = 1, TaskClassId = definition.ClassId,
            TaskState = OfflineDelegateTaskState.Processing, CreateTime = now };
        OfflineTaskParameters.Write(instance.AdditionParams, "Int64", targetCount - 1); state.Tasks.Add(instance);
        instance.AdditionParams["RandomRewardTaskParam"] =
            "{\"Reward\":{\"1\":1500,\"18\":150,\"42000\":3},\"RewardWithProbability\":{\"42000\":7,\"8200\":4}}";
        int region = world.AreaToRegion(19, 15);
        Require(region >= 0, "original target area resolves to its actual region");
        Require(profile.ApplyInventoryTransaction("native-delegate-row-fixture", save => {
            save.Tasks.DelegateStateJson = OfflineHomeDelegateTaskRefresh.Write(state, data);
            save.World.Maps.RemoveAll(map => map.MapClassId == 19);
            save.World.Maps.Add(new OfflineMapProgress { MapClassId = 19,
                Regions = world.RegionIds(19).Select(id => new OfflineRegionProgress { Region = id }).ToList() });
            save.World.ActivatedGoddessRegions.Add(new OfflineMapRegionKey { MapClassId = 19, Region = region });
        }).IsApplied, "seed isolated actual task and visited-region records");
        var failures = new List<Exception>();
        using var player = new OfflineHomeDelegateTaskPlayer(profile, DescriptionSession(profile, data), data, new DescriptionOperations(),
            () => now, () => 0, () => TaskUI.SubRank.Norank, failures.Add);
        var task = player.GetTaskData(-1); Require(task != null && PlayerTaskObservers(player) == 0, "actual saved instance starts without UI observers");
        var partners = OfficialPartnerAssetCatalog.LoadDefault();
        var gifts = new OfflinePartnerGiftPlayer(profile, partners, OfficialPartnerGiftAssetCatalog.LoadDefault(),
            id => throw new NotSupportedException("No gift icons in this row probe."), () => false);
        Func<string, string> text = key => {
            if (OfflineHomeDelegateTaskTexts.Words.TryGetValue(key, out var word)) return word;
            try { return data.Text(key); } catch (KeyNotFoundException) { return key; }
        };
        var shared = new DetailPorts(this, figures, config, fixture, text, player);
        var detailServices = new SavedDescriptionServices(shared, player, data, gifts);
        var detail = new OfflineHomeDelegateTaskDetailWindow(windows, text);
        int registrations = 0, rowObservers = 0, imageHandles = 0, detailRequests = 0, navigateRequests = 0;
        GameObject taskRoot = null, detailRoot = null;
        object EventPort(MethodInfo method)
        {
            if (method.Name.StartsWith("add_")) { rowObservers++; return null; }
            if (method.Name.StartsWith("remove_")) { rowObservers--; return null; }
            throw new NotSupportedException("Unbound native row event: " + method);
        }
        var empty = DelegateDetailProbeProxy.Create<TaskUI.IHomeTaskListServices>((method, args) => method.Name switch {
            "get_Player" => player, "get_Tasks" => Array.Empty<TaskUI.PlayerTask>(), _ => throw new NotSupportedException(method.Name) });
        delegateItemAssets = OfflineHomeTaskItemAssets.LoadDefault();
        var audio = JObject.Parse(UnityEditor.AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeDelegateTaskDetailRuntimeValidation/task-window-fixture.json").text);
        using var icons = new OfflineHomeTaskRewardIcons(canvas.transform, this, fonts, Post, assets: assets,
            itemAssets: delegateItemAssets, sound: new TaskWindowSound(this, audio));
        var rewardPresenter = new OfflineHomeDelegateTaskRewardPresenter(player, delegateItemAssets);
        detailServices.ItemAssets = delegateItemAssets; detailServices.ItemIcons = icons;
        var rows = DelegateDetailProbeProxy.Create<TaskUI.IHomeDelegateTaskRowServices>((method, args) => {
            switch (method.Name)
            {
                case "get_Player": return player;
                case "get_ItemIconManager": return icons;
                case "Info": return player.RowInfo((TaskUI.PlayerTask)args[0]);
                case "IsFinished": return player.IsReceived((TaskUI.PlayerTask)args[0]);
                case "CanContinue": return player.CanContinueMore();
                case "CanHandIn": return player.Status((TaskUI.PlayerTask)args[0]).CanHandIn();
                case "Progress": return player.Status((TaskUI.PlayerTask)args[0]).Progress();
                case "CanBePinned": return data.CopySettings()["CanBePinnedTaskTypes"].Values<int>().Contains((int)(TaskUI.TaskType)args[0]);
                case "GetTaskTitleKey": return data.Task((int)args[0]).TitleKey;
                case "TryPreviewLimit": args[1] = false; return false;
                case "TryJumpKey": args[1] = null; return false;
                case "SubscribeCondition": registrations++; return new TaskWindowLease(() => registrations--);
                case "PopulateRewardIcons": rewardPresenter.Populate((TaskUI.PlayerTask)args[0], icons, (Transform)args[1],
                    (List<TaskUI.ItemIcon>)args[2], (int)args[3]); return null;
                case "NpcInfo": return rowAssets.NpcInfo((int)args[0]);
                case "HasMetNpc": return gifts.GetNpcByClassId((int)args[0]) != null;
                case "NpcMeetProgress":
                    var requirement = partners.Conditions.GetMeetRequirement((int)args[0]);
                    return requirement.HasValue ? ((long, long)?)(player.GetItemAmount(requirement.Value.ClassId), requirement.Value.Count) : null;
                case "GoalType": return player.Status((TaskUI.PlayerTask)args[0]).IsHandIn ? TaskUI.TaskListLiteItemForDelegateTask.GoalType.Item : TaskUI.TaskListLiteItemForDelegateTask.GoalType.Monster;
                case "MainMonster": return player.Status((TaskUI.PlayerTask)args[0]).MainMonster;
                case "FirstMapForMonster": return rowAssets.FirstMapForMonster((int)args[0], world, (map, id) => world.IsPublicRegion(profile.Save.World, map, id));
                case "MapBackgroundPath": return rowAssets.MapBackgroundPath((int)args[0]);
                case "MonsterIconPath": return rowAssets.MonsterIconPath((int)args[0]);
                case "LoadSprite": imageHandles++; return new SavedRowImage(rowAssets.LoadSprite((string)args[0]), () => imageHandles--);
                case "OpenDelegateTaskDetail": detailRequests++; detailServices.Current = (TaskUI.PlayerTask)args[0];
                    detailRoot = detail.Show(detailServices.Current, detailServices, taskRoot.GetComponent<WorldPopupWindow>().Canvas); return null;
                case "Navigate": Require(ReferenceEquals(args[0], task), "native navigation retains saved instance identity");
                    navigateRequests++; ((Action<int>)args[1])(0); return null;
                default: return EventPort(method);
            }
        });
        var cost = DelegateDetailProbeProxy.Create<IHomeTaskCostServices>((method, args) => method.Name switch {
            "get_Player" => player, "GetTaskRemainCompleteCount" => player.RemainingCount, "get_DelegateTaskAddCountItemId" => data.AddCountItemId,
            "HasItem" => player.GetItemAmount((int)args[0]) >= (long)args[1], _ => throw new NotSupportedException(method.Name) });
        var panel = DelegateDetailProbeProxy.Create<TaskUI.IHomeTaskPanelServices>((method, args) => method.Name switch {
            "get_Player" => player, "IsTaskFunctionLimited" => false, "TaskCount" => (TaskUI.TaskType)args[0] == TaskUI.TaskType.Delegate ? player.Tasks.Count() : 0,
            "IsReceived" => player.IsReceived((TaskUI.PlayerTask)args[0]), "get_DelegateRemainingCount" => player.RemainingCount,
            "get_DelegateInitialCount" => data.InitialCompleteCount, "TaskTypeTitleKey" => "TaskType." + args[0],
            _ => throw new NotSupportedException(method.Name) });
        var activities = DelegateDetailProbeProxy.Create<IHomeTaskActivityServices>((method, args) => {
            if (method.Name == "HasActivity") return false;
            if (method.Name == "get_OpenPiggyBank") return null;
            if (method.Name.StartsWith("Subscribe") || method.Name == "RegisterAwardHandler") { registrations++; return new TaskWindowLease(() => registrations--); }
            return EventPort(method);
        });
        var disabled = DelegateDetailProbeProxy.Create<IProfessionFunctionDisabledServices>((method, args) => method.Name == "CheckFunctionDisabled" ? false : EventPort(method));
        var context = new OfflineHomeTaskWindowContext { Panel = panel, UsuallyList = empty, HonorList = empty, DelegateList = player,
            UsuallyRows = rows, DelegateRows = rows, HonorRows = DelegateDetailProbeProxy.Create<IHomeTaskHonorRowServices>((method, args) => method.Name == "get_Player" ? player : throw new NotSupportedException(method.Name)),
            Cost = cost, Activities = activities, CurrencyCatalog = topBarAssets,
            BindCurrencyPlayer = (type, id) => { Require(id == data.AddCountItemId, "actual source scroll identity"); registrations++; return new TaskWindowLease(() => registrations--); },
            NextEffectRandom = _ => throw new NotSupportedException("No active activity."), Sound = new TaskWindowSound(this, audio), Fonts = fonts,
            BindSharedControls = content => { foreach (var value in content.GetComponentsInChildren<FunctionDisabledInterceptor>(true)) value.Services = disabled; } };
        var window = new OfflineHomeTaskWindow(windows, text); string saved = File.ReadAllText(slots.GetProgressPath(slot));
        for (int iteration = 0; iteration < 2; iteration++)
        {
            taskRoot = window.Show(context, TaskUI.TaskType.Delegate); yield return Open(taskRoot); yield return new WaitForSeconds(1.5f);
            var row = taskRoot.GetComponentsInChildren<TaskUI.TaskListLiteItemForDelegateTask>().Single();
            Require(ReferenceEquals(row.MyData, task) && row.GoalStateSwitcher.State == TaskUI.TaskListLiteItemForDelegateTask.GoalType.Monster, "complete original list renders the actual saved task instance");
            Require(row.TaskStyleSwitcher.State == TaskUI.TaskListLiteItemForDelegateTask.DelegateTaskStyleType.StarGod && !row.NpcMeetStateSwitcher.State, "source publisher role and actual unmet record select the original row style");
            Require(Field<Image>(row, "mNpcImage").sprite && row.MonsterIcon.sprite && Field<Image>(row, "mMapImage").sprite,
                "native row draws its original publisher, monster and actual active-map background");
            Require(RowField<WorldMultiLanguageText>(row, "myTaskTitle").Text == data.Text(definition.TitleKey)
                && RowField<WorldMultiLanguageText>(row, "mJumpText").Text == OfflineHomeDelegateTaskTexts.Words["condition_Common_jump"],
                "pooled native row labels retain the owning task language service");
            foreach (var value in row.GetComponentsInChildren<MonoBehaviour>().Where(value => value.GetType().Name == "MultiFontTextMaterial"))
            {
                var label = value.GetComponent<TMP_Text>();
                Require(label.fontMaterial.mainTexture == label.font.atlasTexture, "original star-god font material uses its matching recovered glyph atlas");
            }
            CaptureDelegateDetail("home-delegate-saved-row-" + iteration + ".png");
            Require(row.GoalProgress.mLeftCountText.Text == "3" && row.GoalProgress.mRightCountText.Text == "4", "native goal progress reads the saved scalar in its original separate labels");
            var rewards = RowField<List<TaskUI.ItemIcon>>(row, "myItemIcons").Cast<OfflineHomeTaskRewardIcon>().ToArray();
            Require(rewards.Select(icon => icon.myInfo.ClassId).SequenceEqual(new[] { 18, 1, 42000 })
                && rewards[2].Native.myText.Text == "3", "actual native row sorts saved rewards and excludes saved probability counts");
            Click(RowField<Button>(row, "mJumpBtn")); yield return null;
            Click(RowField<Button>(row, "mDetailBtn")); yield return Open(detailRoot);
            Require(windows.WindowCount == 2 && taskRoot.activeInHierarchy, "actual row detail request preserves its full task-panel owner");
            var detailRewards = Field<Transform>(detailRoot.GetComponent<Zjcs.Official.HomeDelegateTaskDetailUI.DelegateTaskDetailDialog>(), "mAwardSlot")
                .GetComponentsInChildren<ItemIcon>();
            Require(detailRewards.Select(icon => icon.myInfo.ClassId).SequenceEqual(new[] { 18, 1, 8200, 42000 })
                && detailRewards.Single(icon => icon.myInfo.ClassId == 42000).myText.Text == "10"
                && detailRewards.Single(icon => icon.myInfo.ClassId == 8200).myText.Text == "4",
                "original detail displays the complete saved reward total, independently of the list's probability filter");
            CaptureDelegateDetail("home-delegate-saved-rewards-detail-" + iteration + ".png");
            var mask = canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value => value.AttachWindow == popup);
            yield return new WaitForSeconds(.55f); Click(mask.Button, new Vector2(5, 5)); yield return WaitClosed();
            active = taskRoot; popup = taskRoot.GetComponent<WorldPopupWindow>();
            Click(taskRoot.GetComponentsInChildren<CloseWindowBtn>().Single(value => value.myButton.isActiveAndEnabled).myButton); yield return WaitClosed();
            Require(registrations == 0 && rowObservers == 0 && imageHandles == 0 && PlayerTaskObservers(player) == 0,
                "saved native rows release image handles, task events, condition tokens and window registrations");
        }
        Require(detailRequests == 2 && navigateRequests == 2 && failures.Count == 0 && File.ReadAllText(slots.GetProgressPath(slot)) == saved,
            "real row pointer requests route once, retain the saved instance and never generate rewards or mutate the profile");
        var reopened = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
        using var restored = new OfflineHomeDelegateTaskPlayer(reopened, DescriptionSession(reopened, data), data, new DescriptionOperations(), () => now, () => 0, () => TaskUI.SubRank.Norank, failures.Add);
        Require(restored.Status(restored.GetTaskData(-1)).Progress().current == 3 && world.IsPublicRegion(reopened.Save.World, 19, region), "native row browsing preserves actual task and region cold restoration");
        icons.Dispose(); delegateItemAssets = null;
    }

    static T RowField<T>(TaskUI.BaseTaskListLiteItem row, string name) => (T)typeof(TaskUI.BaseTaskListLiteItem).GetField(name, BindingFlags.Instance | BindingFlags.NonPublic).GetValue(row);
    static int PlayerTaskObservers(OfflineHomeDelegateTaskPlayer player) => typeof(OfflineHomeDelegateTaskPlayer)
        .GetFields(BindingFlags.Instance | BindingFlags.NonPublic).Where(field => field.FieldType.Name.StartsWith("HomeTaskPlayerEvent`"))
        .Select(field => { var value = field.GetValue(player); var set = value.GetType().GetField("mActionSet", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(value);
            return (int)set.GetType().GetProperty("Count").GetValue(set); }).Sum();
    sealed class SavedRowImage : IProfessionAssetOperation<Sprite>
    {
        readonly IProfessionAssetOperation<Sprite> inner; Action released;
        public SavedRowImage(IProfessionAssetOperation<Sprite> inner, Action released) { this.inner = inner; this.released = released; }
        public bool IsValid => released != null && inner.IsValid; public int Status => inner.Status; public Sprite Result => inner.Result;
        public event Action<IProfessionAssetOperation<Sprite>> Completed { add => value(this); remove { } }
        public void Dispose() { if (released == null) return; inner.Dispose(); var done = released; released = null; done(); }
    }
}
