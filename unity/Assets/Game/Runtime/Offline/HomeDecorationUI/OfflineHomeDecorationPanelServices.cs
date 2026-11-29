using System;
using UnityEngine;
using Zjcs.Offline.Home;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.HomeUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Offline.HomeDecorationUI
{
    // Scene-owned operations retain their actual camera, actors and input tokens.
    // The native window owns this scope and closes before its scene is released.
    public interface IOfflineHomeDecorationScene : IOfflineHomeDecorationPresentation
    {
        DragControllerBase CurrentDragController { get; }
        HomeViewControlConfig ViewControlConfig { get; }
        bool BloomEnabled { get; }
        void ForceExecuteBehaviour(string behaviour, HomeCharacterType kind, int id, bool isFinish);
        void SetHomeSceneUIActive(bool active);
        void SetActiveUIVisible(UIBase owner, bool visible);
        void SetShowTipDot(bool show);
        long BlockGameObjectInput();
        void UnblockInput(long blockId);
        bool IsFunctionLimit(FunctionType type);
        void CloseWindow(GameObject owner);
    }

    public sealed class OfflineHomeDecorationPanelServices : OfflineHomeDecorationContentServices, IHomeDecorationPanelServices
    {
        readonly IOfflineHomeDecorationScene scene;
        readonly IDisposable subscription;
        bool inventoryDirty;
        public OfflineHomeDecorationPanelServices(OfflineHomeDecorationCatalog catalog, ProfileSlotCatalog slots, string slotId,
            OfflineMainlineProgressSession profile, OfflineHomeIncomeSession home, OfficialHomeRules rules, IOfflineHomeDecorationScene scene)
            : base(catalog, profile, home, rules, scene)
        {
            this.scene = scene;
            subscription = OfflinePlayerSessionNotifications.Subscribe(slots, slotId, () => inventoryDirty = true);
        }
        public DragControllerBase CurrentDragController => scene.CurrentDragController;
        public HomeViewControlConfig ViewControlConfig => scene.ViewControlConfig;
        public bool BloomEnabled => scene.BloomEnabled;
        public void ForceExecuteBehaviour(string behaviour, HomeCharacterType kind, int id = 0, bool isFinish = false)
            => scene.ForceExecuteBehaviour(behaviour, kind, id, isFinish);
        public void SetHomeSceneUIActive(bool active) => scene.SetHomeSceneUIActive(active);
        public void SetActiveUIVisible(UIBase owner, bool visible) => scene.SetActiveUIVisible(owner, visible);
        public void SetShowTipDot(bool show) => scene.SetShowTipDot(show);
        public long BlockGameObjectInput() => scene.BlockGameObjectInput();
        public void UnblockInput(long blockId) => scene.UnblockInput(blockId);
        public bool IsFunctionLimit(FunctionType type) => scene.IsFunctionLimit(type);
        public void CloseWindow(GameObject owner) => scene.CloseWindow(owner);
        public override void LateUpdate()
        {
            if (inventoryDirty) { inventoryDirty = false; Synchronize(); }
            base.LateUpdate();
        }
        public override void Dispose() { subscription.Dispose(); base.Dispose(); }
    }
}
