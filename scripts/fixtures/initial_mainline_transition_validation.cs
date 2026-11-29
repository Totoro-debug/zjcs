using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.UI;
using Zjcs.Official.StoryTransitions;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class InitialMainlineTransitionValidation
{
    const string Key = "Zjcs.InitialMainlineTransitionValidation.Active";
    static InitialMainlineTransitionValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Original initial transition validation").AddComponent<InitialMainlineTransitionRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Original initial transition exceeded its deadline"));
        };
    }

    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if (!Path.GetFullPath(Application.dataPath).StartsWith(work + Path.DirectorySeparatorChar))
            throw new InvalidOperationException("Owned isolated Unity project required");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 120);
        EditorApplication.EnterPlaymode();
    }

    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error != null) Debug.LogException(error);
        else Debug.Log("INITIAL_MAINLINE_TRANSITION_PASSED: original hierarchy, image and alpha clip, shared popup timing, actual camera frames, close and reopen.");
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class InitialMainlineTransitionRunner : MonoBehaviour
{
    Exception loggedError;
    void OnEnable() => Application.logMessageReceived += OnLog;
    void OnDisable() => Application.logMessageReceived -= OnLog;
    void OnLog(string message, string stack, LogType type)
    {
        if (loggedError == null && (type == LogType.Error || type == LogType.Exception || type == LogType.Assert))
            loggedError = new InvalidOperationException(message + "\n" + stack);
    }

    IEnumerator Start()
    {
        IEnumerator test = Check();
        while (true)
        {
            object next;
            try { if (!test.MoveNext()) break; next = test.Current; }
            catch (Exception error) { InitialMainlineTransitionValidation.Finish(error); yield break; }
            yield return next;
        }
        InitialMainlineTransitionValidation.Finish(loggedError);
    }

    IEnumerator Check()
    {
        AudioListener.volume = 0;
        Application.runInBackground = true;
        GraphicsSettings.defaultRenderPipeline = null;
        QualitySettings.renderPipeline = null;
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        var camera = new GameObject("Validation render camera").AddComponent<Camera>();
        camera.orthographic = true;
        camera.clearFlags = CameraClearFlags.SolidColor;
        camera.backgroundColor = new Color(.2f, .4f, .6f, 1);
        camera.transform.position = Vector3.back * 10;
        var target = new RenderTexture(360, 640, 24);
        target.Create(); camera.targetTexture = target;
        var canvasObject = new GameObject("Validation existing overlay", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler));
        var canvas = canvasObject.GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera; canvas.planeDistance = 1;
        var scaler = canvasObject.GetComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1080, 1920);
        float clear = Capture(camera, target, Path.Combine(work, "initial-transition-background.png"));
        var prefab = Resources.Load<GameObject>("StoryUI/Transitions/EnterGameStoryTransitionPanel");
        Require(prefab, "Original initial transition prefab is packaged");
        var root = Object.Instantiate(prefab, canvas.transform, false);
        Require(root.GetComponentsInChildren<Transform>(true).Length == 2
            && root.GetComponentsInChildren<MonoBehaviour>(true).All(value => value), "Original two-node hierarchy has every native script");
        Require(root.GetComponent<EnterGameStoryTransitionPanel>(), "Original empty UIBase subclass is retained");
        var popup = root.GetComponent<WorldPopupWindow>();
        var image = root.transform.Find("Imge").GetComponent<Image>();
        Require(popup && popup.mShowClip && popup.mShowClip.name == "StoryTransitionPanel_Show"
            && popup.mShowClip.length == 2 && !popup.mHideClip && !popup.mLoopClip
            && !popup.CloseByClickMask && popup.FullScreenDisplay,
            "Original popup configuration and duration remain intact");
        Require(image.sprite && image.sprite.name == "C_none" && !image.raycastTarget
            && image.useSpriteMesh && image.color == Color.black, "Original shared Sprite and Image fields remain intact");
        var binding = AnimationUtility.GetCurveBindings(popup.mShowClip).Single();
        Require(binding.path == "Imge" && binding.type == typeof(Image) && binding.propertyName == "m_Color.a",
            "Original animation binds the Image alpha directly");
        var curve = AnimationUtility.GetEditorCurve(popup.mShowClip, binding);
        float startedAt = Time.time;
        popup.Show();
        yield return null;
        float dark = Capture(camera, target, Path.Combine(work, "initial-transition-dark.png"));
        Require(dark < clear * .1f, "Actual initial camera frame is covered by the native black image");
        while (Time.time - startedAt < 1) yield return null;
        Require(Mathf.Abs(image.color.a - curve.Evaluate(Time.time - startedAt)) < .08f,
            "Live popup animation follows the original alpha curve");
        float middle = Capture(camera, target, Path.Combine(work, "initial-transition-fading.png"));
        while (popup.State != WorldPopupWindow.EState.Show) yield return null;
        float visible = Capture(camera, target, Path.Combine(work, "initial-transition-visible.png"));
        Require(middle > dark + .1f && middle < visible - .1f && Mathf.Abs(visible - clear) < .03f,
            "Actual camera pixels reveal the scene through the original transition");
        Require(Time.time - startedAt >= popup.mShowClip.length && image.color.a < .001f,
            "Popup completes after the original clip reaches its last frame");
        bool closed = false; popup.Hide(() => closed = true);
        Require(closed && !root.activeSelf, "Original null hide clip closes the window immediately");
        root.SetActive(true); popup.Show();
        yield return null;
        Require(Capture(camera, target, Path.Combine(work, "initial-transition-reopened.png")) < clear * .1f,
            "Reopening starts the original transition at its first black frame");
        Object.Destroy(root); Object.Destroy(canvasObject);
        camera.targetTexture = null; target.Release(); Object.Destroy(target);
    }

    static float Capture(Camera camera, RenderTexture target, string path)
    {
        Canvas.ForceUpdateCanvases(); camera.Render();
        var before = RenderTexture.active;
        var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
        try
        {
            RenderTexture.active = target;
            pixels.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); pixels.Apply();
            File.WriteAllBytes(path, pixels.EncodeToPNG());
            var color = pixels.GetPixel(target.width / 2, target.height / 2);
            return color.r + color.g + color.b;
        }
        finally { RenderTexture.active = before; Object.Destroy(pixels); }
    }

    static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }
}
