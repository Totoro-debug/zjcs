using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.Partners;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

public sealed partial class HomeTaskPanelValidationDriver
{
    sealed class FriendshipServices : IPartnerRosterUiServices
    {
        public readonly NpcRosterItem Npc = new NpcRosterItem { NpcClassId = 101, FriendshipLevel = 1, FriendshipExp = 20 };
        public bool MainPlayerAvailable => true;
        public bool IsNormalNpcDisabled => throw new NotSupportedException();
        public bool CanPinNpc => throw new NotSupportedException();
        public int MetNpcCount => throw new NotSupportedException();
        public event Action<int, NpcMeetType> NpcAdded;
        public event Action<int, bool> NpcCollectedChanged;
        public event Action<int> NpcRemoved;
        public event Action<int> NpcFriendshipUpdated;
        public int Listeners => NpcFriendshipUpdated?.GetInvocationList().Length ?? 0;
        public void UpdateNpc(int id) => NpcFriendshipUpdated?.Invoke(id);
        public IReadOnlyList<NpcRosterItem> NpcRoster(bool all) => throw new NotSupportedException();
        public NpcRosterItem GetNpc(int id) => id == Npc.NpcClassId ? Npc : null;
        public PartnerNpcDefinition GetDefinition(int id) => throw new NotSupportedException();
        public NpcMeetStatus MeetStatusOf(int id) => throw new NotSupportedException();
        public PartnerMeetProgress? MeetProgress(int id) => throw new NotSupportedException();
        public bool HasItemDefinition(int id) => throw new NotSupportedException();
        public int FriendshipMaxLevel(int id) => 3;
        public long FriendshipExp(int id, int level) => (level - 1) * 100;
        public IProfessionAssetOperation<Sprite> LoadSprite(string path) => throw new NotSupportedException();
        public void BindNpcTipDot(TipDotNodeLinker linker, int id) => throw new NotSupportedException();
        public void PostSound(AudioClip sound, GameObject owner) => throw new NotSupportedException();
        public System.Threading.Tasks.Task<bool> MeetNpc(int id) => throw new NotSupportedException();
        public void ShowFriendshipLevelUp(NpcRosterItem npc, long oldExp, int oldLevel) => throw new NotSupportedException();
        public void ShowExclusiveGift(int id, Component owner) => throw new NotSupportedException();
        public void ShowNpcDetails(List<NpcRosterItem> npcs, int index) => throw new NotSupportedException();
        public void ShowError(int code) => throw new NotSupportedException();
    }
    sealed class FriendshipView
    {
        public NpcFriendshipLevelShow Widget;
        public Image Filled, Preview;
        public WorldMultiLanguageText Level, Added;
        public State Maximum, PreviewState;
    }
    FriendshipView FriendshipNode(string name, Transform parent, FriendshipServices services)
    {
        var node = Node(name, parent); node.SetActive(false);
        var view = new FriendshipView { Widget = node.AddComponent<NpcFriendshipLevelShow>() };
        view.Widget.Configure(services);
        view.Filled = Node("Filled", node.transform).AddComponent<Image>();
        view.Preview = Node("Preview", node.transform).AddComponent<Image>();
        view.Level = Text("Level", node.transform, ""); view.Added = Text("Added", node.transform, "");
        view.Maximum = new State(); view.PreviewState = new State();
        Set(view.Widget, "mFilledImages", new List<Image> { view.Filled });
        Set(view.Widget, "mPreviewImages", new List<Image> { view.Preview });
        Set(view.Widget, "mLevelText", view.Level); Set(view.Widget, "mPreviewExpText", view.Added);
        Set(view.Widget, "mMaxLevelStateSwitcher", WorldStateSwitcher<bool>.FromBindings(node, new[] { view.Maximum }));
        Set(view.Widget, "mPreviewStateSwitcher", WorldStateSwitcher<NpcFriendshipLevelShow.PreviewState>.FromBindings(node, new[] { view.PreviewState }));
        return view;
    }
    IEnumerator CheckWidgets()
    {
        var root = new GameObject("Original task widget fixture", typeof(RectTransform));
        var title = Node("Original category title", root.transform).AddComponent<TaskListTitleItem>();
        title.Icon = Node("Icon", title.transform).AddComponent<Image>(); title.TitleText = Text("Title", title.transform, "");
        title.ColorDict = new MonoDictionary<TaskType, Color> { [TaskType.Main] = Color.red, [TaskType.Daily] = Color.green };
        Set(title, "mDefaultColor", Color.blue);
        title.Show(TaskType.Main);
        Require(title.Icon.color == Color.red && title.TitleText.myKey == "TaskType.Main", "The original category title uses its configured color and enum language key");
        title.Show(TaskType.Daily);
        Require(title.Icon.color == Color.green && title.TitleText.myKey == "TaskType.Daily", "Reusing the title refreshes both its language key and color");
        title.Show(TaskType.Branch);
        Require(title.Icon.color == Color.blue && title.TitleText.myKey == "TaskType.Branch", "An unconfigured original task category uses its serialized default color");
        Require(typeof(TaskPartialListForUsually).BaseType == typeof(TaskPartialList<TaskListTitleItem, TaskListLiteItemForUsually>)
            && typeof(DelegateTaskScrollRect).BaseType == typeof(LoopVerticalScrollRectMulti), "The native prefab task list and delegate scroll retain their original concrete generic types");
        var services = new FriendshipServices();
        var normal = FriendshipNode("Normal friendship", root.transform, services);
        var star = FriendshipNode("StarGod friendship", root.transform, services);
        var group = root.AddComponent<NpcFriendshipLevelShowGroup>();
        Set(group, "mLevelShowDict", new MonoDictionary<FriendshipShowStyle, NpcFriendshipLevelShow>
            { [FriendshipShowStyle.Normal] = normal.Widget, [FriendshipShowStyle.StarGod] = star.Widget });
        var objects = new WorldStateGameObjectData { GoConfig = new List<WorldStateGameObjectData.StateGameObjectKV>
            {
                new WorldStateGameObjectData.StateGameObjectKV { State = 0, GameObjects = new List<GameObject> { normal.Widget.gameObject } },
                new WorldStateGameObjectData.StateGameObjectKV { State = 1, GameObjects = new List<GameObject> { star.Widget.gameObject } }
            } };
        Set(group, "mLevelShowStates", WorldStateSwitcher<FriendshipShowStyle>.FromBindings(root,
            new IWorldStateConfig[] { WorldStateGameObjectConfig.FromBindings(objects) }));
        group.Init(FriendshipShowStyle.Normal, 101, 20, 1, 15);
        Require(normal.Widget.gameObject.activeSelf && !star.Widget.gameObject.activeSelf && services.Listeners == 1,
            "The original friendship group selects only the normal formal partner widget");
        Require(Mathf.Approximately(normal.Filled.fillAmount, .2f) && Mathf.Approximately(normal.Preview.fillAmount, .35f)
            && normal.Level.myKey == "{0}" && normal.Added.myKey == "+{0}" && normal.PreviewState.Value == 1,
            "The reused partner widget displays actual friendship progress and added-friendship preview");
        group.Init(FriendshipShowStyle.StarGod, 101, 190, 2, 30);
        Require(!normal.Widget.gameObject.activeSelf && star.Widget.gameObject.activeSelf && services.Listeners == 1
            && Mathf.Approximately(star.Filled.fillAmount, .9f) && star.Preview.fillAmount == 1,
            "Switching to StarGod releases the former subscription and clamps preview only through the native Image");
        services.Npc.FriendshipExp = 200; services.Npc.FriendshipLevel = 3; services.UpdateNpc(999);
        Require(star.Maximum.Value == 0 && star.PreviewState.Value == 1, "A different NPC's friendship event leaves the current display intact");
        services.UpdateNpc(101);
        Require(star.Maximum.Value == 1 && star.PreviewState.Value == 2 && star.Filled.fillAmount == 1,
            "Actual NPC friendship updates retain the original maximum-level and pending-reward state");
        group.Init(FriendshipShowStyle.StarGod, 101, 150, 2);
        Require(star.PreviewState.Value == 0 && services.Listeners == 1, "Rebinding without pending friendship hides the preview and retains one listener");
        root.SetActive(false);
        Require(services.Listeners == 0, "Closing the task friendship group releases all formal partner listeners");
        root.SetActive(true); yield return null;
        Require(services.Listeners == 1 && star.Maximum.Value == 0, "Reopening restores the selected formal widget without accumulating listeners");
        Object.Destroy(root); yield return null;
        Require(services.Listeners == 0, "Destroying the original task widgets leaves no partner callbacks");
    }
}
