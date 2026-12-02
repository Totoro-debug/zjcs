using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.HomeTaskCostUI;
using Zjcs.Official.HomeTaskHonorUI;
using Zjcs.Official.HomeTaskActivityUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.HomeTaskWindowUI;

// Controlled empty records exercise the complete recovered window and its
// service lifecycle. They do not claim production task data or transactions.
public sealed partial class HomeCurrencyWindowsNativeRunner
{
    IEnumerator CheckTaskPanelWindow()
    {
        int observers = 0, registrations = 0, rulesOpened = 0;
        object EventPort(MethodInfo method)
        {
            if (method.Name.StartsWith("add_")) { observers++; return null; }
            if (method.Name.StartsWith("remove_")) { observers--; Require(observers >= 0, "task window removes only owned observers"); return null; }
            throw new NotSupportedException("Unbound task-window event: " + method);
        }
        var player = DelegateDetailProbeProxy.Create<IHomeTaskPlayer>((method, args) => EventPort(method));
        object ListPort(MethodInfo method, object[] args)
        {
            switch (method.Name)
            {
                case "get_Player": return player;
                case "get_Tasks": return Array.Empty<PlayerTask>();
                default: throw new NotSupportedException("Unbound empty-list port: " + method);
            }
        }
        var usuallyList = DelegateDetailProbeProxy.Create<IHomeTaskListServices>(ListPort);
        var delegateList = DelegateDetailProbeProxy.Create<IHomeDelegateTaskListServices>(ListPort);
        GameObject rule = null;
        var panelPorts = DelegateDetailProbeProxy.Create<IHomeTaskPanelServices>((method, args) => {
            switch (method.Name)
            {
                case "get_Player": return player;
                case "IsTaskFunctionLimited": return false;
                case "TaskCount": return 0;
                case "get_DelegateRemainingCount": return 4;
                case "get_DelegateInitialCount": return 4;
                case "TaskTypeTitleKey": return "TaskType." + args[0];
                case "GetFullName": return ((GameObject)args[0]).name;
                case "DescribeTaskTypes": return string.Join(",", (TaskType[])args[0]);
                case "ShowRule":
                    Require((string)args[0] == "CommissionTaskRule", "native delegate rule target");
                    rulesOpened++; rule = new OfflineHomeTaskRuleWindow(windows).Show(); return null;
                default: throw new NotSupportedException("Unbound task-panel port: " + method);
            }
        });
        object RowPort(MethodInfo method, object[] args)
        {
            if (method.Name == "get_Player") return player;
            throw new NotSupportedException("Unexpected row in empty-record probe: " + method);
        }
        var cost = DelegateDetailProbeProxy.Create<IHomeTaskCostServices>((method, args) => {
            switch (method.Name)
            {
                case "get_Player": return player;
                case "GetTaskRemainCompleteCount": return 4;
                case "get_DelegateTaskAddCountItemId": return 117;
                default: throw new NotSupportedException("Unbound task cost: " + method);
            }
        });
        var activities = DelegateDetailProbeProxy.Create<IHomeTaskActivityServices>((method, args) => {
            switch (method.Name)
            {
                case "HasActivity": return false;
                case "get_OpenPiggyBank": return null;
                case "SubscribeAwardItemDisappear": case "SubscribePiggyBankUpdate": case "RegisterAwardHandler":
                    registrations++; return new TaskWindowLease(() => registrations--);
                default: return EventPort(method);
            }
        });
        var disabled = DelegateDetailProbeProxy.Create<IProfessionFunctionDisabledServices>((method, args) => {
            if (method.Name == "CheckFunctionDisabled") return false;
            return EventPort(method);
        });
        var audio = JObject.Parse(UnityEditor.AssetDatabase.LoadAssetAtPath<TextAsset>("Assets/HomeDelegateTaskDetailRuntimeValidation/task-window-fixture.json").text);
        var context = new OfflineHomeTaskWindowContext {
            Panel = panelPorts, UsuallyList = usuallyList, HonorList = usuallyList, DelegateList = delegateList,
            UsuallyRows = DelegateDetailProbeProxy.Create<IHomeTaskRowServices>(RowPort),
            DelegateRows = DelegateDetailProbeProxy.Create<IHomeDelegateTaskRowServices>(RowPort),
            HonorRows = DelegateDetailProbeProxy.Create<IHomeTaskHonorRowServices>(RowPort), Cost = cost, Activities = activities,
            NextEffectRandom = maximum => throw new NotSupportedException("No active activity requests presentation random values."),
            Sound = new TaskWindowSound(this, audio), Fonts = fonts,
            CurrencyCatalog = topBarAssets,
            BindCurrencyPlayer = (type, id) => {
                Require(type == PlayerItemType.DelegateTaskCost && id == 117, "source task currency maps to actual commission scroll 117");
                registrations++; return new TaskWindowLease(() => registrations--);
            },
            BindSharedControls = root => {
                foreach (var control in root.GetComponentsInChildren<FunctionDisabledInterceptor>(true)) control.Services = disabled;
            }
        };
        var taskAssets = OfflineHomeTaskWindowAssets.LoadDefault();
        Require(taskAssets.DelegateCostItemId == 117 && taskAssets.DelegateCostIcon, "verified original commission-scroll identity and icon");
        var window = new OfflineHomeTaskWindow(windows, key => key, taskAssets);
        var owner = windows.ShowQuickBuy(1).gameObject; yield return Open(owner);
        var ownerPopup = owner.GetComponent<WorldPopupWindow>();
        var bindControls = context.BindSharedControls;
        context.BindSharedControls = _ => throw new TaskWindowBindingFailure();
        bool failed = false;
        try { window.Show(context, TaskType.Delegate, ownerPopup.Canvas); }
        catch (TaskWindowBindingFailure) { failed = true; }
        finally { context.BindSharedControls = bindControls; }
        yield return null;
        Require(failed && observers == 0 && registrations == 0 && windows.WindowCount == 1,
            "preactivation binding failure releases currency and UI registrations without relying on OnDestroy of an inactive object");
        bool currencyRemoved = false;
        try { topBarAssets.ItemId(PlayerItemType.DelegateTaskCost); }
        catch (ArgumentOutOfRangeException) { currencyRemoved = true; }
        Require(currencyRemoved, "failed task-window construction removes its original scroll catalog registration");
        for (int iteration = 0; iteration < 2; iteration++)
        {
            var root = window.Show(context, TaskType.Delegate, ownerPopup.Canvas); yield return Open(root);
            var panel = root.GetComponent<TaskPanel>(); var taskPopup = popup;
            foreach (var component in root.GetComponentsInChildren<MonoBehaviour>(true).Where(value => value))
            {
                var serialized = new UnityEditor.SerializedObject(component); var property = serialized.GetIterator();
                while (property.Next(true))
                    if (property.propertyType == UnityEditor.SerializedPropertyType.ManagedReference && property.managedReferenceId >= 0)
                        Require(property.managedReferenceValue != null, "original managed state config resolves: " + component.GetType().Name + "." + property.propertyPath);
            }
            var resources = root.GetComponent<OfflineHomeTaskWindowResources>();
            Require(panel.ContainsCurrentTaskType(TaskType.Delegate) && panel.mDelegateTaskSubPanel.gameObject.activeInHierarchy,
                "requested delegate tab selects the original native delegate list");
            Require(windows.WindowCount == 2 && popup.Canvas.sortingOrder > ownerPopup.Canvas.sortingOrder,
                "complete task panel stacks above its preserved native owner");
            Require(panel.mDelegateTaskSubPanel.TitleText.Text.Contains("4"), "original delegate quota formats bound records");
            var inspected = new System.Collections.Generic.HashSet<GameObject>();
            foreach (var loop in root.GetComponentsInChildren<LoopScrollRectMulti>(true))
            {
                Require(loop.InstantiatePrefab != null, "original loop-scroll factory binds before TaskPanel.Awake initializes lists");
                foreach (var prefab in loop.DefaultPrefabSource.Prefabs.Where(value => value && inspected.Add(value)))
                {
                    var content = loop.InstantiatePrefab(prefab, loop.prefabSource.GetPoolRoot(), false);
                    Require(!content.activeInHierarchy, "native pooled content remains inactive during service injection");
                    foreach (var row in content.GetComponentsInChildren<BaseTaskListLiteItem>(true))
                        Require(ReferenceEquals(row.Services, row is TaskListLiteItemForDelegateTask ? context.DelegateRows : context.UsuallyRows),
                            "actual pooled original task row receives its section owner");
                    foreach (var row in content.GetComponentsInChildren<TaskListLiteItemForHonorTitleTask>(true))
                        Require(ReferenceEquals(row.Services, context.HonorRows), "actual pooled honor row receives its independent section owner");
                }
            }
            CaptureDelegateDetail("home-task-panel-delegate-" + iteration + ".png");
            foreach (var tab in panel.GetComponentsInChildren<TaskTab>(true).Where(value => value.gameObject.activeInHierarchy).ToArray())
            {
                var item = tab.GetComponent<WorldTabItem>();
                Canvas.ForceUpdateCanvases();
                var rect = (RectTransform)item.transform;
                var point = RectTransformUtility.WorldToScreenPoint(cameraUi, rect.TransformPoint(rect.rect.center));
                var pointer = new PointerEventData(events) { position = point, button = PointerEventData.InputButton.Left };
                var hits = new System.Collections.Generic.List<RaycastResult>(); events.RaycastAll(pointer, hits);
                Require(hits.Count > 0 && ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) == item.gameObject,
                    "native tab is the unobscured pointer target: " + tab.name);
                ExecuteEvents.Execute(item.gameObject, pointer, ExecuteEvents.pointerClickHandler); yield return null;
                Require(tab.TaskTypes.All(panel.ContainsCurrentTaskType), "native pointer switches original tab types");
            }
            panel.SwitchToTab(TaskType.Delegate); yield return null;
            Click(panel.mDelegateTaskSubPanel.RuleBtn); yield return Open(rule);
            Require(windows.WindowCount == 3 && popup.Canvas.sortingOrder > taskPopup.Canvas.sortingOrder,
                "native rule pointer opens above complete task panel");
            var ruleMask = canvas.GetComponentsInChildren<WorldWindowBlurMask>().Single(value => value.AttachWindow == popup);
            yield return new WaitForSeconds(.55f); Click(ruleMask.Button, new Vector2(5, 5)); yield return WaitClosed();
            Require(root && taskPopup.State == WorldPopupWindow.EState.Show, "closing rule returns to original task panel");
            active = root; popup = taskPopup;
            var back = root.GetComponentsInChildren<CloseWindowBtn>().Single(value => value.myButton.isActiveAndEnabled);
            Click(back.myButton); yield return WaitClosed();
            Require(observers == 0 && registrations == 0 && resources.HeldHandleCount == 0,
                "complete task window releases all task/activity/function observers and sprite resources");
            Require(owner && owner.activeInHierarchy && windows.WindowCount == 1, "task close restores unchanged owner");
        }
        Require(rulesOpened == 2, "reopened task panel dispatches one rule request per pointer");
        active = owner; popup = ownerPopup;
        Click(Field<Button>(owner.GetComponent<Zjcs.Official.HomeCurrencyWindowsUI.QuickBuyDialog>(), "mCancelBtn")); yield return WaitClosed();
    }
    sealed class TaskWindowLease : IDisposable
    {
        Action release; public TaskWindowLease(Action release) { this.release = release; }
        public void Dispose() { Require(release != null, "activity registration releases once"); var action = release; release = null; action(); }
    }
    sealed class TaskWindowBindingFailure : Exception { }
    sealed class TaskWindowSound : IProfessionSoundHost
    {
        readonly HomeCurrencyWindowsNativeRunner owner; readonly JObject proof; uint next;
        public TaskWindowSound(HomeCurrencyWindowsNativeRunner owner, JObject proof) { this.owner = owner; this.proof = proof; }
        public uint PostEvent(uint id, GameObject emitter)
        {
            var row = ((JObject)proof["audio"]).Properties().Select(value => value.Value).Single(value => (uint)value["event"]["id"] == id);
            owner.Post(Load<AudioClip>(row["pointer"]), emitter); return ++next;
        }
    }
}
