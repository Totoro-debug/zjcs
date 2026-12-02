using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
using Zjcs.Official.HomeDelegateTaskDetailUI;
using Zjcs.Official.HomeTaskCostUI;
using Zjcs.Official.Partners;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.HomeTaskWindowUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.Progression;
using TaskUI = Zjcs.Official.HomeTaskUI;
using Object = UnityEngine.Object;

// These controlled task/transaction ports test native presentation and callback
// ownership only. They do not generate rewards or stand in for a saved task.
public static partial class HomeCurrencyWindowsNativeValidation
{
    const string DetailKey = "Zjcs.HomeDelegateTaskDetailNativeValidation";
    const string TaskWindowKey = "Zjcs.HomeTaskWindowNativeValidation";
    internal static bool DelegateDetailOnly => SessionState.GetBool(DetailKey, false);
    internal static bool TaskWindowOnly => SessionState.GetBool(TaskWindowKey, false);
    public static void RunDelegateDetail() { SessionState.SetBool(DetailKey, true); Run(); }
    public static void RunTaskWindow() { SessionState.SetBool(TaskWindowKey, true); RunDelegateDetail(); }
    static partial void AdditionalResult(ref string message)
    {
        if (!DelegateDetailOnly) return;
        SessionState.SetBool(DetailKey, false);
        if (TaskWindowOnly)
        {
            SessionState.SetBool(TaskWindowKey, false);
            message = "HOME_TASK_WINDOW_RUNTIME_PASSED: complete recovered TaskPanel, original pointer tabs, empty-record states, bound commission quota and scroll top bar, nested native rule, owner preservation, reopening, managed state types, window resources and task/activity/function observer release. Controlled records only; production task rows, navigation, transactions and Player acceptance remain required.";
            return;
        }
        message = "HOME_DELEGATE_TASK_DETAIL_RUNTIME_PASSED: actual original window/10608 figure/override animation, five native states, task condition and reward controls, pointer callbacks and success-only close, popup order, owner preservation, repeated opening, model handles/texture/subscription release. Actual saved material/duplicate/monster instances drive original descriptions, inventory display and committed scalar progress; cold profile restoration and all source definition text formatting checked. Complete native TaskPanel empty-record tabs, pooled row injection, commission scroll/quota, nested rule and lifecycle also checked. Task transactions, active production rows, met-NPC friendship and production/Player acceptance remain required.";
    }
}

public sealed partial class HomeCurrencyWindowsNativeRunner
{
    partial void SelectAdditionalExercise(ref IEnumerator exercise)
    { if (HomeCurrencyWindowsNativeValidation.DelegateDetailOnly) exercise = CheckDelegateDetail(); }

