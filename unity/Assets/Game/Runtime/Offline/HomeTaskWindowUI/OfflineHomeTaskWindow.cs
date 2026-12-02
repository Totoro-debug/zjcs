using System;
using UnityEngine;
using UnityEngine.UI;
using TMPro;
using Zjcs.Official.WorldUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.HomeTaskActivityUI;
using Zjcs.Official.ActivityBattleUI;
using Zjcs.Official.HomeTaskHonorUI;
using Zjcs.Official.HomeTaskCostUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.PartnersUI;

namespace Zjcs.Offline.HomeTaskWindowUI
{
    // Complete original TaskPanel. Its original tab/list controllers own layout,
    // selection, pooling and refresh; this owner supplies services before Awake.
    public sealed class OfflineHomeTaskWindow
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly OfflineHomeTaskWindowAssets assets;
        readonly Func<string, string> localize;

        public OfflineHomeTaskWindow(OfflineHomeCurrencyWindows windows, Func<string, string> localize,
            OfflineHomeTaskWindowAssets assets = null)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.localize = localize ?? throw new ArgumentNullException(nameof(localize));
            this.assets = assets ? assets : OfflineHomeTaskWindowAssets.LoadDefault();
            if (!this.assets.Prefab || !this.assets.Prefab.GetComponent<TaskPanel>())
                throw new InvalidOperationException("Original task-panel controller is unavailable.");
        }

        string Text(string key)
        {
            string value = assets.Text(key);
            return value != key ? value : localize(key);
        }

        public GameObject Show(OfflineHomeTaskWindowContext context, TaskType? selectedType = null, Canvas stackingOwner = null)
        {
            if (context == null) throw new ArgumentNullException(nameof(context));
            context.RequireBound();
            return windows.Popup(assets.Prefab, Text, root => {
                var resources = root.AddComponent<OfflineHomeTaskWindowResources>();
                try
                {
                    resources.Configure(assets.Resources, context.NextEffectRandom);
                    resources.RetainForWindow(context.CurrencyCatalog.RegisterCurrencies(new[] {
                        new OfficialHomeTopBarAssetCatalog.Currency {
                            type = PlayerItemType.DelegateTaskCost, itemId = assets.DelegateCostItemId, icon = assets.DelegateCostIcon }
                    }));
                    resources.RetainForWindow(context.BindCurrencyPlayer(PlayerItemType.DelegateTaskCost, assets.DelegateCostItemId));
                    root.AddComponent<HomeHudResourceScope>().Loader = resources;
                    Action<GameObject> bind = null;
                    Func<GameObject, Transform, bool, GameObject> instantiate = (prefab, parent, world) =>
                        windows.InstantiateWindowContent(root, prefab, parent, world, content => bind(content));
                    bind = content => BindTree(content, context, resources, instantiate);
                    resources.RetainForWindow(OfflineUiBindingModule.Register(root.transform, new OfflineUiBindings {
                        Localize = Text,
                        Pool = (scope, prefab, parent, world) => instantiate(prefab, parent, world)
                    }));
                    bind(root);
                }
                catch { resources.Dispose(); throw; }
            }, root => {
                if (selectedType.HasValue) root.GetComponent<TaskPanel>().SwitchToTab(selectedType.Value);
            }, stackingOwner);
        }

        void BindTree(GameObject root, OfflineHomeTaskWindowContext context, OfflineHomeTaskWindowResources resources,
            Func<GameObject, Transform, bool, GameObject> instantiate)
        {
            if (!root || root.activeInHierarchy) throw new ArgumentException("Bind original task controls before activation.");
            foreach (var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
            {
                var font = text.GetComponent<TMP_Text>().font;
                if (!font || !font.sourceFontFile) throw new InvalidOperationException("Bind the original task label font before activation.");
                text.Localizer = Text;
                // This recovered font and its authored material share one atlas.
                // The general HUD's independently recovered default has another.
                text.FontProvider = () => font;
            }
            foreach (var loop in root.GetComponentsInChildren<LoopScrollRectMulti>(true)) loop.InstantiatePrefab = instantiate;
            foreach (var panel in root.GetComponentsInChildren<TaskPanel>(true)) panel.Services = context.Panel;
            foreach (var panel in root.GetComponentsInChildren<BaseTaskSubPanel>(true)) panel.Services = context.Panel;
            foreach (var list in root.GetComponentsInChildren<TaskPartialListForUsually>(true)) list.Services = context.UsuallyList;
            foreach (var list in root.GetComponentsInChildren<TaskPartialListForDelegateTask>(true)) list.Services = context.DelegateList;
            foreach (var list in root.GetComponentsInChildren<TaskPartialListForHonorTitleTask>(true)) list.Services = context.HonorList;
            foreach (var row in root.GetComponentsInChildren<BaseTaskListLiteItem>(true))
                row.Services = row is TaskListLiteItemForDelegateTask ? context.DelegateRows : context.UsuallyRows;
            foreach (var row in root.GetComponentsInChildren<TaskListLiteItemForHonorTitleTask>(true)) row.Services = context.HonorRows;
            foreach (var goal in root.GetComponentsInChildren<TaskGoal>(true)) {
                var row = goal.GetComponentInParent<BaseTaskListLiteItem>(true);
                goal.Services = row ? row.Services : context.UsuallyRows;
            }
            foreach (var condition in root.GetComponentsInChildren<TaskConditionItemBase>(true)) {
                var row = condition.GetComponentInParent<BaseTaskListLiteItem>(true);
                condition.Services = row ? row.Services : context.UsuallyRows;
            }
            foreach (var cost in root.GetComponentsInChildren<TaskCostAppointItem>(true)) cost.Services = context.Cost;
            foreach (var activity in root.GetComponentsInChildren<PiggyBankTaskActivitySlot>(true)) activity.Services = context.Activities;
            foreach (var activity in root.GetComponentsInChildren<PiggyBankTaskActivityContent>(true)) activity.Services = context.Activities;
            foreach (var activity in root.GetComponentsInChildren<ActivityPiggyBankStarEffectTaskDriver>(true)) activity.Services = context.Activities;
            foreach (var effect in root.GetComponentsInChildren<ActivityPiggyBankStarEffectContent>(true)) effect.ResourceLoader = resources;
            foreach (var text in root.GetComponentsInChildren<MultiFontTextMaterial>(true)) text.Configure(context.Fonts, resources.ImageLoader);
            foreach (var sound in root.GetComponentsInChildren<UIClickSound>(true)) sound.AkEvent.InstanceHost = context.Sound;
            foreach (var sound in root.GetComponentsInChildren<AkEvent>(true)) sound.data.InstanceHost = context.Sound;
            context.BindSharedControls(root);
        }
    }
}
