#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.State;
using Zjcs.Presentation.Home;
using Object = UnityEngine.Object;

// Runs the actual Home entry against a newly created, isolated character.
[InitializeOnLoad]
public static class InitialMainlineHomeValidation
{
    private const string Key = "Zjcs.InitialMainline.HomeValidation";
    static InitialMainlineHomeValidation()
    {
        EditorApplication.playModeStateChanged += state =>
        {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
            {
                // Concurrent checkouts share source files. Keep this editor on
                // its freshly compiled inputs for the duration of the play run.
                LockRefresh();
                new GameObject("Initial mainline Home fixture").AddComponent<InitialMainlineHomeRunner>();
            }
        };
        EditorApplication.update += () =>
        {
            if (SessionState.GetBool(Key, false)
                && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".deadline", float.MaxValue))
                Finish(new TimeoutException("Initial mainline Home validation timed out."));
        };
    }

    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR")
            ?? throw new InvalidOperationException("Owned validation workspace required."));
        if (!File.Exists(Path.Combine(work, ".zjcs-validation.json")))
            throw new InvalidOperationException("Owned validation workspace required.");
        LockRefresh();
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        // Reuse the formal Home fixture's frame setup, including its non-batch
        // restriction and non-focusing Game View creation.
        Type.GetType("HomeNativePlayerValidation, Zjcs.HomeNativePlayerValidation", true)
            .GetMethod("ConfigureNativeFrame", BindingFlags.Static | BindingFlags.NonPublic).Invoke(null, null);
        SessionState.SetFloat(Key + ".deadline", (float)EditorApplication.timeSinceStartup + 600);
        SessionState.SetBool(Key, true);
        EditorApplication.EnterPlaymode();
    }

    private static void LockRefresh()
    {
        if (SessionState.GetBool(Key + ".refreshLocked", false)) return;
        AssetDatabase.DisallowAutoRefresh();
        SessionState.SetBool(Key + ".refreshLocked", true);
    }

    internal static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (SessionState.GetBool(Key + ".refreshLocked", false))
        {
            SessionState.SetBool(Key + ".refreshLocked", false);
            AssetDatabase.AllowAutoRefresh();
        }
        if (error == null) Debug.Log("INITIAL_MAINLINE_HOME_PASSED: original FirstStory in the formal Home, native dialogue pointer input, continuous actor and durable completion.");
        else Debug.LogException(error);
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class InitialMainlineHomeRunner : MonoBehaviour
{
    private HomeFeatureRuntime home;
    private int errors;
    private string work;
    private IEnumerator Start()
    {
        Application.runInBackground = true;
        AudioListener.volume = 0;
        Application.logMessageReceived += Observe;
        var steps = new Stack<IEnumerator>();
        steps.Push(Check());
        Exception failure = null;
        while (steps.Count > 0)
        {
            object current;
            try
            {
                if (!steps.Peek().MoveNext()) { steps.Pop(); continue; }
                current = steps.Peek().Current;
                if (current is IEnumerator nested) { steps.Push(nested); continue; }
            }
            catch (Exception error) { failure = error; break; }
            yield return current;
        }
        home?.Close();
        Application.logMessageReceived -= Observe;
        InitialMainlineHomeValidation.Finish(failure ?? (errors == 0 ? null
            : new InvalidOperationException("Unexpected Home errors: " + errors)));
    }

    private void Observe(string message, string stack, LogType type)
    {
        if (type == LogType.Exception || type == LogType.Error || type == LogType.Assert) errors++;
    }

    private IEnumerator Check()
    {
        work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string saves = Path.Combine(work, "first-story-saves-" + Guid.NewGuid().ToString("N"));
        var creation = CharacterCreationOfflineService.OpenDefault(saves);
        string slot = creation.CreateSlot();
        var draft = creation.OpenDraft(slot);
        draft.name = "初始剧情测试";
        Require(creation.TryCreateCharacter(slot, draft, out string error), error);
        home = HomeFeatureRuntime.Begin(slot, saves, null);
        if (!Object.FindObjectOfType<AudioListener>()) home.Scene.Camera.gameObject.AddComponent<AudioListener>();
        var actor = home.HomePlayerTransform;
        Require(actor && actor.IsChildOf(home.Scene.Root.transform), "Formal Home owns its initial player.");
        var runner = (HomeTutorialRunner)typeof(HomeFeatureRuntime)
            .GetField("initialTutorialRunner", BindingFlags.NonPublic | BindingFlags.Instance).GetValue(home);
        Require(runner != null, "Unchosen character starts original initial mainline.");
        float deadline = Time.realtimeSinceStartup + 120;
        bool dialogueCaptured = false, transitionCaptured = false;
        float nextClick = 0;
        int lastNode = -1;
        while (!runner.IsGuideCompleted("FirstStory") && Time.realtimeSinceStartup < deadline)
        {
            Require(!runner.IsBlocked, runner.LastError);
            if (lastNode != runner.ActiveNodeId)
            {
                lastNode = runner.ActiveNodeId;
                Debug.Log("FIRST_STORY_HOME_NODE " + runner.ActiveGuideName + ":" + lastNode);
            }
            Require(home.HomePlayerTransform == actor, "FirstStory retains the formal Home player.");
            if (runner.ActiveGuideName == "FirstStory" && runner.ActiveNodeId == 23)
            {
                var next = home.Hud.CanvasTransform.GetComponentsInChildren<Button>()
                    .FirstOrDefault(button => button.name == "NextBtn" && button.isActiveAndEnabled && button.interactable);
                if (next)
                {
                    if (!dialogueCaptured)
                    {
                        yield return new WaitForSeconds(.6f);
                        yield return Capture("first-story-home-dialogue.png");
                        dialogueCaptured = true;
                    }
                    if (Time.realtimeSinceStartup >= nextClick)
                    {
                        Click(next);
                        nextClick = Time.realtimeSinceStartup + .35f;
                    }
                }
            }
            if (!transitionCaptured && runner.ActiveGuideName == "FirstStory" && runner.ActiveNodeId == 31)
            {
                yield return new WaitForSeconds(.8f);
                yield return Capture("first-story-home-transition.png");
                transitionCaptured = true;
            }
            yield return null;
        }
        Require(runner.IsGuideCompleted("FirstStory"), "FirstStory completes through native input: " + runner.LastError);
        Require(dialogueCaptured && transitionCaptured, "Native dialogue and transition actually rendered.");
        Require(home.HomePlayerTransform == actor, "The same player remains after the initial reveal.");
        Vector3 viewport = home.Scene.Camera.WorldToViewportPoint(actor.position);
        Require(viewport.x > 0 && viewport.x < 1 && viewport.y > 0 && viewport.y < 1,
            "Original initial camera actually reveals the prone player: " + viewport);
        // Suspend before the next story starts; no later unsupported node is skipped.
        home.enabled = false;
        yield return Capture("first-story-home-revealed.png");
        Require(runner.LocalStoryCount("FirstStory") == 1 && runner.LocalStoryState("FirstStory") == 2,
            "Original FirstStory count/state complete once.");
        Require(home.Profile.Save.Player.Wardrobe.Profession == 0 && home.Profile.Save.Player.InitialWeaponType == 0,
            "FirstStory does not choose a profession or weapon.");
        home.Close(); home = null;
        var reloaded = new HomeTutorialRunner(Zjcs.Offline.Home.HomeTutorialCatalog.LoadInitialMainline(),
            new CompletedHost(), Path.Combine(new ProfileSlotCatalog(saves).GetSlotDirectory(slot), "initial-mainline.json"));
        Require(reloaded.IsGuideCompleted("FirstStory") && reloaded.LocalStoryCount("FirstStory") == 1,
            "FirstStory completion survives an actual disk reopen.");
    }

    private void Click(Button button)
    {
        Canvas.ForceUpdateCanvases();
        var rect = (RectTransform)button.transform;
        var canvas = button.GetComponentInParent<Canvas>().rootCanvas;
        Vector2 point = RectTransformUtility.WorldToScreenPoint(canvas.renderMode == RenderMode.ScreenSpaceOverlay
            ? null : canvas.worldCamera, rect.TransformPoint(rect.rect.center));
        var pointer = new PointerEventData(EventSystem.current) { position = point, button = PointerEventData.InputButton.Left };
        var hits = new List<RaycastResult>(); EventSystem.current.RaycastAll(pointer, hits);
        Require(hits.Count > 0 && (hits[0].gameObject == button.gameObject || hits[0].gameObject.transform.IsChildOf(button.transform)),
            "Original NextBtn is the top simulated UI hit: " + string.Join(",", hits.Select(hit => hit.gameObject.name))
            + "; canvases=" + string.Join(";", home.Hud.CanvasTransform.GetComponentsInChildren<Canvas>(true)
                .Select(value => value.name + ":active=" + value.gameObject.activeInHierarchy + ":override="
                    + value.overrideSorting + ":layer=" + value.sortingLayerID + ":order=" + value.sortingOrder)));
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerDownHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerUpHandler);
        ExecuteEvents.ExecuteHierarchy(hits[0].gameObject, pointer, ExecuteEvents.pointerClickHandler);
    }

    private IEnumerator Capture(string name)
    {
        yield return new WaitForEndOfFrame();
        var texture = ScreenCapture.CaptureScreenshotAsTexture();
        Require(texture && texture.width == 608 && texture.height == 1080, "Original portrait Game View rendered.");
        File.WriteAllBytes(Path.Combine(work, name), texture.EncodeToPNG());
        Object.Destroy(texture);
    }

    private static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); }

    private sealed class CompletedHost : IHomeTutorialHost
    {
        public bool IsReady => false;
        public bool TryEvaluateCondition(Zjcs.Offline.Home.HomeTutorialGuide guide, Zjcs.Offline.Home.HomeTutorialNode node,
            out bool result, out string reason) { result = false; reason = null; throw new InvalidOperationException("Reopen is read-only."); }
        public HomeTutorialHostResult BeginOrResumeNode(Zjcs.Offline.Home.HomeTutorialGuide guide, Zjcs.Offline.Home.HomeTutorialNode node,
            IReadOnlyList<Zjcs.Offline.Home.HomeTutorialDialogue> dialogue, string receipt, bool resume, out string reason)
        { reason = null; throw new InvalidOperationException("Reopen is read-only."); }
        public HomeTutorialHostResult PollNode(Zjcs.Offline.Home.HomeTutorialGuide guide, Zjcs.Offline.Home.HomeTutorialNode node,
            string receipt, out string reason) { reason = null; throw new InvalidOperationException("Reopen is read-only."); }
        public void EndGuide(Zjcs.Offline.Home.HomeTutorialGuide guide, bool completed) { }
    }
}

#endif
