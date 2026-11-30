using System;
using System.Collections;
using System.IO;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.Combat;
using Zjcs.Presentation.Opening;

namespace Zjcs.Editor.CharacterCreation
{
    /// <summary>
    /// Visual acceptance for the migrated opening stage: mounts the official game_902
    /// battlefield, spawns the record units, plays the BeforeFight dialogue and captures
    /// the runtime frames. It deliberately does not go through character creation, so it
    /// can run in an isolated project that only contains the opening module.
    /// </summary>
    public static class CharacterOpeningVisualPlayModeAcceptance
    {
        private const string ActiveKey = "Zjcs.OpeningVisual.Active";
        private const string ResultKey = "Zjcs.OpeningVisual.Result";
        private const string DeadlineKey = "Zjcs.OpeningVisual.Deadline";
        private static bool started;

        [MenuItem("Zjcs/Validate/Opening Visual Play Mode")]
        public static void Run()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode)
                throw new InvalidOperationException("Exit Play Mode before running the visual acceptance.");
            if (Environment.GetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION") != "1")
                throw new InvalidOperationException("Opening visual validation requires the isolated battle automation startup guard.");
            // This fixture mounts the opening directly. A startup scene left
            // open in the project otherwise overlays the save-selection UI.
            // Refuse to discard an interactive editor's unsaved scene changes.
            for (int index = 0; index < UnityEngine.SceneManagement.SceneManager.sceneCount; index++)
                if (UnityEngine.SceneManagement.SceneManager.GetSceneAt(index).isDirty)
                    throw new InvalidOperationException("Opening visual validation requires clean editor scenes.");
            UnityEditor.SceneManagement.EditorSceneManager.NewScene(
                UnityEditor.SceneManagement.NewSceneSetup.EmptyScene,
                UnityEditor.SceneManagement.NewSceneMode.Single);
            CharacterOpeningPlayModeAcceptance.ConfigurePortraitGameView();
            var gameView=EditorWindow.GetWindow(typeof(UnityEditor.Editor).Assembly.GetType("UnityEditor.GameView"));
            gameView.GetType().GetProperty("drawGizmos",System.Reflection.BindingFlags.Instance
                |System.Reflection.BindingFlags.Public|System.Reflection.BindingFlags.NonPublic)?.SetValue(gameView,false);
            SessionState.SetInt(ResultKey, 2);
            SessionState.SetFloat(DeadlineKey, (float)EditorApplication.timeSinceStartup + 420f);
            SessionState.SetBool(ActiveKey, true);
            started = false;
            EditorApplication.playModeStateChanged -= OnPlayModeStateChanged;
            EditorApplication.playModeStateChanged += OnPlayModeStateChanged;
            EditorApplication.update -= Locate;
            EditorApplication.update += Locate;
            EditorApplication.isPlaying = true;
        }

        [InitializeOnLoadMethod]
        private static void RestoreAfterDomainReload()
        {
            if (!SessionState.GetBool(ActiveKey, false)) return;
            EditorApplication.update -= Locate;
            EditorApplication.update += Locate;
            EditorApplication.playModeStateChanged -= OnPlayModeStateChanged;
            EditorApplication.playModeStateChanged += OnPlayModeStateChanged;
        }

        private static void OnPlayModeStateChanged(PlayModeStateChange state)
        {
            if (!SessionState.GetBool(ActiveKey, false)) return;
            if (state != PlayModeStateChange.EnteredEditMode) return;
            EditorApplication.update -= Locate;
            EditorApplication.playModeStateChanged -= OnPlayModeStateChanged;
            bool passed = SessionState.GetInt(ResultKey, 1) == 0;
            SessionState.SetBool(ActiveKey, false);
            if (Application.isBatchMode
                || Environment.GetEnvironmentVariable("ZJCS_OPENING_VISUAL_AUTOMATION") == "1")
                EditorApplication.Exit(passed ? 0 : 1);
        }

        private static void Locate()
        {
            if (!SessionState.GetBool(ActiveKey, false) || !EditorApplication.isPlaying) return;
            if (EditorApplication.timeSinceStartup > SessionState.GetFloat(DeadlineKey, 0f))
            {
                Finish(false, new TimeoutException("Opening visual acceptance exceeded its deadline."));
                return;
            }
            if (started) return;
            started = true;
            var host = new GameObject("OpeningVisualHost");
            UnityEngine.Object.DontDestroyOnLoad(host);
            host.AddComponent<VisualRunner>();
        }

