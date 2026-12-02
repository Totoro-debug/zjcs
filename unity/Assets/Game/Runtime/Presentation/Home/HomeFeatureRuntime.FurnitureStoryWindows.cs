using System;
using System.Collections;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using UnityEngine.Events;
using Zjcs.Official.HomeCartWindowsUI;
using Zjcs.Offline.HomeStoryDialog;
using Zjcs.Offline.Story;
using Zjcs.Presentation.World;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private sealed partial class FurnitureStories
        {
            private IEnumerator windowWait;
            private FurnitureCartHangUpItem unlockingCartItem;
            private UnityAction cartUnlockClicked;
            private Action cartUnlockRefreshed;

            private bool TryExecuteWindowWaitNode(HomeFurnitureStoryGraph.Node node, Action<int?> completed)
            {
                var data = node.Data;
                switch (node.Type)
                {
                    case "ShowFullMaskNode":
                        CreateStoryUi().ShowFullMask();
                        completed(null);
                        return true;
                    case "WaitWindowOpenedNode":
                    case "WaitWindowClosedNode":
                        bool opened = node.Type == "WaitWindowOpenedNode";
                        bool needMask = opened && (int?)data["NeedMask"] == 1;
                        StartWindowWait(CreateStoryUi().WaitWindow(
                            (string)data["WindowPrefab"]?["mWindowPath"], opened, needMask ? 10 : -1,
                            opened && (int?)data["NeedResetMask"] == 1, needMask), () => completed(null));
                        return true;
                    case "ClickBtnNode":
                        StartWindowWait(CreateStoryUi().WaitClick((string)data["StoryUIKey"],
                            ((int?)data["WaitRegister"] ?? 1) != 0, (int?)data["EndOnUnregister"] == 1,
                            (int?)data["ClickTimes"] ?? 1, needMask: (int?)data["NeedMask"] == 1,
                            maskSetting: ReadMaskSetting(data["ButtonMaskSet"])), () => completed(null));
                        return true;
                    case "MaskHeapCartItemUnlockButtonNode":
                        StartWindowWait(WaitCartUnlocks(data), () => completed(null));
                        return true;
                    case "WearSkillNode":
                        StartWindowWait(WaitWearSkills(data), () => completed(null));
                        return true;
                    case "HomeToMapNode":
                        StartWindowWait(WaitHomeToMap(data), () => completed(null));
                        return true;
                    case "SelectFirstEquipNode":
                        StartWindowWait(WaitSelectFirstEquipment(data), () => completed(null));
                        return true;
                    default: return false;
                }
            }

            private StoryUiModule CreateStoryUi()
            {
                if (home.hud?.CanvasTransform == null || home.NativeStorageStoryNodes == null)
                    throw new InvalidOperationException("Original Home story window context is unavailable.");
                var windows = new NativeStoryUiBindings(home.hud.CanvasTransform);
                return new StoryUiModule(path => home.hud.FindCharacterStoryWindow(path) ?? windows.FindWindow(path),
                    home.NativeStorageStoryNodes, EnsureMaskHost().Manager);
            }

            private void StartWindowWait(IEnumerator wait, Action completed)
            {
                // Original UniTask nodes subscribe synchronously before their
                // first await, so an already visible button cannot lose a click.
                windowWait = wait;
                bool pending;
                try { pending = wait.MoveNext(); }
                catch { ClearWindowWaitSubscriptions(); throw; }
                if (pending) StartRoutine(ContinueWindowWait(wait, completed));
                else
                {
                    ClearWindowWaitSubscriptions();
                    completed();
                }
            }

            private IEnumerator ContinueWindowWait(IEnumerator wait, Action completed)
            {
                try { do { yield return wait.Current; } while (wait.MoveNext()); }
                finally
                {
                    if (ReferenceEquals(windowWait, wait)) windowWait = null;
                    (wait as IDisposable)?.Dispose();
                }
                completed();
            }

            // MaskHeapCartItemUnlockButtonNode: wait for both the click and the
            // original item's refresh callback before resolving the next item.
            private IEnumerator WaitCartUnlocks(JObject data)
            {
                FurnitureCartDialog dialog = home.hud?.NativeCartWindows?.Cart;
                if (!dialog) throw new InvalidOperationException("Original FurnitureCartDialog is not open.");
                var manager = EnsureMaskHost().Manager;
                manager.Reset();
                int count = 0, limit = (int?)data["MaskCount"] ?? 0;
                try
                {
                    while (true)
                    {
                        var item = dialog.GetActiveUnlockButtonItems()?.FirstOrDefault();
                        if (!item) break;
                        bool clicked = false, refreshed = false;
                        unlockingCartItem = item;
                        cartUnlockClicked = () => clicked = true;
                        cartUnlockRefreshed = () => refreshed = true;
                        item.UnlockBtn.onClick.AddListener(cartUnlockClicked);
                        item.OnRefreshFinish += cartUnlockRefreshed;
                        manager.OpenRectMask(item.UnlockBtn, ReadMaskSetting(data["UnlockButtonMaskSet"]));
                        while (!clicked) yield return null;
                        item.UnlockBtn.onClick.RemoveListener(cartUnlockClicked);
                        manager.CloseRectMask();
                        manager.SetColorMask();
                        while (!refreshed) yield return null;
                        ClearCartUnlockSubscriptions();
                        manager.CloseColorMask();
                        if (limit > 0 && ++count >= limit) break;
                    }
                }
                finally
                {
                    ClearCartUnlockSubscriptions();
                    manager.CloseRectMask();
                    manager.CloseColorMask();
                }
            }

            private void ClearCartUnlockSubscriptions()
            {
                if (unlockingCartItem)
                {
                    if (cartUnlockClicked != null) unlockingCartItem.UnlockBtn.onClick.RemoveListener(cartUnlockClicked);
                    if (cartUnlockRefreshed != null) unlockingCartItem.OnRefreshFinish -= cartUnlockRefreshed;
                }
                unlockingCartItem = null;
                cartUnlockClicked = null;
                cartUnlockRefreshed = null;
            }

            private void ClearWindowWaitSubscriptions()
            {
                var wait = windowWait;
                windowWait = null;
                (wait as IDisposable)?.Dispose();
                ClearCartUnlockSubscriptions();
            }
        }
    }
}
