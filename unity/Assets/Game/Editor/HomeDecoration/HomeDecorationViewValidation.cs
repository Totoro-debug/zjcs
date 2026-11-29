using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.HomeCamera;
using Zjcs.Official.HomeDecorationUI;
using Zjcs.Official.HomeEntityCreation;
using Zjcs.Official.HomeUI;

[InitializeOnLoad]
public static class HomeDecorationViewValidation
{
    const string Active = "Zjcs.HomeDecorationViewValidation.Active";
    static HomeDecorationViewValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false)) {
                SessionState.SetFloat(Active + ".Deadline", (float)EditorApplication.timeSinceStartup + 180);
                new GameObject("Decoration view checks").AddComponent<HomeDecorationViewChecks>();
            }
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Active, false) && EditorApplication.timeSinceStartup >
                SessionState.GetFloat(Active + ".Deadline", float.MaxValue)) Finish(new TimeoutException("Decoration view validation timed out"));
        };
    }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_DECORATION_PROJECT");
        if (string.IsNullOrEmpty(project) || !Path.GetFullPath(Application.dataPath).Equals(
            Path.Combine(Path.GetFullPath(project), "Assets"), StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("Use the owning independent validation project");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true);
        SessionState.SetFloat(Active + ".Deadline", float.MaxValue);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Active, false);
        if (error == null) Debug.Log("HOME_DECORATION_VIEW_PASSED");
        else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class HomeDecorationCameraProbe : ICameraController
{
    public Action<Vector3> OnPosUpdated { get; set; }
    public Action<float> OnViewSizeUpdated { get; set; }
    Vector3 pos = new Vector3(2, 5, -10);
    float size = 7;
    public Vector3 GetViewPos() => pos;
    public void SetViewPos(Vector3 value, bool immediately = false) { pos = value; OnPosUpdated?.Invoke(value); }
    public float GetViewSize() => size;
    public void SetViewSize(float value, bool isZoom) { size = value; OnViewSizeUpdated?.Invoke(value); }
}
public sealed class HomeDecorationDragProbe : DragControllerBase { }

