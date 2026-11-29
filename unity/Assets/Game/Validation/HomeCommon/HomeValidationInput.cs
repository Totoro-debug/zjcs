using System;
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
