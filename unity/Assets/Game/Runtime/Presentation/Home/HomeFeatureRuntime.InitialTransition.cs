using System;
using System.Collections;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.StoryTransitions;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.World;
using Object = UnityEngine.Object;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private sealed partial class FurnitureStories
        {
            private GameObject initialTransition;

            internal void ExecuteInitialTransition(string type, Action completed, Action<string> failed)
            {
                var manager = EnsureMaskHost().Manager;
                if (type == "ShowBlackMaskNode")
                {
                    manager.Reset();
                    manager.PlayNoStoryColorMask(Color.black);
                    completed();
                    return;
                }
                if (type == "CloseBlackMaskNode")
                {
                    manager.CloseNoStoryColorMask();
                    completed();
                    return;
                }
                if (type != "PlayEnterGameTransitionNode") throw new NotSupportedException(type);
                CloseInitialTransition();
                manager.Reset();
                manager.SetInvisibleMask(true);
                manager.SetColorMask(Color.black);
                float deadline = Time.time + 10;
                var prefab = Resources.Load<GameObject>("StoryUI/Transitions/EnterGameStoryTransitionPanel");
                var binding = Resources.Load<TextAsset>("StoryUI/Transitions/bindings");
                if (!prefab || !binding) throw new InvalidOperationException("Original initial transition resources are unavailable.");
                var staging = new GameObject("Initial story transition injection", typeof(RectTransform));
                staging.SetActive(false);
                staging.transform.SetParent(home.hud.CanvasTransform, false);
                try
                {
                    initialTransition = Object.Instantiate(prefab, staging.transform, false);
                    initialTransition.AddComponent<NativeStoryWindowMetadata>().WindowType = (int)JObject.Parse(binding.text)["WindowType"];
                    var panel = initialTransition.GetComponent<EnterGameStoryTransitionPanel>();
                    // The shared UIBase parent lookup runs after activation in
                    // WindowManager. Injection still owns an inactive hierarchy.
                    var popup = initialTransition.GetComponent<WorldPopupWindow>();
                    if (!panel || !popup) throw new InvalidOperationException("Original initial transition controllers are unavailable.");
                    foreach (Canvas canvas in initialTransition.GetComponentsInChildren<Canvas>(true))
                        canvas.worldCamera = home.hud.Canvas.worldCamera;
                    initialTransition.SetActive(false);
                    initialTransition.transform.SetParent(home.hud.CanvasTransform, false);
                    home.hud.SetStoryUiPreserved(initialTransition, true);
                    initialTransition.SetActive(true);
                    popup.WindowName = "EnterGameStoryTransitionPanel";
                    int order = home.hud.Canvas.sortingOrder;
                    foreach (Canvas canvas in home.hud.Canvas.GetComponentsInChildren<Canvas>())
                        if (canvas.overrideSorting && Zjcs.Offline.PartnersUI.OfflineUiWindowLayers.ParticipatesInWindowStack(canvas)
                            && !canvas.transform.IsChildOf(initialTransition.transform))
                            order = Math.Max(order, canvas.sortingOrder);
                    popup.SetCanvasSortingOrder(order + 10);
                    // The original popup initialization callback removes the color
                    // mask before the native show clip reveals the same Home actor.
                    popup.OnShowing += _ => manager.CloseColorMask();
                    popup.Show();
                    StartRoutine(WaitInitialTransition(popup, deadline, completed, failed));
                }
                catch { CloseInitialTransition(); throw; }
                finally { Object.Destroy(staging); }
            }

            private IEnumerator WaitInitialTransition(WorldPopupWindow popup, float deadline, Action completed, Action<string> failed)
            {
                while (popup && popup.State == WorldPopupWindow.EState.Showing && Time.time < deadline)
                    yield return null;
                bool shown = popup && popup.State == WorldPopupWindow.EState.Show;
                CloseInitialTransition(); // Original node OnEnd closes the global window instantly.
                if (shown) completed();
                else failed("Original initial transition did not complete within its ten-second popup timeout.");
            }

            private void CloseInitialTransition()
            {
                if (!initialTransition) return;
                home.hud?.SetStoryUiPreserved(initialTransition, false);
                initialTransition.SetActive(false);
                Object.Destroy(initialTransition);
                initialTransition = null;
            }
        }
    }
}
