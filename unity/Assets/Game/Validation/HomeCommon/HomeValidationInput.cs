using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace Zjcs.Validation.HomeCommon
{
    // Dispatch through the actual raycast and event hierarchy inside the test process.
    public static class HomeValidationInput
    {
        public static IEnumerator WaitForLevelUpAnimation(Action<bool, string> require, float timeout = 60)
        {
            float deadline = Time.realtimeSinceStartup + timeout;
            float quietUntil = Time.realtimeSinceStartup + .5f;
            // Include queued notifications between successive player-loop frames.
            while (Time.realtimeSinceStartup < deadline) {
                if (UnityEngine.Object.FindObjectOfType<Zjcs.Official.HomeLevelUpUI.LevelUpNotifyTip>())
                    quietUntil = Time.realtimeSinceStartup + .5f;
                else if (Time.realtimeSinceStartup >= quietUntil) break;
                yield return null;
            }
            require(Time.realtimeSinceStartup >= quietUntil
                && !UnityEngine.Object.FindObjectOfType<Zjcs.Official.HomeLevelUpUI.LevelUpNotifyTip>(),
                "The original level-up notification finishes its animation before subsequent scene interaction.");
            yield return null;
        }

        private static bool TryVisiblePointer(Selectable control, out PointerEventData pointer, out GameObject hit)
        {
            pointer = null; hit = null;
            return control && control.IsInteractable() && TryVisiblePointer(control.gameObject, out pointer, out hit);
        }
        private static bool TryVisiblePointer(GameObject control, out PointerEventData pointer, out GameObject hit)
        {
            pointer = null; hit = null;
            if (!control || !control.activeInHierarchy) return false;
            Canvas.ForceUpdateCanvases();
            var rect = (RectTransform)control.transform; var canvas = control.GetComponentInParent<Canvas>();
            var camera = canvas && canvas.renderMode != RenderMode.ScreenSpaceOverlay ? canvas.worldCamera : null;
            var hits = new List<RaycastResult>();
            foreach (float x in new[] { .5f, .75f, .25f, .95f, .05f })
            foreach (float y in new[] { .5f, .75f, .25f, .95f, .05f }) {
                var local = rect.rect.min + Vector2.Scale(rect.rect.size, new Vector2(x, y));
                var data = new PointerEventData(EventSystem.current) {
                    position = RectTransformUtility.WorldToScreenPoint(camera, rect.TransformPoint(local)),
                    button = PointerEventData.InputButton.Left };
                hits.Clear(); EventSystem.current.RaycastAll(data, hits);
                if (hits.Count == 0 || ExecuteEvents.GetEventHandler<IPointerClickHandler>(hits[0].gameObject) != control) continue;
                data.pointerCurrentRaycast = hits[0];
                pointer = data; hit = hits[0].gameObject; return true;
            }
            return false;
        }

        public static bool IsVisibleToPointer(Selectable control) => TryVisiblePointer(control, out _, out _);
        public static bool IsVisibleToPointer(GameObject control) => TryVisiblePointer(control, out _, out _);

        public static void ClickVisible(GameObject control, Action<bool, string> require)
        {
            require(TryVisiblePointer(control, out var pointer, out var hit),
                "A visible point on the original event target receives the actual UI raycast: " + (control ? control.name : "null"));
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerDownHandler);
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerUpHandler);
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerClickHandler);
        }

        public static void ClickVisible(Selectable control, Action<bool, string> require)
        {
            require(TryVisiblePointer(control, out var pointer, out var hit),
                "A visible point on the original control receives the actual UI raycast: " + (control ? control.name : "null"));
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerDownHandler);
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerUpHandler);
            ExecuteEvents.ExecuteHierarchy(hit, pointer, ExecuteEvents.pointerClickHandler);
        }

        public static IEnumerator WaitUntilClickable(Selectable control, Action<bool, string> require, float timeout = 20)
        {
            float deadline = Time.realtimeSinceStartup + timeout;
            while (Time.realtimeSinceStartup < deadline) {
                if (TryVisiblePointer(control, out _, out _)) yield break;
                yield return null;
            }
            require(false, "The original control becomes visible to the actual UI raycast after its animation: " + (control ? control.name : "null"));
        }

        // Resolve again after each real scroll event: virtualized cells are reused.
        public static IEnumerator ScrollLoopIntoView(LoopScrollRect scroll, Func<Selectable> find, Action<bool, string> require)
        {
            require(scroll && scroll.viewport, "Target item belongs to an original loop-scroll viewport");
            float direction = (scroll.horizontal ? scroll.horizontalNormalizedPosition : scroll.verticalNormalizedPosition) > .5f ? 1 : -1;
            Vector2 previous = scroll.content.anchoredPosition;
            int stationary = 0;
            for (int step = 0; step < 120; step++) {
                if (TryVisiblePointer(find(), out _, out _)) yield break;
                var canvas = scroll.GetComponentInParent<Canvas>();
                var camera = canvas && canvas.renderMode != RenderMode.ScreenSpaceOverlay ? canvas.worldCamera : null;
                var target = find();
                if (target) {
                    var targetRect = (RectTransform)target.transform;
                    Vector3 local = scroll.viewport.InverseTransformPoint(targetRect.TransformPoint(targetRect.rect.center));
                    direction = scroll.horizontal ? (local.x > scroll.viewport.rect.center.x ? -1 : 1)
                        : (local.y < scroll.viewport.rect.center.y ? -1 : 1);
                }
                float amount = (scroll.horizontal ? scroll.viewport.rect.width : scroll.viewport.rect.height) * .8f;
                var data = new PointerEventData(EventSystem.current) {
                    position = RectTransformUtility.WorldToScreenPoint(camera, scroll.viewport.TransformPoint(scroll.viewport.rect.center)),
                    scrollDelta = scroll.horizontal ? new Vector2(amount * direction, 0) : new Vector2(0, amount * direction) };
                ExecuteEvents.Execute(scroll.gameObject, data, ExecuteEvents.scrollHandler);
                yield return null;
                Vector2 position = scroll.content.anchoredPosition;
                stationary = (position - previous).sqrMagnitude < .01f ? stationary + 1 : 0;
                if (stationary >= 2 || step % 12 == 11) { direction = -direction; stationary = 0; }
                previous = position;
            }
            require(false, "Simulated loop-scroll exposes the requested native item");
        }

        public static IEnumerator ScrollIntoView(Selectable control, Action<bool, string> require,
            Func<IEnumerator> captureFailure = null)
        {
            float deadline = Time.realtimeSinceStartup + 60;
            var scroll = control.GetComponentInParent<ScrollRect>();
            while (Time.realtimeSinceStartup < deadline)
            {
                Canvas.ForceUpdateCanvases();
                var rect = (RectTransform)control.transform;
                var canvas = control.GetComponentInParent<Canvas>();
                var camera = canvas.renderMode == RenderMode.ScreenSpaceOverlay ? null : canvas.worldCamera;
                var point = RectTransformUtility.WorldToScreenPoint(camera, rect.TransformPoint(rect.rect.center));
                var data = new PointerEventData(EventSystem.current) { position = point };
                var hits = new List<RaycastResult>();
                EventSystem.current.RaycastAll(data, hits);
                if (hits.Count > 0 && (hits[0].gameObject == control.gameObject || hits[0].gameObject.transform.IsChildOf(control.transform)))
                    yield break;
                require(scroll && scroll.viewport, "A clipped control belongs to its original scroll viewport");
                Vector3 local = scroll.viewport.InverseTransformPoint(rect.TransformPoint(rect.rect.center));
                Vector2 center = scroll.viewport.rect.center;
                data.position = RectTransformUtility.WorldToScreenPoint(camera, scroll.viewport.TransformPoint(scroll.viewport.rect.center));
                if (scroll.horizontal && !scroll.vertical)
                    data.scrollDelta = new Vector2(local.x > center.x ? -3 : 3, 0);
                else if (scroll.vertical && !scroll.horizontal)
                    data.scrollDelta = new Vector2(0, local.y < center.y ? -3 : 3);
                else
                {
                    Vector2 offset = (Vector2)local - center;
                    data.scrollDelta = Mathf.Abs(offset.x) > Mathf.Abs(offset.y)
                        ? new Vector2(offset.x > 0 ? -3 : 3, 0)
                        : new Vector2(0, offset.y < 0 ? -3 : 3);
                }
                ExecuteEvents.Execute(scroll.gameObject, data, ExecuteEvents.scrollHandler);
                for (int i = 0; i < 3; i++) yield return null;
            }
            if (captureFailure != null) yield return captureFailure();
            require(false, "Simulated scrolling must expose the control to the actual UI raycast: " + control.name);
        }

        public static Vector2 CenterPoint(Selectable control, Camera camera = null)
        {
            var rect = (RectTransform)control.transform;
            var canvas = rect.GetComponentInParent<Canvas>();
            if (!camera && canvas && canvas.renderMode != RenderMode.ScreenSpaceOverlay) camera = canvas.worldCamera;
            return RectTransformUtility.WorldToScreenPoint(camera, rect.TransformPoint(rect.rect.center));
        }

        public static void Click(Selectable control, Action<bool, string> require, Camera camera = null)
        {
            require(control && control.gameObject.activeInHierarchy && control.IsInteractable(),
                "Target UI control must be clickable: " + (control ? control.name : "null"));
            Canvas.ForceUpdateCanvases();
            var point = CenterPoint(control, camera);
            var pointer = new PointerEventData(EventSystem.current) { position = point, button = PointerEventData.InputButton.Left };
            var hits = new List<RaycastResult>();
            EventSystem.current.RaycastAll(pointer, hits);
            require(hits.Count > 0 && (hits[0].gameObject == control.gameObject || hits[0].gameObject.transform.IsChildOf(control.transform)),
                "Simulated pointer must hit " + control.name + " at " + point + "; hits=" + string.Join(",", hits.Take(5).Select(hit => hit.gameObject.name)));
            ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerDownHandler);
            ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerUpHandler);
            ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerClickHandler);
        }
    }
}
