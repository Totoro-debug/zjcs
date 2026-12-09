using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
using Zjcs.Official.StoryMasks;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentStoryMaskValidation
{
    const string Active = "Zjcs.CurrentStoryMaskValidation.Active";
    static CurrentStoryMaskValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Owned current story mask validation").AddComponent<CurrentStoryMaskRunner>();
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json")) ||
            Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "focused-unity/Assets")))
            throw new InvalidOperationException("Use an owned isolated project.");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        var editor = typeof(Editor).Assembly;
        var viewType = editor.GetType("UnityEditor.GameView");
        var view = Resources.FindObjectsOfTypeAll(viewType).OfType<EditorWindow>().FirstOrDefault();
        if (view == null) throw new InvalidOperationException("An existing background Game view is required.");
        var behavior = editor.GetType("UnityEditor.PlayModeView").GetProperty("enterPlayModeBehavior");
        behavior.SetValue(view, Enum.Parse(behavior.PropertyType, "PlayUnfocused"));
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(int code)
    {
        SessionState.SetBool(Active, false);
        EditorApplication.Exit(code);
    }
}

public sealed class CurrentStoryMaskRunner : MonoBehaviour, IStoryMaskHost
{
    public GameObject LastNonTipWindow { get; private set; }
    Action<GameObject> closing, closed;
    Action<bool> opening;
    public event Action<GameObject> OnWindowClosing { add { closing += value; } remove { closing -= value; } }
    public event Action<GameObject> OnWindowClosed { add { closed += value; } remove { closed -= value; } }
    public event Action<bool> OnOpeningWindowStateChanged { add { opening += value; } remove { opening -= value; } }
    int errors;
    Camera cameraUi;
    RenderTexture target;
    Canvas canvas;
    StoryMask view;
    StoryMaskManager manager;
    string hint;

