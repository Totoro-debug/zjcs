using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using TMPro;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Presentation.CharacterCreation;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap10PlayModeAcceptance
    {
        private const string ActiveKey = "Zjcs.Map10.Acceptance.Active";
        private const string RootKey = "Zjcs.Map10.Acceptance.Root";
        private const string SlotKey = "Zjcs.Map10.Acceptance.Slot";
        private const string ResultKey = "Zjcs.Map10.Acceptance.Result";
        private const string DeadlineKey = "Zjcs.Map10.Acceptance.Deadline";
        private const string BackgroundKey = "Zjcs.Map10.Acceptance.Background";
        private const string RegionsOnlyKey = "Zjcs.Map10.Acceptance.RegionsOnly";
        private const string StoriesOnlyKey = "Zjcs.Map10.Acceptance.StoriesOnly";
        private const string PreserveRootKey = "Zjcs.Map10.Acceptance.PreserveRoot";
        private static bool started;
        private static double playReadyAt;
        private static OfficialMainlineMapRuntime runtime;

        private static string Root => SessionState.GetString(RootKey, string.Empty);
        private static string Slot => SessionState.GetString(SlotKey, string.Empty);

        [MenuItem("Zjcs/Validate/Map10 Play Mode")]
        public static void Run()
        {
            SessionState.SetBool(BackgroundKey, false);
            SessionState.SetBool(RegionsOnlyKey, false);
            SessionState.SetBool(StoriesOnlyKey, false);
            RunCore();
        }

        public static void RunRegionsBackground()
        {
            SessionState.SetBool(BackgroundKey, true);
            SessionState.SetBool(RegionsOnlyKey, true);
            SessionState.SetBool(StoriesOnlyKey, false);
            try { RunCore(); }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        public static void RunStoriesBackground()
        {
            SessionState.SetBool(BackgroundKey, true);
            SessionState.SetBool(RegionsOnlyKey, false);
            SessionState.SetBool(StoriesOnlyKey, true);
            try { RunCore(); }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        private static void RunCore()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode)
                throw new InvalidOperationException("Exit Play Mode before running Map10 acceptance.");

            string validationRoot = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            bool preserveRoot = !string.IsNullOrEmpty(validationRoot);
            string root = preserveRoot
                ? Path.Combine(Path.GetFullPath(validationRoot), "map10-playmode")
                : Path.Combine(Path.GetTempPath(), "zjcs-map10-acceptance-" + Guid.NewGuid().ToString("N"));
            try
            {
                if (Directory.Exists(root)) Directory.Delete(root, true);
                var slots = new ProfileSlotCatalog(root);
                string slot = slots.CreateSlot();
                var save = new OfflineMainlineSave
                {
                    CreatedAtUnixSeconds = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };
                save.Player.CharacterCreated = true;
                save.Player.CharacterName = "Map10 acceptance";
                save.Player.InitialWeaponType = 201;
                save.Player.Level = 1;
                save.Player.Rank = 1;
                save.Player.SubRank = 1;
                save.Player.SeasonRank = 1;
                save.Player.Wardrobe.Profession = 1;
                save.Player.UnlockedMapClassIds.Add(10);
                File.WriteAllText(slots.GetProgressPath(slot), JsonUtility.ToJson(save, true));
                var fixtureProgress = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
                new OfflineCharacterProgressionService(fixtureProgress, OfficialCharacterAssetCatalog.LoadDefault().Load())
                    .InitializeWardrobe("map10-acceptance-wardrobe");

                SessionState.SetString(RootKey, root);
                SessionState.SetString(SlotKey, slot);
                SessionState.SetInt(ResultKey, 2);
                SessionState.SetFloat(DeadlineKey, (float)EditorApplication.timeSinceStartup + 300f);
                SessionState.SetBool(PreserveRootKey, preserveRoot);
                SessionState.SetBool(ActiveKey, true);
                started = false;
                playReadyAt = 0;
                if (SessionState.GetBool(BackgroundKey, false))
                {
                    EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
                    AudioListener.volume = 0f;
                    Zjcs.Editor.Combat.BattleGameViewInput.Focus();
                }
                HookEditorEvents();
                EditorApplication.isPlaying = true;
            }
            catch
            {
                if (!preserveRoot && Directory.Exists(root)) Directory.Delete(root, true);
                throw;
            }
        }

        [InitializeOnLoadMethod]
        private static void RestoreAfterDomainReload()
        {
            if (SessionState.GetBool(ActiveKey, false)) HookEditorEvents();
        }

        private static void HookEditorEvents()
        {
            EditorApplication.playModeStateChanged -= OnPlayModeStateChanged;
            EditorApplication.playModeStateChanged += OnPlayModeStateChanged;
            EditorApplication.update -= OnUpdate;
            EditorApplication.update += OnUpdate;
        }

        private static void OnPlayModeStateChanged(PlayModeStateChange state)
        {
            if (!SessionState.GetBool(ActiveKey, false)) return;
            if (state == PlayModeStateChange.EnteredPlayMode)
                Application.logMessageReceived += OnRuntimeLog;
            if (state != PlayModeStateChange.EnteredEditMode) return;

            Application.logMessageReceived -= OnRuntimeLog;
            EditorApplication.update -= OnUpdate;
            EditorApplication.playModeStateChanged -= OnPlayModeStateChanged;
            string root = SessionState.GetString(RootKey, string.Empty);
            bool passed = SessionState.GetInt(ResultKey, 1) == 0;
            if (!SessionState.GetBool(PreserveRootKey, false) && Directory.Exists(root))
                Directory.Delete(root, true);
            SessionState.SetBool(ActiveKey, false);
            if (Application.isBatchMode || SessionState.GetBool(BackgroundKey, false))
                EditorApplication.Exit(passed ? 0 : 1);
        }

        private static void OnUpdate()
        {
            if (!SessionState.GetBool(ActiveKey, false) || !EditorApplication.isPlaying || started) return;
            if (EditorApplication.timeSinceStartup > SessionState.GetFloat(DeadlineKey, 0f))
            {
                Finish(false, new TimeoutException("Map10 acceptance did not start before its deadline."));
                return;
            }
            if (EditorApplication.isCompiling) return;
            if (SessionState.GetBool(BackgroundKey, false))
            {
                if (playReadyAt == 0) playReadyAt = EditorApplication.timeSinceStartup + 2.0;
                if (EditorApplication.timeSinceStartup < playReadyAt) return;
            }

            started = true;
            try
            {
                if (SessionState.GetBool(BackgroundKey, false))
                {
                    AudioListener.volume = 0f;
                    Zjcs.Editor.Combat.BattleGameViewInput.Focus();
                    DestroyStartupObjects();
                }

                Canvas canvas = CreateCanvas();
                OpenMap(canvas.transform);

                var runner = new GameObject("Map10AcceptanceRunner");
                UnityEngine.Object.DontDestroyOnLoad(runner);
                IEnumerator routine = SessionState.GetBool(RegionsOnlyKey, false)
                    ? RunGuarded(VerifyMap10Regions5(canvas.transform))
                    : SessionState.GetBool(StoriesOnlyKey, false)
                        ? RunGuarded(VerifyMap10Stories34(canvas.transform))
                        : VerifyMapStarted(runtime, runtime.gameObject);
                runner.AddComponent<AcceptanceRunner>().StartCoroutine(routine);
            }
            catch (Exception error)
            {
                Finish(false, error);
            }
        }

        private static void DestroyStartupObjects()
        {
            foreach (string name in new[] { "CharacterCreationFlow", "CharacterCreationCanvas", "OfficialStartup" })
            {
                GameObject obj = GameObject.Find(name);
                if (obj == null) continue;
                obj.SetActive(false);
                UnityEngine.Object.Destroy(obj);
            }
            GameObject saveSelection = GameObject.Find("OfficialSaveSelectionPanel");
            if (saveSelection != null)
            {
                GameObject root = saveSelection.transform.root.gameObject;
                root.SetActive(false);
                UnityEngine.Object.Destroy(root);
            }
        }

        private static void OpenMap(Transform canvas)
        {
            string displayName = "Map10 acceptance";
            GameObject avatar = SessionState.GetBool(BackgroundKey, false)
                ? CharacterCreationNativeModelFactory.CreateWorldModel(Slot, Root, out displayName)
                : new GameObject("Map10AcceptanceAvatar", typeof(SpriteRenderer));
            var runtimeObject = new GameObject("Map10AcceptanceRuntime");
            runtime = runtimeObject.AddComponent<OfficialMainlineMapRuntime>();
            if (SessionState.GetBool(BackgroundKey, false))
            {
                runtime.MapMusicVolume = () => 0f;
                runtime.MapVoiceVolume = () => 0f;
            }
            if (SessionState.GetBool(RegionsOnlyKey, false)) runtime.AutoStartPaused = true;
            runtime.Begin(10, Slot, Root, canvas, avatar, displayName, null);
        }

        private static IEnumerator RunGuarded(IEnumerator routine)
        {
            yield return routine;
            Finish(true, null);
        }

        private static IEnumerator VerifyMapStarted(OfficialMainlineMapRuntime targetRuntime, GameObject runtimeObject)
        {
            yield return null;
            yield return null;

            OfficialMap10EntityView entities = runtimeObject.GetComponentInChildren<OfficialMap10EntityView>(true);
            OfficialMap10EnvironmentView environment = runtimeObject.GetComponentInChildren<OfficialMap10EnvironmentView>(true);
            GameObject uiRoot = GameObject.Find("OfficialMap10UI");
            Transform world = uiRoot != null ? uiRoot.transform.Find("WorldCanvas") : null;
            Transform talk = uiRoot != null ? uiRoot.transform.Find("TalkDialog") : null;
            Require(entities != null && entities.EntityCount == 82, "Map10 did not instantiate all 82 official entities.");
            Require(environment != null && environment.WaterMeshCount == 4 && environment.ButterflyCount == 15,
                "Map10 environment renderers did not initialize.");
            Require(world != null && world.gameObject.activeInHierarchy, "The official Map10 HUD did not appear.");
            Require(talk != null && talk.gameObject.activeInHierarchy, "The opening dialogue did not appear.");

            TMP_Text dialogue = talk.GetComponentsInChildren<TMP_Text>(true)
                .FirstOrDefault(value => value.name == "TalkText");
            Button next = talk.GetComponentsInChildren<Button>(true)
                .FirstOrDefault(value => value.name == "NextBtn" && value.gameObject.activeInHierarchy);
            Require(dialogue != null && !string.IsNullOrWhiteSpace(dialogue.text), "The first official dialogue line is empty.");
            Require(next != null, "The opening dialogue has no active next button.");

            string savePath = Path.Combine(new ProfileSlotCatalog(Root).GetSlotDirectory(Slot), "map-10-save.json");
            Require(File.Exists(savePath), "Opening Map10 did not create its local progress save.");
            string firstLine = dialogue.text;
            next.onClick.Invoke();
            yield return null;
            yield return null;
            Require(!talk.gameObject.activeInHierarchy || dialogue.text != firstLine,
                "The official dialogue next button did not advance the opening story.");

            Debug.Log("Map10 Play Mode acceptance passed: HUD and opening dialogue loaded, 82 entities and "
                + "19 environment renderers initialized, local map progress saved, and the dialogue advanced.");
            Finish(true, null);
        }

        private static T Field<T>(string name) => (T)OfficialMainlineMapInspection.Get(runtime, name);
        private static void Invoke(string name, params object[] args) => OfficialMainlineMapInspection.Call(runtime, name, args);

        private static object InvokeResult(string name, params object[] args)
        {
            var method = typeof(OfficialMainlineMapRuntime).GetMethod(name,
                System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic)
                ?? throw new MissingMethodException(typeof(OfficialMainlineMapRuntime).FullName, name);
            return method.Invoke(runtime, args);
        }

        private static IEnumerator CaptureFrame(string name)
        {
            yield return new WaitForEndOfFrame();
            ScreenCapture.CaptureScreenshot(Path.Combine(Root, name + ".png"));
            yield return new WaitForSecondsRealtime(0.25f);
        }

        private static Canvas CreateCanvas()
        {
            var canvasObject = new GameObject("Map10AcceptanceCanvas", typeof(RectTransform), typeof(Canvas),
                typeof(CanvasScaler), typeof(GraphicRaycaster));
            Canvas canvas = canvasObject.GetComponent<Canvas>();
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            CanvasScaler scaler = canvasObject.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1080f, 1920f);
            scaler.matchWidthOrHeight = 0.5f;
            if (EventSystem.current == null)
                new GameObject("Map10AcceptanceEventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
            return canvas;
        }

        private static void OnRuntimeLog(string message, string stackTrace, LogType type)
        {
            if (type == LogType.Error || type == LogType.Exception)
                Finish(false, new InvalidOperationException(message + "\n" + stackTrace));
        }

        private static void Require(bool condition, string message)
        {
            if (!condition) throw new InvalidOperationException(message);
        }

        private static void Finish(bool passed, Exception error)
        {
            SessionState.SetInt(ResultKey, passed ? 0 : 1);
            Application.logMessageReceived -= OnRuntimeLog;
            if (error != null) Debug.LogException(error);
            if (EditorApplication.isPlaying) EditorApplication.isPlaying = false;
            else if (Application.isBatchMode || SessionState.GetBool(BackgroundKey, false))
                EditorApplication.Exit(passed ? 0 : 1);
        }

        public sealed class AcceptanceRunner : MonoBehaviour
        {
        }
    }
}