    IEnumerator CheckDelegateDetail()
    {
        var fixture = JObject.Parse(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "delegate-detail-fixture.json")));
        var words = ((JObject)fixture["texts"]).Properties().ToDictionary(value => value.Name, value => (string)value.Value);
        Func<string, string> text = key => words.TryGetValue(key, out var word) ? word : assets.Text(key);
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        cameraUi.transform.position = new Vector3(0, 0, -10);
        if (HomeCurrencyWindowsNativeValidation.TaskWindowOnly) { yield return CheckTaskPanelWindow(); yield break; }
        var actors = Resources.Load<PartnerNativeDetailActorAssets>("Partners/PartnerNativeDetailActorAssets");
        var presentationAssets = Resources.Load<PartnerNativeDetailPresentationAssets>("Partners/PartnerNativeDetailPresentationAssets");
        var config = new OfflinePartnerDetailConfiguration(OfficialPartnerAssetCatalog.LoadDefault(), OfficialPartnerGiftAssetCatalog.LoadDefault(), presentationAssets.Regions.text);
        var managerConfig = ScriptableObject.CreateInstance<AppearanceAssetManagerConfig>();
        using var manager = new AppearanceAssetManager(managerConfig, _ => new DetailRelease());
        var textures = new OfflinePartnerUiTextureResources(actors, manager);
        var previousTextures = ProfessionAppearanceTextureBindings.Current; ProfessionAppearanceTextureBindings.Current = textures;
        try
        {
            var live = new OfflinePartnerDetailLiveServices(actors, config.GetNpcInfo,
                id => config.TryGetFullBodyImagePath(id, PartnerFullBodyImageType.Live, out var path) ? path : null);
            var tips = new OfflinePartnerAdventureTipServices(presentationAssets, cameraUi, root => Object.Destroy(root));
            var presentation = new OfflinePartnerDetailPresentationServices(config, actors, presentationAssets, textures, live, tips,
                (_, __, ___, ____) => throw new NotSupportedException("Unused adventure tip port."));
            var figures = new OfflineHomeTaskNpcFigures(presentation, id => config.GetNpcInfo(id).FigureModelUI);
            var services = new DetailPorts(this, figures, config, fixture, text);
            var detail = new OfflineHomeDelegateTaskDetailWindow(windows, text);
            var owner = windows.ShowQuickBuy(1).gameObject; yield return Open(owner);
            var ownerPopup = owner.GetComponent<WorldPopupWindow>();
            var states = new[] { DelegateTaskDetailDialog.TaskStatus.Finished, DelegateTaskDetailDialog.TaskStatus.CanReceive,
                DelegateTaskDetailDialog.TaskStatus.HandIn, DelegateTaskDetailDialog.TaskStatus.GoTo, DelegateTaskDetailDialog.TaskStatus.Limit };
            for (int index = 0; index < states.Length; index++)
            {
                services.Current = states[index]; services.Pending = null;
                yield return Open(detail.Show(services.Task, services, ownerPopup.Canvas));
                var dialog = active.GetComponent<DelegateTaskDetailDialog>();
                var windowResources = active.GetComponent<OfflineHomeTaskWindowResources>();
                Require(windowResources && windowResources.HeldHandleCount > 0, "original publisher state sprites resolve within the owning window");
                Require(windows.WindowCount == 2 && owner.activeInHierarchy && popup.Canvas.sortingOrder > ownerPopup.Canvas.sortingOrder, "native detail stacks above and preserves its actual owner");
                Require(Field<WorldStateSwitcher<DelegateTaskDetailDialog.TaskStatus>>(dialog, "mStateSwitcher").State == states[index], "original status precedence: " + states[index]);
                Require(Field<WorldMultiLanguageText>(dialog, "mDescText").Text == string.Format(text("task_24397_desc"), 3, text("item_43072_name")), "original task description and required material formatting");
                Require(!Field<GameObject>(dialog, "mFriendshipContentSlot").activeSelf, "original unmet-publisher branch hides friendship without creating an NPC");
                var goal = Field<TaskUI.TaskGoal>(dialog, "mTaskGoal");
                Require(goal.ConditionItems.Single() is DelegateTaskConditionItem && goal.ConditionItems[0].GetComponentInChildren<TMP_Text>().text.Contains(text("item_43072_name")), "actual native delegate condition formats original progress text");
                var model = Field<Transform>(dialog, "mModelSlot").GetChild(0).gameObject;
                var actor = model.GetComponent<SkeletonGraphicProxy>().SkeletonGraphic.GetComponent<PartnerNativeUiActor>();
                Require(actor.AnimationState.GetCurrent(0).Animation.Name == "200/idle_01" && services.LiveHandles == 1, "actual original publisher model uses source animation and a live retained handle");
                Require(Vector3.Distance(model.transform.localScale, actors.LoadPrefab(config.GetNpcInfo(10608).FigureModelUI).transform.localScale) < .001f, "shared formal model preserves source scale");
                Require(model.GetComponentsInChildren<CanvasRenderer>().Any(renderer => renderer.GetMesh() && renderer.GetMesh().vertexCount > 0), "actual publisher produces native meshes");
                Require(Field<Transform>(dialog, "mAwardSlot").GetComponentsInChildren<ItemIcon>().Length == 1 && services.Borrowed == 1, "native detail owns its actual shared reward icon");
                Require(Field<Transform>(dialog, "mAwardSlot").GetComponentInChildren<ItemIcon>().IconSprite == Load<Sprite>(proof["currency_images"]["1"]["pointer"]), "window state-sprite scope preserves the actual original pooled reward icon");
                Canvas.ForceUpdateCanvases();
                foreach (var label in active.GetComponentsInChildren<TMP_Text>().Where(label => !string.IsNullOrEmpty(label.text)))
                    Require(label.font && label.font.sourceFontFile, "actual native labels receive source fonts before activation");
                CaptureDelegateDetail("home-delegate-detail-" + states[index] + ".png");
                if (states[index] == DelegateTaskDetailDialog.TaskStatus.CanReceive || states[index] == DelegateTaskDetailDialog.TaskStatus.HandIn)
                {
                    var button = Field<Button>(dialog, states[index] == DelegateTaskDetailDialog.TaskStatus.CanReceive ? "mReceiveBtn" : "mHandInBtn");
                    int previous = services.Requests; Click(button); yield return null;
                    Require(services.Requests == previous + 1 && services.Pending != null && active && popup.State == WorldPopupWindow.EState.Show, "native request keeps detail open until success callback");
                    services.Pending(); yield return WaitClosed();
                }
                else
                {
                    if (states[index] == DelegateTaskDetailDialog.TaskStatus.GoTo)
                    {
                        Click(Field<Button>(dialog, "mGotoBtn")); yield return null;
                        Require(services.Navigations == 1 && active && windows.WindowCount == 2, "original navigate pointer dispatch retains detail");
                    }
                    var mask = canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value => value.AttachWindow == popup);
                    yield return new WaitForSeconds(.55f); Click(mask.Button, new Vector2(5, 5)); yield return WaitClosed();
                }
                manager.Update();
                Require(windowResources.HeldHandleCount == 0, "native window destruction releases retained original state-sprite handles");
                Require(services.LiveHandles == 0 && services.Borrowed == 0 && services.Observers == 0 && textures.LoadedResourceTextureCount == 0, "detail close releases model handle, original textures, reward icon and task observers");
                Require(owner && ownerPopup.State == WorldPopupWindow.EState.Show && windows.WindowCount == 1, "detail close returns to unchanged native owner");
            }
            active = owner; Click(Field<Button>(owner.GetComponent<Zjcs.Official.HomeCurrencyWindowsUI.QuickBuyDialog>(), "mCancelBtn")); yield return WaitClosed();
            Require(services.Requests == 2 && services.Navigations == 1 && subscribers == 0 && borrowedIcons == 0, "native detail interactions and owner release finish once");
            yield return CheckSavedDelegateDescriptions(figures, config, fixture);
            yield return CheckTaskPanelWindow();
            yield return CheckSavedDelegateRows(figures, config, fixture);
            yield return CheckDelegateTaskItems();
            manager.Update();
            Require(textures.LoadedResourceTextureCount == 0, "saved-task native description windows release actual figure textures");
        }
        finally { ProfessionAppearanceTextureBindings.Current = previousTextures; }
    }

    void CaptureDelegateDetail(string name)
    {
        Canvas.ForceUpdateCanvases();
        RenderPipeline.SubmitRenderRequest(cameraUi, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
        var previous = RenderTexture.active; RenderTexture.active = target;
        var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
        pixels.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); pixels.Apply();
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), name), pixels.EncodeToPNG());
        RenderTexture.active = previous; Object.Destroy(pixels);
    }

    sealed class DetailRelease : IDisposable { public void Dispose() { } }
    sealed class DetailPorts : IHomeDelegateTaskDetailServices
    {
        readonly HomeCurrencyWindowsNativeRunner owner; readonly OfflineHomeTaskNpcFigures figures;
        readonly OfflinePartnerDetailConfiguration config; public readonly Func<string, string> text;
        public readonly DetailTask Task; public DelegateTaskDetailDialog.TaskStatus Current;
        public int Requests, Navigations, LiveHandles, Borrowed, Observers; public Action Pending;
        public TaskUI.IHomeTaskServices Tasks { get; } public IPartnerGiftUiServices Friendship { get; }
        public IHomeTaskCostServices Cost { get; }
        public DetailPorts(HomeCurrencyWindowsNativeRunner owner, OfflineHomeTaskNpcFigures figures, OfflinePartnerDetailConfiguration config, JObject fixture, Func<string, string> text, TaskUI.IHomeTaskPlayer actualPlayer = null)
        {
            this.owner = owner; this.figures = figures; this.config = config; this.text = text; Task = new DetailTask(this);
            var player = DelegateDetailProbeProxy.Create<TaskUI.IHomeTaskPlayer>((method, args) => {
                if (method.Name == "add_OnItemCountUpdate") { Observers++; return null; }
                if (method.Name == "remove_OnItemCountUpdate") { Observers--; return null; }
                throw new NotSupportedException(method.Name);
            });
            var conditions = DelegateDetailProbeProxy.Create<TaskUI.IHomeTaskConditions>((method, args) => {
                if (method.Name == "Register") { Observers++; return null; }
                if (method.Name == "Deregister") { Observers--; return null; }
                throw new NotSupportedException(method.Name);
            });
            var colors = DelegateDetailProbeProxy.Create<TaskUI.IHomeTaskGlobalColors>((method, args) => method.Name == "get_Value"
                ? new TaskUI.GlobalColors { EnoughColor = new Color(.4627451f, .4745098f, .09411765f, 1), LackColor = new Color(.9254902f, .3372549f, .3372549f, 1) } : throw new NotSupportedException(method.Name));
            Tasks = DelegateDetailProbeProxy.Create<TaskUI.IHomeTaskServices>((method, args) => method.Name switch {
                "get_Player" => actualPlayer ?? player, "get_Conditions" => conditions, "get_GlobalColors" => colors,
                "get_ItemIconManager" => null, "get_mMapInput" => null, "get_NavigateManager" => null,
                _ => throw new NotSupportedException(method.Name) });
            Cost = DelegateDetailProbeProxy.Create<IHomeTaskCostServices>((method, args) => method.Name switch {
                "get_Player" => player, "GetTaskRemainCompleteCount" => 4,
                _ => throw new NotSupportedException(method.Name) });
            var giftPlayer = DelegateDetailProbeProxy.Create<IPartnerGiftPlayer>((method, args) => method.Name == "GetNpcByClassId" ? null : throw new NotSupportedException(method.Name));
            Friendship = DelegateDetailProbeProxy.Create<IPartnerGiftUiServices>((method, args) => method.Name == "get_Player" ? giftPlayer : throw new NotSupportedException(method.Name));
            Require((int)fixture["task"]["ClassId"] == 24397 && (int)fixture["task"]["FinishCondition"]["Items"]["43072"] == 3 && (int)fixture["task"]["NpcFriendshipReward"]["10608"] == 240, "selected controlled task retains the current original definition");
        }
        public string Description(TaskUI.PlayerTask task) => string.Format(text("task_24397_desc"), 3, text("item_43072_name"));
        public int PublishNpcId(TaskUI.PlayerTask task) => 10608;
        public PartnerGiftNpcInfo NpcInfo(int id) => config.GetNpcInfo(id).Properties.Friendship;
        public NpcRoleType NpcRole(int id) => (NpcRoleType)NpcInfo(id).NpcRoleType;
        public IProfessionAssetOperation<GameObject> LoadNpcFigure(int id) { LiveHandles++; return new DetailHandle(this, figures.Load(id)); }
        public GameObject InstantiateNpcFigure(GameObject prefab, Transform parent) { Require(LiveHandles == 1, "model loads before creation"); return figures.Instantiate(prefab, parent); }
        public void InitializeNpcFigureAnimation(GameObject model, int id) => figures.InitializeAnimation(model, id);
        public bool TryFriendshipReward(TaskUI.PlayerTask task, int id, out int amount) { amount = 240; return id == 10608; }
        public bool IsFinished(TaskUI.PlayerTask task) => Current == DelegateTaskDetailDialog.TaskStatus.Finished;
        public bool CanHandIn(TaskUI.PlayerTask task) => Current != DelegateTaskDetailDialog.TaskStatus.GoTo && Current != DelegateTaskDetailDialog.TaskStatus.Limit;
        public bool IsHandInCondition(TaskUI.ICondition condition) => ReferenceEquals(condition, Task.Condition);
        public void HandIn(TaskUI.PlayerTask task, Action success) { Requests++; Pending = success; }
        public void Submit(TaskUI.PlayerTask task, long count, Action success) { Require(count == 1, "original detail submits one instance"); Requests++; Pending = success; }
        public IReadOnlyList<(int Key, long Value)> SortedRewards(TaskUI.PlayerTask task) => new[] { (1, 5L) };
        public ItemIcon GetRewardIcon(int id, Transform parent) { Borrowed++; return owner.GetIcon(owner.assets.Item(id), parent); }
        public void RecycleRewardIcon(ItemIcon icon) { Borrowed--; owner.RecycleIcon(icon); }
        public void Close(GameObject root) => owner.Close(root);
        sealed class DetailHandle : IProfessionAssetOperation<GameObject>
        {
            DetailPorts owner; readonly IProfessionAssetOperation<GameObject> inner;
            public DetailHandle(DetailPorts owner, IProfessionAssetOperation<GameObject> inner) { this.owner = owner; this.inner = inner; }
            public bool IsValid => inner.IsValid; public int Status => inner.Status; public GameObject Result => inner.Result;
            public event Action<IProfessionAssetOperation<GameObject>> Completed { add => throw new NotSupportedException(); remove => throw new NotSupportedException(); }
            public void Dispose() { Require(owner != null, "native model handle disposes once"); inner.Dispose(); owner.LiveHandles--; owner = null; }
        }
    }
    sealed class DetailTask : TaskUI.PlayerTaskDataWrap
    {
        readonly DetailPorts owner; readonly DetailInfo info; public readonly DetailCondition Condition;
        public DetailTask(DetailPorts owner) { this.owner = owner; Condition = new DetailCondition(owner); info = new DetailInfo(this); }
        public override long TaskId => -1; public override int TaskClassId => 24397; public override TaskUI.PlayerTaskDataWrap DataWrap => this; public override bool Pinned => false;
        public override TaskUI.TaskInfo Info() => info; public override bool IsCompletedState() => false; public override bool IsHandInItemsTask() => true;
        public override Dictionary<int, long> GetNeedHandInItemsDict() => new Dictionary<int, long> { { 43072, 3 } };
        public override bool CanGetReward(TaskUI.IHomeTaskPlayer player) => owner.Current == DelegateTaskDetailDialog.TaskStatus.CanReceive || owner.Current == DelegateTaskDetailDialog.TaskStatus.Finished;
        public override bool CanNavigate() => owner.Current != DelegateTaskDetailDialog.TaskStatus.Limit;
        public override void Navigate(TaskUI.IMapInputSupportHandlerProxy input, TaskUI.INavigateManager navigation, object context) { owner.Navigations++; }
        public override bool CanFinish(TaskUI.IHomeTaskPlayer player) => throw new NotSupportedException();
        public override void InitRewardIconWithProbability(TaskUI.IItemIconManager icons, Transform parent, List<TaskUI.ItemIcon> result) => throw new NotSupportedException();
        public override void Submit(TaskUI.IHomeTaskPlayer player, long count) => throw new NotSupportedException();
        public override bool ShouldShowCountdown() => false; public override TimeSpan? GetRemainTime() => null;
    }
    sealed class DetailInfo : TaskUI.TaskInfo
    {
        readonly DetailTask task; public DetailInfo(DetailTask task) { this.task = task; }
        public override TaskUI.ICondition DisplayCondition => null; public override TaskUI.ICondition FinishCondition => task.Condition;
        public override bool IsAllowTrace => true; public override bool ShowProgressBar => false; public override int Order => 10; public override bool AutoTracing => false;
        public override TaskUI.ITaskTraceTarget GetTaskTraceTarget() => throw new NotSupportedException();
    }
    sealed class DetailCondition : TaskUI.ICondition
    {
        readonly DetailPorts owner; public DetailCondition(DetailPorts owner) { this.owner = owner; }
        public override TaskUI.ConditionType Type => TaskUI.ConditionType.Other;
        public override bool IsMet(DataHub data) => false; public override bool IsMet(TaskUI.IHomeTaskPlayer player) => false;
        public override (long, long) GetProgress(DataHub data) => (0, 1);
        public override TaskUI.ConditionDescComponent GetDescComponent(DataHub data, object context, string met, string notMet)
            => new TaskUI.ConditionDescComponent { Key = "task_24397_progress", Args = new object[] { 0, 3, owner.text("item_43072_name") } };
    }
}

// Unused interface members fail explicitly, so a newly required production port
// cannot silently pass this native presentation fixture.
public class DelegateDetailProbeProxy : DispatchProxy
{
    Func<MethodInfo, object[], object> dispatch;
    public static T Create<T>(Func<MethodInfo, object[], object> dispatch) where T : class
    { var value = DispatchProxy.Create<T, DelegateDetailProbeProxy>(); ((DelegateDetailProbeProxy)(object)value).dispatch = dispatch; return value; }
    protected override object Invoke(MethodInfo method, object[] args) => dispatch(method, args);
}