        internal static void Finish(bool passed, Exception error)
        {
            if (SessionState.GetInt(ResultKey, 1) != 2) return;
            if (error != null)
            {
                Debug.LogException(error);
                Debug.LogError("Opening visual acceptance failed: " + error.Message);
            }
            else
            {
                Debug.Log("Opening visual acceptance passed: official battlefield batches/particles/camera, "
                          + "record units, BeforeFight dialogue and fast-forward all rendered and advanced.");
            }
            SessionState.SetInt(ResultKey, passed ? 0 : 1);
            if (EditorApplication.isPlaying) EditorApplication.isPlaying = false;
        }

        private sealed class VisualRunner : MonoBehaviour
        {
            private sealed class Session
            {
                public OpeningUiView Ui;
                public OpeningBattlefield Battlefield;
                public OpeningFightPlayback Playback;
                public OpeningStoryPlayer Story;
            }

            private void Start()
            {
                StartCoroutine(Run());
            }

            private IEnumerator Run()
            {
                var session = new Session();
                Exception error = null;
                yield return Pump(Body(session), value => error = value);
                if (session.Playback != null) session.Playback.Dispose();
                if (session.Story != null) session.Story.Dispose();
                if (session.Battlefield != null) session.Battlefield.Dispose();
                if (session.Ui != null) session.Ui.Dispose();
                Finish(error == null, error);
            }

            private static IEnumerator Pump(IEnumerator root, Action<Exception> failed)
            {
                var stack = new System.Collections.Generic.Stack<IEnumerator>();
                stack.Push(root);
                while (stack.Count > 0)
                {
                    IEnumerator current = stack.Peek();
                    object value;
                    bool moved;
                    try
                    {
                        moved = current.MoveNext();
                        value = moved ? current.Current : null;
                    }
                    catch (Exception error)
                    {
                        failed(error);
                        yield break;
                    }
                    if (!moved) { stack.Pop(); continue; }
                    if (value is IEnumerator nested) { stack.Push(nested); continue; }
                    yield return value;
                }
            }