    public GameObject LoadPrefab(string guid)
    {
        Require(guid == "8578cbcb823445046ba91b8e152fe61b", "the native proxy selects the recorded mask");
        return Resources.Load<GameObject>("StoryUI/Mask/Mask");
    }
    void Log(string condition, string trace, LogType type)
    {
        if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++;
    }
    IEnumerator Start()
    {
        Application.logMessageReceived += Log;
        var test = Check();
        while (true)
        {
            bool more;
            try { more = test.MoveNext(); }
            catch (Exception error) { Debug.LogException(error); CurrentStoryMaskValidation.Finish(1); yield break; }
            if (!more) break;
            yield return test.Current;
        }
        Require(errors == 0, "no runtime errors");
        Debug.Log("CURRENT_STORY_MASK_PREFABS_PASSED");
        CurrentStoryMaskValidation.Finish(0);
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
    IEnumerator Check()
    {
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline;
        QualitySettings.renderPipeline = pipeline;
        cameraUi = new GameObject("Owned muted mask camera", typeof(Camera)).GetComponent<Camera>();
        cameraUi.orthographic = true;
        cameraUi.clearFlags = CameraClearFlags.SolidColor;
        cameraUi.backgroundColor = new Color(.12f, .2f, .28f);
        target = new RenderTexture(450, 800, 24);
        cameraUi.targetTexture = target;
        canvas = new GameObject("Owned mask canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceCamera;
        canvas.worldCamera = cameraUi;
        canvas.planeDistance = 1;
        var scaler = canvas.GetComponent<CanvasScaler>();
        scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(608, 1080);
        var events = new GameObject("Owned mask EventSystem", typeof(EventSystem)).GetComponent<EventSystem>();
        var staging = new GameObject("Inactive native binding", typeof(RectTransform));
        staging.SetActive(false);
        staging.transform.SetParent(canvas.transform, false);
        view = Instantiate(Resources.Load<GameObject>("StoryUI/Mask/StoryMask"), staging.transform, false).GetComponent<StoryMask>();
        manager = new StoryMaskManager(view, this);
        var hints = JObject.Parse(Resources.Load<TextAsset>("StoryUI/initial-mask-hints").text);
        hint = (string)hints["Entries"].Single(row => (string)row["Key"] == "story_tip_5")["Text"];
        var initialize = view.MaskAssetProxy.Initialize;
        view.MaskAssetProxy.Initialize = go => {
            initialize(go);
            foreach (var label in go.GetComponentsInChildren<WorldMultiLanguageText>(true))
                label.Localizer = key => key == "story_tip_5" ? hint : key;
        };
        view.transform.SetParent(canvas.transform, false);
        manager.Enable();
        Destroy(staging);
        yield return null;
        var native = Resources.Load<GameObject>("StoryUI/Mask/Mask");
        Require(native.GetComponents<Component>().Length == 4 && native.GetComponent<StoryMaskGraphic>(), "current mask root contains exactly the four native components");
        Require(!native.GetComponents<Component>().Any(component => component == null || component.GetType().Name.StartsWith("UIBloom")), "the two retired bloom components are absent");
        manager.SetInvisibleMask(true);
        Require(view.FullMask.activeSelf && manager.EnableInvisibleMask, "native full input mask opens");
        manager.SetInvisibleMask(false);
        manager.SetColorMask(new Color(.1f, .2f, .3f, .7f));
        Require(view.ColorMaskImg.gameObject.activeSelf && view.ColorMaskImg.color.a == .7f, "native color mask opens");
        manager.CloseColorMask();
        var button = new GameObject("Owned target input", typeof(RectTransform), typeof(Image), typeof(Button)).GetComponent<Button>();
        button.transform.SetParent(canvas.transform, false);
        var rect = (RectTransform)button.transform;
        rect.sizeDelta = new Vector2(180, 80);
        rect.anchoredPosition = new Vector2(0, -180);
        button.transform.SetAsFirstSibling();
        int clicked = 0;
        button.onClick.AddListener(() => clicked++);
        for (int cycle = 0; cycle < 2; cycle++)
        {
            manager.OpenRectMask(button, new MaskSetting { TipUIKeyId = 5 });
            for (int frame = 0; frame < 30; frame++) yield return null;
            Canvas.ForceUpdateCanvases();
            var graphic = canvas.GetComponentsInChildren<StoryMaskGraphic>(false).Single();
            Require(graphic.GetComponents<Component>().Length == 4, "the instantiated mask keeps the current root component structure");
            var caption = graphic.GetComponentsInChildren<TMP_Text>(false).Single(text => text.text == hint);
            caption.ForceMeshUpdate();
            Require(caption.textInfo.characterInfo.Any(character => character.isVisible), "the original Chinese hint generates visible glyphs");
            var mesh = graphic.canvasRenderer.GetMesh();
            Require(mesh.vertexCount > 8 && mesh.triangles.Length > 24, "the actual mask renders its rounded hole mesh");
            Vector2 center = RectTransformUtility.WorldToScreenPoint(cameraUi, rect.position);
            Require(!graphic.IsRaycastLocationValid(center, cameraUi), "the native hole passes the target pointer");
            Require(graphic.IsRaycastLocationValid(new Vector2(5, 5), cameraUi), "the native mask blocks outside pointers");
            ExecuteEvents.Execute(button.gameObject, new PointerEventData(events) { position = center, button = PointerEventData.InputButton.Left }, ExecuteEvents.pointerClickHandler);
            Require(clicked == cycle + 1, "pointer injection reaches only the test target");
            rect.anchoredPosition += new Vector2(60, 70);
            yield return null;
            Require(!graphic.IsRaycastLocationValid(RectTransformUtility.WorldToScreenPoint(cameraUi, rect.position), cameraUi), "the native hole follows a moved target");
            Capture(cycle == 0 ? "current-story-mask-hint.png" : "current-story-mask-reopened.png");
            manager.Reset();
            for (int frame = 0; frame < 3; frame++) yield return null;
            Require(!manager.EnableRectMask && !manager.HasAnyMaskPlaying(), "reset clears native mask state");
            Require(!canvas.GetComponentsInChildren<RectTransform>(false).Any(node => node.name.Contains("TargetArea") && node.name.Contains("Clone")), "reset releases the target copy");
        }
        int callbacks = 0;
        manager.OpenClickCallMask(() => callbacks++);
        ExecuteEvents.Execute(view.ClickCallMaskButton.gameObject, new PointerEventData(events) { button = PointerEventData.InputButton.Left }, ExecuteEvents.pointerClickHandler);
        Require(callbacks == 1, "the original click-call mask callback executes");
        manager.CloseAllMask();
        manager.OpenRectMask(button, new MaskSetting { TipUIKeyId = 5 });
        yield return null;
        view.gameObject.SetActive(false);
        yield return null;
        Require(!canvas.GetComponentsInChildren<StoryMaskGraphic>(true).Any(), "disable releases the whole instantiated mask");
        Destroy(view.gameObject);
        yield return null;
        Require(closing == null && closed == null && opening == null, "destroy removes all native host subscriptions");
        manager.Dispose();
        Destroy(canvas.gameObject);
        Destroy(events.gameObject);
        yield return null;
        Require(errors == 0, "the changed native mask imports and runs without errors");
    }
    void Capture(string name)
    {
        Canvas.ForceUpdateCanvases();
        RenderPipeline.SubmitRenderRequest(cameraUi, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
        var previous = RenderTexture.active;
        RenderTexture.active = target;
        var image = new Texture2D(target.width, target.height, TextureFormat.RGB24, false);
        image.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0);
        image.Apply();
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), name), image.EncodeToPNG());
        RenderTexture.active = previous;
        Destroy(image);
    }
}