public sealed class HomeDecorationViewChecks : MonoBehaviour
{
    sealed class Services : ICameraControlManager, IInputOperationModule
    {
        public CameraControlBrain ControlBrain { get; private set; }
        public SafeAction<Vector3> ViewPosUpdated { get; } = new SafeAction<Vector3>();
        public SafeAction<float> ViewSizeUpdated { get; } = new SafeAction<float>();
        public int Hooks, Unhooks;
        readonly Dictionary<Type, Delegate> listeners = new Dictionary<Type, Delegate>();
        public void Init(CameraControlBrain brain) { ControlBrain = brain; }
        public void HookOnInput<T>(Action<T> callback) where T : IInputOperationResult { listeners.Add(typeof(T), callback); Hooks++; }
        public void UnhookOnInput<T>(Action<T> callback) where T : IInputOperationResult {
            if (!listeners.TryGetValue(typeof(T), out var previous) || !previous.Equals(callback))
                throw new Exception("Unhook must remove the original callback");
            listeners.Remove(typeof(T)); Unhooks++;
        }
        public void Zoom(float factor) { ((Action<OnGlobalZoomResult>)listeners[typeof(OnGlobalZoomResult)])(new OnGlobalZoomResult(Vector2.zero, factor)); }
    }
    int checks, errors;
    void Require(bool condition, string message) { if (!condition) throw new Exception(message); Debug.Log("VIEW_CHECK(" + (++checks) + "): " + message); }
    bool Near(float a, float b) => Mathf.Abs(a - b) < .001f;
    IEnumerator Start()
    {
        AudioListener.volume = 0; Application.runInBackground = true;
        Application.logMessageReceived += Observe;
        var steps = Check();
        while (true) {
            object current;
            try { if (!steps.MoveNext()) break; current = steps.Current; }
            catch (Exception error) { Application.logMessageReceived -= Observe; HomeDecorationViewValidation.Finish(error); yield break; }
            yield return current;
        }
        Application.logMessageReceived -= Observe;
        HomeDecorationViewValidation.Finish(errors == 0 ? null : new Exception("Unexpected view errors: " + errors));
    }
    void Observe(string message, string stack, LogType type) { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    IEnumerator WaitFor(Func<bool> condition)
    {
        double deadline = Time.realtimeSinceStartupAsDouble + 15;
        while (!condition() && Time.realtimeSinceStartupAsDouble < deadline) yield return null;
        Require(condition(), "Focus callback completes within its bounded animation wait");
    }
    IEnumerator Check()
    {
        var nativeConfig = Resources.Load<HomeViewControlConfig>("Home/Decoration/HomeViewControlConfig");
        Require(nativeConfig && nativeConfig.SkinViewControlData.ViewSizeMin == 4 && nativeConfig.SkinViewControlData.ViewSizeMax == 12
            && nativeConfig.SkinViewControlData.ViewBoundExtendOffset == new Vector3(35, 10, 0)
            && nativeConfig.SkinViewControlData.Horizontal && nativeConfig.SkinViewControlData.Vertical
            && nativeConfig.SkinViewControlData.ZoomFactor == 1, "Original config imports all skin view controls");
        Require(nativeConfig.FurnitureFocusDataDict.Count == 14 && nativeConfig.FurniturePhotoDataDict.Count == 14
            && nativeConfig.ThemeFocusDataDict.Count == 3 && nativeConfig.ThemePhotoDataDict.Count == 3
            && nativeConfig.EnvironmentFocusDataDict.Count == 1 && nativeConfig.EnvironmentPhotoDataDict.Count == 1,
            "Every original focus and photo dictionary entry survives Unity import");
        Require(Near(nativeConfig.FurnitureFocusDuration, .5f) && Near(nativeConfig.ThemeFocusDuration, .5f)
            && Near(nativeConfig.EnvironmentFocusDuration, .5f)
            && nativeConfig.TryGetFurnitureViewData(EFurniture.Bed, ViewDataType.Focus, out var nativeBed)
            && Near(nativeBed.Pos.x, 8.303846f) && Near(nativeBed.Pos.y, -1.39f) && Near(nativeBed.ViewSize, 4.5885253f),
            "The original bed focus data and animation durations load through the ported config");
        var scope = new GameObject("Inactive camera boundaries"); scope.SetActive(false);
        var brain = scope.AddComponent<CameraControlBrain>(); var services = new Services();
        brain.CameraControlManager = services; brain.InjectDependencies = value => { };
        services.Init(brain); brain.SetController<HomeDecorationCameraProbe>(true);
        var drag = scope.AddComponent<HomeDecorationDragProbe>();
        Bounds originalBounds = new Bounds(new Vector3(3, 4, 0), new Vector3(50, 60, 2));
        Bounds targetBounds = new Bounds(Vector3.zero, new Vector3(10, 12, 2));
        drag.Data = new DragControllerData { Horizontal = true, Vertical = false, BorderBounds = originalBounds, TargetBounds = targetBounds };
        var viewObject = new GameObject("Original view controller");
        var view = viewObject.AddComponent<HomeViewController>();
        view.CameraControlManager = services; view.InputOperationModule = services;
        var sliderObject = new GameObject("Original slider boundary", typeof(RectTransform), typeof(Slider));
        view.Slider = sliderObject.GetComponent<Slider>();
        var data = new HomeViewControlData { ViewSizeMin = 4, ViewSizeMax = 10, ZoomFactor = .2f,
            ViewBoundExtendOffset = new Vector3(2, 3, 0), Horizontal = false, Vertical = true };
        view.InitView(data, drag);
        Require(services.Hooks == 1 && Near(view.Slider.value, .3f), "Original slider normalization divides by ViewSizeMax");
        Require(drag.Data.BorderBounds.extents == targetBounds.extents + data.ViewBoundExtendOffset
            && !drag.Data.Horizontal && drag.Data.Vertical, "View initialization applies original extended bounds and drag axes");
        view.InitView(data, drag); Require(services.Hooks == 1, "Repeated initialization with the same config does not register twice");
        view.Slider.value = .75f; Require(Near(brain.GetViewSize(), 8.5f), "Slider change uses the original min plus range formula");
        services.Zoom(.5f); Require(Near(brain.GetViewSize(), 9.1f), "Global zoom applies the config sensitivity through the slider");
        services.Zoom(100); Require(Near(brain.GetViewSize(), 10), "Global zoom clamps to the maximum");
        services.Zoom(-100); Require(Near(brain.GetViewSize(), 4), "Global zoom clamps to the minimum");
        view.SetInteractable(false); services.Zoom(1);
        Require(!view.Slider.interactable && Near(brain.GetViewSize(), 4), "A disabled view rejects global zoom");
        int focused = 0; Vector3 target = new Vector3(8, 11, -10);
        view.FocusToTarget(target, 9, .15f, () => focused++); view.SetInteractable(true); services.Zoom(1);
        Require(!view.Slider.interactable && Near(brain.GetViewSize(), 4), "Focus animation blocks slider and global zoom");
        yield return WaitFor(() => focused == 1); yield return null;
        Require(focused == 1 && brain.GetViewPos() == target && Near(brain.GetViewSize(), 9) && view.Slider.interactable,
            "Real frame updates complete focus once and restore interaction");
        int returned = 0; view.BackOriginalDuration = .15f; view.BackOriginal(() => returned++);
        yield return WaitFor(() => returned == 1);
        Require(brain.GetViewPos() == new Vector3(2, 5, -10) && Near(brain.GetViewSize(), 7), "BackOriginal restores the captured camera state");
        view.ResetView();
        Require(services.Unhooks == 1 && drag.Data.BorderBounds == originalBounds && drag.Data.Horizontal && !drag.Data.Vertical,
            "Reset unhooks the exact input callback and restores drag bounds and axes");
        view.ResetView(); Require(services.Unhooks == 1, "Repeated reset has no duplicate unhook");
        view.InitView(data, drag); Require(services.Hooks == 2, "A reset controller can be initialized again");
        view.FocusToTarget(target, 9, 1, () => focused++); view.enabled = false;
        Require(services.Unhooks == 2 && brain.GetViewPos() == new Vector3(2, 5, -10) && Near(brain.GetViewSize(), 7),
            "Disabling during focus restores the camera immediately and releases input");
        var config = ScriptableObject.CreateInstance<HomeViewControlConfig>();
        var focus = new ViewData { Pos = target, ViewSize = 9 }; var photo = new ViewData { Pos = Vector3.zero, ViewSize = 6 };
        config.FurnitureFocusDataDict.Add(EFurniture.Bed, focus); config.FurniturePhotoDataDict.Add(EFurniture.Bed, photo);
        config.ThemeFocusDataDict.Add(HomeThemeType.House, focus); config.EnvironmentPhotoDataDict.Add(HomeEnvironmentType.Weather, photo);
        Require(config.TryGetFurnitureViewData(EFurniture.Bed, ViewDataType.Focus, out var found) && found == focus
            && config.TryGetFurnitureViewData(EFurniture.Bed, ViewDataType.Photo, out found) && found == photo,
            "Furniture focus and photo lookups use separate original dictionaries");
        Require(config.TryGetThemeViewData(HomeThemeType.House, ViewDataType.Focus, out found) && found == focus
            && config.TryGetEnvironmentViewData(HomeEnvironmentType.Weather, ViewDataType.Photo, out found) && found == photo,
            "Theme and environment use their original category dictionaries");
        Require(!config.TryGetThemeViewData(HomeThemeType.Ground, ViewDataType.Focus, out found) && found == null,
            "Missing original focus data returns false and null");
        Destroy(config); Destroy(viewObject); Destroy(sliderObject); Destroy(scope); yield return null;
        Debug.Log("HOME_DECORATION_VIEW_CHECKS=" + checks);
    }
}