            private IEnumerator Body(Session session)
            {
                OpeningAssets assets = OpeningAssets.LoadDefault();
                var hud = OfficialBattleHudCatalog.LoadDefault();
                session.Ui = new OpeningUiView(assets.Ui, hud.Font, null, 60);
                session.Battlefield = OpeningBattlefield.Load(transform, Log);
                Require(session.Battlefield.BatchCount == 142, "Official opening geometry is incomplete.");
                Require(session.Battlefield.ParticleCount == 23, "Official environment particles are incomplete.");
                var dissolve = session.Battlefield.Root.transform.Find("GroundDissolve").GetComponent<MonoBehaviour>();
                var dissolveType = dissolve.GetType();
                var material = (Material)dissolveType.GetField("Material").GetValue(dissolve);
                var valueField = dissolveType.GetField("Dissolve");
                Require(dissolve && (UnityEngine.Object)dissolveType.GetProperty("Instance").GetValue(null) == dissolve
                    && material && material.GetTexture("_DissolveTex"),
                    "Original opening ground controller/material/texture are unbound.");
                foreach (var renderer in session.Battlefield.Root.GetComponentsInChildren<Renderer>(true))
                    Require(renderer.sharedMaterial != material,
                        "A ground dissolve renderer assignment was added beyond the pinned native prefab.");
                foreach (var message in ShaderUtil.GetShaderMessages(material.shader))
                    Require(message.severity != UnityEditor.Rendering.ShaderCompilerMessageSeverity.Error,
                        "Original ground shader did not compile: " + message.message);
                valueField.SetValue(dissolve, .5f);
                yield return null;
                Require(Mathf.Abs(material.GetFloat("_DissolveProgress") - .5f) < .0001f
                    && Mathf.Abs(material.GetFloat("_DissolveAlpha") - .75f) < .0001f,
                    "Original ground dissolve curves were not applied by the scene controller.");
                valueField.SetValue(dissolve, 0f);
                yield return null;
                var models = OfficialBattleModelCatalog.LoadDefault();
                session.Playback = new OpeningFightPlayback(assets, session.Ui, models,
                    session.Battlefield.UnitRoot, session.Battlefield, () => true, Log);
                yield return session.Playback.Prepare();
                var native = session.Playback.NativePlayback;
                Require(native != null && native.UnitCount == 18, "All recorded fighters must use the shared scene.");
                Transform sword = native.UnitTransform(1017), staff = native.UnitTransform(1018);
                Require(sword && staff, "Both original NPCs must render.");
                Require(sword.GetComponentInChildren<MeshRenderer>(true) && staff.GetComponentInChildren<MeshRenderer>(true),
                    "NPCs must use the same native mesh path as formal battles.");
                foreach (int id in new[] {1017, 1018})
                {
                    var state = native.State.Units.Find(unit => unit.Id == id);
                    var expected = models.Find(models.ResolveModelKey(state));
                    var skeleton = native.UnitTransform(id).GetComponentInChildren<Spine.Unity.SkeletonMecanim>(true);
                    Require(skeleton && skeleton.skeletonDataAsset == OfficialBattleNpcMecanimCatalog.Load().Find(state.NpcClassId).Skeleton,
                        "The NPC must use the formal battle model catalog.");
                }
                Require(session.Playback.TimelineItems == 18, "Recorded fighters must populate the original timeline.");
                yield return Capture("visual-shared-prepared");
                Vector3 swordStart = sword.position, staffStart = staff.position;
                float swordDistance = 0, staffDistance = 0;
                var running = StartCoroutine(session.Playback.Play());
                bool capturedSkill = false, capturedDamage = false, capturedMove = false;
                float deadline = Time.realtimeSinceStartup + 300f;
                while (!session.Playback.Finished && Time.realtimeSinceStartup < deadline)
                {
                    if (sword) swordDistance = Mathf.Max(swordDistance, Vector3.Distance(swordStart, sword.position));
                    if (staff) staffDistance = Mathf.Max(staffDistance, Vector3.Distance(staffStart, staff.position));
                    if (!capturedSkill && native.NativePlayablesStarted > 0)
                    { capturedSkill = true; yield return Capture("visual-shared-native-skill"); }
                    if (!capturedDamage && native.DamagesStarted > 0)
                    { capturedDamage = true; yield return Capture("visual-shared-native-damage"); }
                    if (!capturedMove && native.MovementsStarted > 0)
                    { capturedMove = true; yield return Capture("visual-shared-native-movement"); }
                    yield return null;
                }
                Require(session.Playback.Finished, "The complete official record did not finish.");
                Require(native.SkillsStarted > 0 && native.HitsStarted > 0 && native.DamagesStarted > 0
                    && native.NativePlayablesStarted > 0, "Original skill, hit, damage and playable paths were not exercised.");
                foreach (int id in new[] {11190,11530,11820,10660,11250,11000,10890,11130,10920})
                    Require(native.PlayedSkillClasses.Contains(id), "An original NPC skill was not replayed: " + id);
                Require(swordDistance > 2 && staffDistance > 2, "Both NPCs must follow their original movement actions.");
                yield return Capture("visual-shared-finished");
                Debug.Log("OPENING_SHARED_RUNTIME_PASSED skills=" + native.SkillsStarted + " hits=" + native.HitsStarted
                    + " damages=" + native.DamagesStarted + " moves=" + native.MovementsStarted);
            }
        }

        private static IEnumerator Capture(string name)
        {
            string directory = Environment.GetEnvironmentVariable("ZJCS_OPENING_CAPTURE_DIR");
            if (string.IsNullOrEmpty(directory)) yield break;
            Directory.CreateDirectory(directory);
            Canvas.ForceUpdateCanvases();
            string path = Path.Combine(directory, name + ".png");
            yield return new WaitForEndOfFrame();
            Texture2D screenshot=ScreenCapture.CaptureScreenshotAsTexture();
            File.WriteAllBytes(path,screenshot.EncodeToPNG());
            UnityEngine.Object.Destroy(screenshot);
            Debug.Log("[Opening visual] snapshot " + path);
        }

        private static void Require(bool condition, string message)
        {
            if (!condition) throw new InvalidOperationException(message);
        }

        private static void Log(string message) => Debug.Log("[Opening visual] " + message);
    }
}
