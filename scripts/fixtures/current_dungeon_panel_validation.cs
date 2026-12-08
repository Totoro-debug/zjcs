using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Object = UnityEngine.Object;

public static class CurrentDungeonPanelValidation
{
    const string Key = "Zjcs.CurrentDungeonPanelValidation";
    [InitializeOnLoadMethod] static void Hook()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (!SessionState.GetBool(Key, false)) return;
            if (state == PlayModeStateChange.EnteredPlayMode)
                new GameObject("Native dungeon panel validation").AddComponent<CurrentDungeonPanelRunner>();
            if (state == PlayModeStateChange.EnteredEditMode)
            {
                SessionState.SetBool(Key, false);
                EditorApplication.delayCall += () => EditorApplication.Exit(SessionState.GetInt(Key + ".exit", 1));
            }
        };
    }
    public static void Run()
    {
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        SessionState.SetInt(Key + ".exit", 1);
        EditorApplication.isPlaying = true;
    }
    internal static void Finish(string error)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "dungeon-panel-result.json"),
            JsonUtility.ToJson(new Result { passed = error == null, error = error }, true));
        SessionState.SetInt(Key + ".exit", error == null ? 0 : 1);
        SessionState.SetBool(Key, false);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
    [Serializable] sealed class Result { public bool passed; public string error; }
}

public sealed class CurrentDungeonPanelRunner : MonoBehaviour
{
    [Serializable] sealed class Plan { public Item[] items; }
    [Serializable] sealed class Item { public string name; public Output output; }
    [Serializable] sealed class Output { public string path; }
    string work;
    static void Require(bool value, string reason) { if (!value) throw new InvalidOperationException(reason); }
    IEnumerator Start()
    {
        Application.runInBackground = true;
        work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var routine = Check();
        while (true)
        {
            bool next;
            try { next = routine.MoveNext(); }
            catch (Exception error) { Debug.LogException(error); CurrentDungeonPanelValidation.Finish(error.ToString()); yield break; }
            if (!next) break;
            yield return routine.Current;
        }
        CurrentDungeonPanelValidation.Finish(null);
    }
    static int Missing(GameObject root) => root.GetComponentsInChildren<Transform>(true)
        .Sum(t => GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject));
    IEnumerator Check()
    {
        var plan = JsonUtility.FromJson<Plan>(File.ReadAllText(Path.Combine(work, "dungeon-panel-plan.json")));
        var eventSystem = new GameObject("Panel input", typeof(EventSystem)).GetComponent<EventSystem>();
        var camera = new GameObject("Native panel camera").AddComponent<Camera>();
        camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = new Color(.06f, .09f, .12f);
        var texture = new RenderTexture(720, 1280, 24); camera.targetTexture = texture;
        var canvas = new GameObject("Native panel canvas", typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera; canvas.planeDistance = 10;
        var scaler = canvas.GetComponent<CanvasScaler>(); scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution = new Vector2(1080, 1920); scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
        var inactive = new GameObject("Inactive panel staging"); inactive.SetActive(false);
        foreach (var item in plan.items)
        {
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(item.output.path.Substring("unity/".Length));
            var baseline = AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Baseline/" + item.name + ".prefab");
            Require(prefab && baseline, "Actual panel inputs missing: " + item.name);
            var old = Instantiate(baseline, inactive.transform, false);
            var root = Instantiate(prefab, inactive.transform, false);
            Require(Missing(old) == Missing(root) + 1, "Only the removed historical DLL component may disappear: " + item.name);
            Require(old.GetComponentsInChildren<Transform>(true).Length == root.GetComponentsInChildren<Transform>(true).Length,
                "Original panel hierarchy must remain intact: " + item.name);
            old.transform.SetParent(canvas.transform, false); old.SetActive(false);
            root.transform.SetParent(canvas.transform, false); root.SetActive(true);
            foreach(var panel in new[]{old,root})
            {
                var rect=(RectTransform)panel.transform;
                rect.anchorMin=Vector2.zero;rect.anchorMax=Vector2.one;rect.offsetMin=rect.offsetMax=Vector2.zero;
                rect.localScale=Vector3.one;
            }
            foreach (var group in root.GetComponents<CanvasGroup>()) group.alpha = 1;
            yield return null; yield return null;
            Canvas.ForceUpdateCanvases();
            int clicks = 0;
            foreach (var button in root.GetComponentsInChildren<Button>(true))
            {
                if (!button.isActiveAndEnabled || !button.IsInteractable()) continue;
                button.onClick.AddListener(() => clicks++);
                var pointer = new PointerEventData(eventSystem) { button = PointerEventData.InputButton.Left };
                int before = clicks;
                ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerDownHandler);
                ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerUpHandler);
                ExecuteEvents.Execute(button.gameObject, pointer, ExecuteEvents.pointerClickHandler);
                Require(clicks == before + 1, "Native Button input: " + item.name + "/" + button.name);
            }
            foreach (var scroll in root.GetComponentsInChildren<ScrollRect>(true))
            {
                if (!scroll.isActiveAndEnabled || !scroll.content) continue;
                var pointer = new PointerEventData(eventSystem) { button = PointerEventData.InputButton.Left, position = new Vector2(360, 640), delta = new Vector2(0, 80) };
                scroll.OnInitializePotentialDrag(pointer); scroll.OnBeginDrag(pointer);
                pointer.position += pointer.delta; scroll.OnDrag(pointer); scroll.OnEndDrag(pointer);
                Require(float.IsFinite(scroll.content.anchoredPosition.x) && float.IsFinite(scroll.content.anchoredPosition.y), "Native ScrollRect input: " + item.name);
            }
            root.SetActive(false); old.SetActive(true);
            foreach(var group in old.GetComponents<CanvasGroup>())group.alpha=1;
            Canvas.ForceUpdateCanvases();
            camera.Render(); var oldActive=RenderTexture.active;RenderTexture.active=texture;
            var baselinePixels=new Texture2D(720,1280,TextureFormat.RGBA32,false);
            baselinePixels.ReadPixels(new Rect(0,0,720,1280),0,0);baselinePixels.Apply();RenderTexture.active=oldActive;
            File.WriteAllBytes(Path.Combine(work,item.name+"-baseline.png"),baselinePixels.EncodeToPNG());
            old.SetActive(false);root.SetActive(true);Canvas.ForceUpdateCanvases();
            camera.Render(); var previous = RenderTexture.active; RenderTexture.active = texture;
            var pixels = new Texture2D(720, 1280, TextureFormat.RGBA32, false);
            pixels.ReadPixels(new Rect(0, 0, 720, 1280), 0, 0); pixels.Apply(); RenderTexture.active = previous;
            File.WriteAllBytes(Path.Combine(work, item.name + ".png"), pixels.EncodeToPNG());
            Require(pixels.GetPixels32().Select(p => (p.r << 16) | (p.g << 8) | p.b).Distinct().Take(32).Count() == 32,
                "Panel must actually render: " + item.name);
            root.SetActive(false); yield return null; root.SetActive(true); yield return null;
            Require(root.activeInHierarchy, "Native panel reopen: " + item.name);
            Destroy(old); Destroy(baselinePixels); Destroy(root); Destroy(pixels); yield return null;
            Debug.Log("Native panel import/render/input/lifecycle passed: " + item.name + ", buttons=" + clicks);
        }
        Destroy(canvas.gameObject); Destroy(camera.gameObject); Destroy(texture); Destroy(eventSystem.gameObject); Destroy(inactive);
    }
}
