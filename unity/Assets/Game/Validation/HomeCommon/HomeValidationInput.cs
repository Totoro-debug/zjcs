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

        public static void Click(Selectable control, Action<bool, string> require, Camera camera = null)
        {
            require(control && control.gameObject.activeInHierarchy && control.IsInteractable(),
                "Target UI control must be clickable: " + (control ? control.name : "null"));
            Canvas.ForceUpdateCanvases();
            var rect = (RectTransform)control.transform;
            var canvas = rect.GetComponentInParent<Canvas>();
            if (!camera && canvas && canvas.renderMode != RenderMode.ScreenSpaceOverlay) camera = canvas.worldCamera;
            var point = RectTransformUtility.WorldToScreenPoint(camera, rect.TransformPoint(rect.rect.center));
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
