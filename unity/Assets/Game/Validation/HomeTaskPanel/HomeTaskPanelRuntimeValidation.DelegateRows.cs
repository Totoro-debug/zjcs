using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.Partners;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;
using TaskIcon = Zjcs.Official.HomeTaskUI.ItemIcon;

public sealed partial class HomeTaskPanelValidationDriver
{
    sealed class DelegateNpc : IHomeDelegateNpcInfo
    {
        public bool Star;
        public bool IsStarGodNpc => Star;
        public string FigureImage => "fixture/npc";
    }
    sealed class DelegateRowServices : RowServices, IHomeDelegateTaskRowServices
    {
        sealed class Lease : IProfessionAssetOperation<Sprite>
        {
            readonly DelegateRowServices owner;
            bool disposed;
            public Lease(DelegateRowServices owner, Sprite sprite) { this.owner = owner; Result = sprite; owner.Loaded++; }
            public bool IsValid => !disposed;
            public int Status => 1;
            public Sprite Result { get; }
            public event Action<IProfessionAssetOperation<Sprite>> Completed;
            public void Dispose() { if (disposed) throw new InvalidOperationException("Resource double release"); disposed = true; owner.Released++; }
        }
        public readonly DelegateNpc Definition = new DelegateNpc();
        public readonly FriendshipServices Friendship = new FriendshipServices();
        public readonly Dictionary<string,Sprite> Sprites = new Dictionary<string,Sprite>();
        public TaskListLiteItemForDelegateTask.GoalType Goal = TaskListLiteItemForDelegateTask.GoalType.Item;
        public bool Met, HasNpc = true, MergeSuccess;
        public long Mergeable;
        public int Loaded, Released, SourceQueries, MergeQueries, MergeCalls, DelegateDetails, CountInfoUpdates;
        public int MergedItem; public long MergedCount;
        public Action Confirm, GoTo;
        public IHomeDelegateNpcInfo NpcInfo(int id) => HasNpc ? Definition : null;
        public bool HasMetNpc(int id) => Met;
        public NpcRosterItem Npc(int id) => Friendship.GetNpc(id);
        public (long,long)? NpcMeetProgress(int id) => (2, 5);
        public long NpcFriendshipReward(PlayerTask task, int id) => 15;
        public IProfessionAssetOperation<Sprite> LoadSprite(string path) => new Lease(this, Sprites[path]);
        public string MapBackgroundPath(int id) => id > 0 ? "fixture/map/" + id : null;
        public string MonsterIconPath(int id) => "fixture/monster/" + id;
        public int MainMonster(PlayerTask task) => 42;
        public int FirstMapForMonster(int id) => 14;
        public bool TryItemSourceMap(int id, out int map) { SourceQueries++; map = id == 100 ? 13 : -1; return map > 0; }
        public TaskListLiteItemForDelegateTask.GoalType GoalType(PlayerTask task) => Goal;
        public IEnumerable<KeyValuePair<int,long>> MissingHandInItems(PlayerTask task) => new[] { new KeyValuePair<int,long>(100, 3) };
        public long CanMergeAmount(int id, bool recursive) { if (id != 100 || !recursive) throw new InvalidOperationException(); return Mergeable; }
        public void GetMergeMaterialIds(int id, HashSet<int> result, bool recursive)
        { if (!recursive) throw new InvalidOperationException(); MergeQueries++; if (id == 100) result.Add(200); }
        public void SetRequireCountInfo(TaskIcon icon, long count) { CountInfoUpdates++; ((TaskRowIconProbe)icon).Required = count; }
        public void OpenAutoMergeConfirmation(int id, long count, Action confirm, Action goTo)
        { MergedItem = id; MergedCount = count; Confirm = confirm; GoTo = goTo; }
        public void QuickMerge(int id, long count, Action<bool> completed)
        { if (id != MergedItem || count != MergedCount) throw new InvalidOperationException(); MergeCalls++; completed(MergeSuccess); }
        public void OpenDelegateTaskDetail(PlayerTask task) { DelegateDetails++; }
    }
    IEnumerator CheckDelegateRows()
    {
        var services = new DelegateRowServices();
        var texture = new Texture2D(2, 2);
        foreach (var key in new[] { "fixture/npc", "fixture/map/13", "fixture/map/14", "fixture/monster/42" })
            services.Sprites.Add(key, Sprite.Create(texture, new Rect(0, 0, 2, 2), Vector2.zero));
        var task = new RowTask { Id = 17, Requirements = new Dictionary<int,long> { [100] = 5, [101] = 2 } };
        task.Row.Id = 501; task.Row.NpcId = 101; services.Events.Tasks.Add(task.Id, task);
        services.Events.Inventory.Add(100, 2); services.Events.Inventory.Add(101, 2);
        var root = new GameObject("Original delegate row fixture", typeof(RectTransform)); root.SetActive(false);
        services.Icons.Pool = Node("Icon pool", root.transform).transform; services.Icons.Pool.gameObject.SetActive(false);
        var row = root.AddComponent<TaskListLiteItemForDelegateTask>();
        row.Services = services; row.ContentGo = Node("Content", root.transform);
        row.ItemsSlot = Node("Items", root.transform).transform;
        row.MonsterIcon = Node("Monster", root.transform).AddComponent<Image>(); row.EnoughGo = Node("Enough", root.transform);
        row.GoalStateSwitcher = WorldStateSwitcher<TaskListLiteItemForDelegateTask.GoalType>.FromBindings(root, new IWorldStateConfig[0]);
        row.TaskStyleSwitcher = WorldStateSwitcher<TaskListLiteItemForDelegateTask.DelegateTaskStyleType>.FromBindings(root, new IWorldStateConfig[0]);
        row.NpcMeetStateSwitcher = WorldStateSwitcher<bool>.FromBindings(root, new IWorldStateConfig[0]);
        var npc = Node("NPC", root.transform).AddComponent<Image>(); var dark = Node("NPC dark", root.transform).AddComponent<Image>();
        var map = Node("Map", root.transform).AddComponent<Image>();
        Set(row, "mNpcImage", npc); Set(row, "mNpcImageDark", dark); Set(row, "mMapImage", map);
        var meet = Node("Meet", root.transform).AddComponent<NpcMeetProgressItem>();
        meet.CanMeetStates = WorldStateSwitcher<bool>.FromBindings(root, new IWorldStateConfig[0]);
        meet.WaitMeetProgressText = Text("Wait meet", meet.transform, ""); meet.CanMeetProgressText = Text("Can meet", meet.transform, "");
        Set(row, "mNpcMeetProgressItem", meet);
        var normal = FriendshipNode("Normal friendship", root.transform, services.Friendship);
        var star = FriendshipNode("StarGod friendship", root.transform, services.Friendship);
        var friendship = Node("Friendship group", root.transform).AddComponent<NpcFriendshipLevelShowGroup>();
        Set(friendship, "mLevelShowDict", new MonoDictionary<FriendshipShowStyle, NpcFriendshipLevelShow>
            { [FriendshipShowStyle.Normal] = normal.Widget, [FriendshipShowStyle.StarGod] = star.Widget });
        Set(friendship, "mLevelShowStates", WorldStateSwitcher<FriendshipShowStyle>.FromBindings(root, new IWorldStateConfig[] {
            WorldStateGameObjectConfig.FromBindings(new WorldStateGameObjectData { GoConfig = new List<WorldStateGameObjectData.StateGameObjectKV> {
                new WorldStateGameObjectData.StateGameObjectKV { State = 0, GameObjects = new List<GameObject> { normal.Widget.gameObject } },
                new WorldStateGameObjectData.StateGameObjectKV { State = 1, GameObjects = new List<GameObject> { star.Widget.gameObject } }
            } }) }));
        Set(row, "mNpcFriendshipLevelShowGroup", friendship);
        var progress = Node("Goal progress", root.transform).AddComponent<WorldItemProgress>(); row.GoalProgress = progress;
        progress.mLeftCountText = Text("Current", progress.transform, ""); progress.mRightCountText = Text("Required", progress.transform, "");
        progress.mIsHasLeftTextUnit = false; progress.mIsHasRightTextUnit = false;
        progress.mStateSwitcher = WorldStateSwitcher<WorldItemProgress.ProgressType>.FromBindings(root, new IWorldStateConfig[0]);
        SetInherited(row, "myAwardSlot", Node("Awards", root.transform).transform);
        SetInherited(row, "mStateSwitcher", WorldStateSwitcher<BaseTaskListLiteItem.Status>.FromBindings(root, new IWorldStateConfig[0]));
        SetInherited(row, "mJumpText", Text("Jump text", root.transform, ""));
        var detail = Node("Detail", root.transform).AddComponent<Button>(); var claim = Node("Claim", root.transform).AddComponent<Button>();
        var jump = Node("Jump", root.transform).AddComponent<Button>(); SetInherited(row, "mDetailBtn", detail);
        SetInherited(row, "mClaimBtn", claim); SetInherited(row, "mJumpBtn", jump);
        var animation = Node("Animation", root.transform).AddComponent<Animation>();
        var clip = new AnimationClip { legacy = true, name = "Delegate row fixture clip" };
        clip.SetCurve("", typeof(Transform), "localPosition.x", AnimationCurve.Linear(0, 0, 1, 1));
        animation.AddClip(clip, clip.name); animation.clip = clip; Set(row, "mShowAnimation", animation);
        root.SetActive(true); yield return null; row.Show(task);
        Require(row.GoalStateSwitcher.State == TaskListLiteItemForDelegateTask.GoalType.Item
            && row.TaskStyleSwitcher.State == TaskListLiteItemForDelegateTask.DelegateTaskStyleType.Normal,
            "The original delegate row selects material goal and normal style from its actual task");
        Require(services.Icons.Goals.Count == 2 && services.Icons.Goals.All(icon => icon.Popup && icon.Hint && icon.Required > 0)
            && services.SourceQueries == 1 && map.sprite == services.Sprites["fixture/map/13"] && row.EnoughGo.activeSelf,
            "Original item goals bind required counts/details, choose the first source map and retain last-item enough feedback");
        Require(npc.sprite == services.Sprites["fixture/npc"] && dark.sprite == npc.sprite && !row.NpcMeetStateSwitcher.State
            && meet.WaitMeetProgressText.myKey == "{0}/{1}" && services.Events.ItemListeners == 1,
            "Unmet publisher presentation retains its shared portrait, meeting progress and inventory subscription");
        int countUpdates = services.CountInfoUpdates; services.Events.UpdateItem(999);
        Require(services.CountInfoUpdates == countUpdates, "An unrelated inventory event does not refresh delegate goal icons");
        services.Events.Inventory[100] = 5; services.Events.UpdateItem(100);
        Require(services.CountInfoUpdates == countUpdates + 2 && services.Icons.Goals[0].Got,
            "An actual required-item event refreshes all original item-count hints");
        countUpdates = services.CountInfoUpdates; services.Events.UpdateItem(200);
        Require(services.CountInfoUpdates == countUpdates + 2 && services.MergeQueries > 0,
            "Recursive merge-material inventory events refresh the original target hints");
        task.Row.HighValue = true; row.Show(task);
        Require(row.TaskStyleSwitcher.State == TaskListLiteItemForDelegateTask.DelegateTaskStyleType.HighValue,
            "A high-value ordinary publisher retains the original high-value style");
        services.Definition.Star = true; services.Met = true; row.Show(task);
        Require(row.TaskStyleSwitcher.State == TaskListLiteItemForDelegateTask.DelegateTaskStyleType.StarGod
            && row.NpcMeetStateSwitcher.State && star.Widget.gameObject.activeSelf && Mathf.Approximately(star.Preview.fillAmount, .35f),
            "A met high-value StarGod uses the formal StarGod friendship display and actual pending friendship");
        services.Goal = TaskListLiteItemForDelegateTask.GoalType.Monster; row.Show(task);
        Require(row.GoalStateSwitcher.State == TaskListLiteItemForDelegateTask.GoalType.Monster
            && row.MonsterIcon.sprite == services.Sprites["fixture/monster/42"] && map.sprite == services.Sprites["fixture/map/14"]
            && !row.EnoughGo.activeSelf, "Monster targets use the original primary monster, first map and actual scalar progress");
        detail.onClick.Invoke(); claim.onClick.Invoke();
        Require(services.DelegateDetails == 1 && task.Submissions == 1, "Delegate detail and reward buttons dispatch their original distinct owners");
        jump.onClick.Invoke(); Require(services.Navigations == 1, "A monster goal uses the shared original navigation branch");
        services.Goal = TaskListLiteItemForDelegateTask.GoalType.Item; row.Show(task);
        services.Mergeable = 2; jump.onClick.Invoke();
        Require(services.Navigations == 2 && services.Confirm == null && services.MergeCalls == 0,
            "Insufficient merge materials follow the original locked-trading goto branch under the confirmed offline policy");
        services.Mergeable = 3; jump.onClick.Invoke();
        Require(services.MergedItem == 100 && services.MergedCount == 3 && services.Confirm != null && services.MergeCalls == 0,
            "Enough recursive merge materials open the original confirmation before any mutation");
        services.MergeSuccess = false; services.Confirm();
        Require(services.MergeCalls == 1 && services.HandIns == 0, "A failed original quick-merge request cannot trigger hand-in");
        services.MergeSuccess = true; services.Confirm();
        Require(services.MergeCalls == 2 && services.HandIns == 1, "Only successful quick merge continues through the common hand-in path");
        services.GoTo(); Require(services.Navigations == 3, "The original merge dialog goto callback navigates to the source");
        var sequence = new GameObject("Sequence outside pooled row").AddComponent<ListItemShowSequence>(); Set(sequence, "mIsAutoShow", false);
        row.SetListItemShowSequence(sequence);
        Require(!root.activeSelf && sequence.CanShow() && services.Events.ItemListeners == 0,
            "The original entrance sequence hides and queues the row, releasing active listeners");
        row.ClearListItemShowSequence(); Require(!sequence.CanShow(), "Returning a delegate row removes its queued entrance item");
        row.Show(); yield return null;
        Require(root.activeSelf && animation.isPlaying && services.Events.ItemListeners == 1,
            "The sequence show callback restores the original row and starts its serialized legacy animation");
        row.Hide(); Require(!root.activeSelf && !animation.isPlaying && services.Events.ItemListeners == 0,
            "The sequence hide callback stops the original animation and releases listeners");
        int returned = services.Icons.Returned; int loaded = services.Loaded; row.Clear();
        Require(services.Icons.Returned > returned && services.Released == 0,
            "Delegate Clear recycles target icons while retaining resource handles until the original destroy boundary");
        var listSteps = CheckDelegateListFromTemplate(root, services);
        while (listSteps.MoveNext()) yield return listSteps.Current;
        Object.Destroy(root); yield return null;
        Require(services.Released == services.Loaded && services.Events.ItemListeners == 0 && services.Friendship.Listeners == 0,
            "Destroying a reused delegate row releases every loaded resource and task/partner listener exactly once");
        foreach (var sprite in services.Sprites.Values) Object.Destroy(sprite);
        Object.Destroy(texture); Object.Destroy(clip); Object.Destroy(sequence.gameObject); yield return null;
    }
}
