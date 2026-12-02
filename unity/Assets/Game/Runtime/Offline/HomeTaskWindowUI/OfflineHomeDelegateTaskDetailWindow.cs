using System;
using UnityEngine;
using Zjcs.Official.HomeDelegateTaskDetailUI;
using Zjcs.Official.HomeTaskUI;
using Zjcs.Official.HomeTaskCostUI;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeTaskUI;
using Zjcs.Offline.PartnersUI;

namespace Zjcs.Offline.HomeTaskWindowUI
{
    // The caller supplies the actual task/profile services. Common popup
    // ownership supplies native animation, masks, ordering, fonts and close.
    public sealed class OfflineHomeDelegateTaskDetailWindow
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly OfflineHomeTaskWindowAssets assets;
        readonly Func<string, string> localize;

        public OfflineHomeDelegateTaskDetailWindow(OfflineHomeCurrencyWindows windows,
            Func<string, string> localize, OfflineHomeTaskWindowAssets assets = null)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.localize = localize ?? throw new ArgumentNullException(nameof(localize));
            this.assets = assets ? assets : Resources.Load<OfflineHomeTaskWindowAssets>("Home/OfflineHomeDelegateTaskDetailAssets");
            if (!this.assets || !this.assets.Prefab || !this.assets.Texts || !this.assets.Resources
                || !this.assets.Prefab.GetComponent<DelegateTaskDetailDialog>())
                throw new InvalidOperationException("Original delegate-detail resources are unbound.");
        }

        string Text(string key)
        {
            string value = assets.Text(key);
            return value != key ? value : localize(key);
        }

        public GameObject Show(PlayerTask task, IHomeDelegateTaskDetailServices services, Canvas stackingOwner = null)
        {
            if (task == null || services == null || services.Tasks == null || services.Cost == null || services.Friendship == null)
                throw new ArgumentException("Bind the owning task/profile services before opening its detail.");
            return windows.Popup(assets.Prefab, Text, root => {
                var resources = root.AddComponent<OfflineHomeTaskWindowResources>();
                resources.Configure(assets.Resources);
                root.AddComponent<HomeHudResourceScope>().Loader = resources;
                root.GetComponent<DelegateTaskDetailDialog>().Services = services;
                foreach (var goal in root.GetComponentsInChildren<TaskGoal>(true)) goal.Services = services.Tasks;
                foreach (var condition in root.GetComponentsInChildren<TaskConditionItemBase>(true)) condition.Services = services.Tasks;
                foreach (var friendship in root.GetComponentsInChildren<NpcFriendshipLevelContent>(true)) friendship.Configure(services.Friendship);
                foreach (var cost in root.GetComponentsInChildren<TaskCostAppointItem>(true)) cost.Services = services.Cost;
                OfflineUiBindingModule.Register(root.transform, new OfflineUiBindings { Localize = Text });
            }, root => root.GetComponent<DelegateTaskDetailDialog>().Init(task), stackingOwner);
        }
    }
}
