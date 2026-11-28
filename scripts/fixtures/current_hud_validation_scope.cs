using System;
using System.Collections;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Editor.Combat;
using Zjcs.Presentation.Combat;
using Object = UnityEngine.Object;

public static class CurrentHudValidationScopeRunner
{
    public static void CheckEditMode()
    {
        TMP_FontAsset[] fonts = null;
        var canvas = new GameObject("Edit-mode HUD scope", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
        try
        {
            var view = new OfficialBattleHudView(OfficialBattleHudCatalog.LoadDefault());
            var scope = OfficialBattleHudValidationScope.Bind(view, canvas.transform);
            MountEditMode(scope, canvas.transform);
            Require(scope.Context.Root != null, "Preview mounts the actual native module");
            fonts = MountedFonts(scope);
            scope.Context.Dispose();
            scope.Context.Dispose();
            Require(scope.Context.Root == null && scope.Context.MessageRoot == null, "Edit-mode disposal destroys both native views immediately");
            Require(fonts.All(font => font == null), "Explicit disposal releases dynamic font clones");
            var second = new OfficialBattleHudView(OfficialBattleHudCatalog.LoadDefault());
            var automatic = OfficialBattleHudValidationScope.Bind(second, canvas.transform);
            MountEditMode(automatic, canvas.transform);
            fonts = MountedFonts(automatic);
        }
        finally { Object.DestroyImmediate(canvas); }
        Require(fonts != null && fonts.Length > 0 && fonts.All(font => font == null),
            "Native preview font clones must not survive edit-mode scene disposal");
        Debug.Log("Native HUD edit-mode ownership passed: actual mount, idempotent disposal and no remaining font clones.");
    }

    public static IEnumerator Check()
    {
        TMP_FontAsset[] fonts = null;
        var canvas = new GameObject("Play-mode HUD scope", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
        var cameraObject = new GameObject("Preview timeline camera", typeof(Camera));
        var camera = cameraObject.GetComponent<Camera>();
        camera.enabled = false; camera.orthographic = true; camera.transform.position = new Vector3(0, 0, -10);
        var events = new GameObject("Scope injected pointer events", typeof(EventSystem));
        OfficialBattleHudValidationScope scope = null;
        try
        {
            var view = new OfficialBattleHudView(OfficialBattleHudCatalog.LoadDefault());
            scope = OfficialBattleHudValidationScope.Bind(view, canvas.transform);
            view.Mount(canvas.transform, camera);
            fonts = MountedFonts(scope);
            int start = Time.frameCount;
            while (Time.frameCount < start + 2) yield return null;
            var button = view.NativeSpeedRoot.transform.Find("Btn").GetComponent<Button>();
            ExecuteEvents.Execute(button.gameObject, new PointerEventData(events.GetComponent<EventSystem>())
                { button = PointerEventData.InputButton.Left }, ExecuteEvents.pointerClickHandler);
            Require(scope.Multiplier == 1, "Original click waits for the local operation callback");
            scope.Flush();
            Require(scope.Multiplier == 1.5f && scope.SuccessfulSwitches == 1, "Native preview changes the actual multiplier exactly once");
            canvas.SetActive(false); canvas.SetActive(true);
            yield return null;
            Require(scope.Multiplier == 1.5f, "Scene reactivation preserves its owned multiplier");
        }
        finally { Object.Destroy(canvas); Object.Destroy(events); Object.Destroy(cameraObject); }
        int disposed = Time.frameCount;
        while (Time.frameCount < disposed + 2) yield return null;
        Require(scope.Context.Root == null && fonts != null && fonts.Length > 0 && fonts.All(font => font == null),
            "Native views, scene services and font clones must be released with their owner");
        Debug.Log("Native HUD Play Mode ownership passed: original click, actual multiplier, reactivation and complete disposal.");
    }

    private static void MountEditMode(OfficialBattleHudValidationScope scope, Transform parent)
    {
        var renderer = new OfficialBattleHudRenderer(OfficialBattleHudCatalog.LoadDefault());
        var root = renderer.Create("main", parent);
        scope.Context.Mount(renderer.Find(scope.Context.SlotPath).transform, root.transform);
    }

    private static TMP_FontAsset[] MountedFonts(OfficialBattleHudValidationScope scope)
        => scope.Context.Root.GetComponentsInChildren<TMP_Text>(true).Concat(
            scope.Context.MessageRoot.GetComponentsInChildren<TMP_Text>(true)).Select(text => text.font).Distinct().ToArray();

    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }
}
