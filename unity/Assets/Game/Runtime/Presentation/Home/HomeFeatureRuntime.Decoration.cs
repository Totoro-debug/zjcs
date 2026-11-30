using System;
using System.IO;
using UnityEngine;
using Zjcs.Offline.HomeDecorationUI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityBindings;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        internal sealed class DecorationScene : IOfflineHomeDecorationScene, IDisposable
        {
            readonly HomeFeatureRuntime home;
            readonly HomeHudView hud;
            readonly OfflineHomeDecorationResources resources;
            readonly DecorationPreview preview;
            readonly bool wasCameraDragEnabled;
            bool disposed;
            internal readonly HomeDecorationCameraScope Camera;
            internal OfflineHomeDecorationWindow Window;

            internal DecorationScene(HomeFeatureRuntime home, HomeHudView hud, OfflineHomeDecorationResources resources)
            {
                this.home = home; this.hud = hud; this.resources = resources;
                if (home.scene == null || home.storage == null || home.nativeSceneInput == null)
                    throw new InvalidOperationException("Open decoration inside the active native home scene.");
                resources.Catalog.BindSelectionRules(home.rules);
                preview = new DecorationPreview(home, resources.Catalog);
                wasCameraDragEnabled = home.input.CameraDragEnabled;
                home.input.CameraDragEnabled = false;
                try {
                    Camera = new HomeDecorationCameraScope(home.scene.Camera, home.scene.Root.transform,
                        home.nativeSceneInput, Path.Combine(home.slots.GetSlotDirectory(home.slotId), "camera-settings.json"));
                } catch { home.input.CameraDragEnabled = wasCameraDragEnabled; throw; }
            }
            public DragControllerBase CurrentDragController => Camera.Rig.CurrentDragController;
            public HomeViewControlConfig ViewControlConfig => Resources.Load<HomeViewControlConfig>("Home/Decoration/HomeViewControlConfig");
            public bool BloomEnabled => Camera.Bloom.BloomEnabled;
            public bool HasFurniture(Zjcs.Official.HomeUI.EFurniture type) => home.HasFurnitureForSkin((int)type);
            public void Preview(HomeSkinPreviewData data) => preview.Preview(data);
            public void SelectionSaved() => preview.SelectionSaved();
            public void SystemMessage(string key) => hud.ShowNotice(resources.Texts.Text(key));
            public void ForceExecuteBehaviour(string behaviour, HomeCharacterType kind, int id, bool isFinish)
            {
                if (kind != HomeCharacterType.Player || home.homePlayer?.Transform == null) return;
                if (isFinish) home.homePlayer.FinishForcedBehaviour(behaviour);
                else home.homePlayer.PlayStoryBehaviour(behaviour);
                // Absent actors are also ignored by the original command receiver.
                // The retained city scene does not yet instantiate its home pet.
            }
            public void SetHomeSceneUIActive(bool active) => home.SetNativeSceneUiActive(active);
            public void SetActiveUIVisible(UIBase owner, bool visible) => hud.SetDecorationUIVisible(owner, visible);
            public void SetShowTipDot(bool show)
            {
                if (home.partnerTipDots?.System is Zjcs.Official.PartnersUI.TipDotSystem tips) tips.SetShowTipDot(show);
            }
            public long BlockGameObjectInput() => home.nativeSceneInput.InputModule.Block(
                Zjcs.Official.HomeMainUiControls.InputOperationLayer.GameObjectInput);
            public void UnblockInput(long id) => home.nativeSceneInput.InputModule.Unblock(id);
            public bool IsFunctionLimit(FunctionType type) => hud.DecorationFunctionLimited(type);
            public void CloseWindow(GameObject owner) => Window?.Close(owner);
            internal void Tick() => Camera.Tick();
            public void Dispose()
            {
                if (disposed) return;
                disposed = true;
                try { if (home.storage != null) preview.Close(); }
                finally {
                    Camera.Dispose();
                    if (home.input != null) home.input.CameraDragEnabled = wasCameraDragEnabled;
                }
            }
        }
        internal DecorationScene CreateDecorationScene(HomeHudView hud, OfflineHomeDecorationResources resources)
            => new DecorationScene(this, hud, resources);
        internal OfflineHomeDecorationPanelServices CreateDecorationServices(OfflineHomeDecorationResources resources, DecorationScene scene)
            => new OfflineHomeDecorationPanelServices(resources.Catalog, slots, slotId, profile, session, rules, scene);
    }
}
