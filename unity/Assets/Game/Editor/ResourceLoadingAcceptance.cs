using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Presentation.Combat;
using Zjcs.Presentation.Home;
using Zjcs.Presentation.Opening;

namespace Zjcs.Editor
{
    // Explicit diagnostic: all profiles and captures belong to the caller's workspace.
    public static class ResourceLoadingAcceptance
    {
        const string Key = "Zjcs.ResourceLoading.Output";
        public static void Run()
        {
            string output = Environment.GetEnvironmentVariable("ZJCS_RESOURCE_LOADING_OUTPUT");
            if (string.IsNullOrEmpty(output)) throw new InvalidOperationException("Set ZJCS_RESOURCE_LOADING_OUTPUT to an isolated validation workspace.");
            Directory.CreateDirectory(output);
            Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
            UnityEditor.SceneManagement.EditorSceneManager.NewScene(UnityEditor.SceneManagement.NewSceneSetup.EmptyScene);
            Home.HomeAcceptanceLauncher.ConfigurePortraitGameView(450, 800);
            AssetDatabase.DisallowAutoRefresh();
            SessionState.SetString(Key, Path.GetFullPath(output));
            EditorApplication.isPlaying = true;
        }

        [InitializeOnLoadMethod]
        static void Restore()
        {
            EditorApplication.playModeStateChanged += state =>
            {
                if (state != PlayModeStateChange.EnteredPlayMode) return;
                string output = SessionState.GetString(Key, "");
                if (output.Length == 0) return;
                SessionState.EraseString(Key);
                new GameObject("ResourceLoadingAcceptance").AddComponent<Runner>().Begin(output);
            };
        }

        public sealed class Runner : MonoBehaviour
        {
            [Serializable] sealed class Timing { public string name; public double milliseconds; }
            [Serializable] sealed class Result { public bool passed; public string error; public List<Timing> timings = new List<Timing>(); public double longestFrameMilliseconds; }
            readonly Result result = new Result();
            string output;
            double previousFrame;
            double deadline;
            public void Begin(string directory) { output = directory; Application.runInBackground = true; previousFrame = Time.realtimeSinceStartupAsDouble; deadline = previousFrame + 600; StartCoroutine(Guard(Body())); }
            T Measure<T>(string name, Func<T> action)
            {
                var watch = Stopwatch.StartNew();
                try { return action(); }
                finally { result.timings.Add(new Timing { name = name, milliseconds = watch.Elapsed.TotalMilliseconds }); UnityEngine.Debug.Log("[ResourceLoading] " + name + " " + watch.Elapsed.TotalMilliseconds.ToString("F1") + " ms"); }
            }
            void Update()
            {
                double now = Time.realtimeSinceStartupAsDouble;
                if (previousFrame > 0) result.longestFrameMilliseconds = Math.Max(result.longestFrameMilliseconds, (now - previousFrame) * 1000);
                previousFrame = now;
            }
            IEnumerator Guard(IEnumerator body)
            {
                var stack = new Stack<IEnumerator>(); stack.Push(body);
                while (stack.Count > 0)
                {
                    object next;
                    try
                    {
                        if (Time.realtimeSinceStartupAsDouble > deadline) throw new TimeoutException("Resource loading diagnostic exceeded its deadline.");
                        var current = stack.Peek();
                        if (!current.MoveNext()) { stack.Pop(); continue; }
                        next = current.Current;
                        if (next is IEnumerator nested) { stack.Push(nested); continue; }
                    }
                    catch (Exception error) { result.error = error.ToString(); Finish(); yield break; }
                    yield return next;
                }
                result.passed = true; Finish();
            }
            void Finish()
            {
                File.WriteAllText(Path.Combine(output, "result.json"), JsonUtility.ToJson(result, true));
                EditorApplication.Exit(result.passed ? 0 : 1);
            }
            IEnumerator Capture(string name)
            {
                yield return null; yield return null;
                yield return new WaitForEndOfFrame();
                var screenshot = ScreenCapture.CaptureScreenshotAsTexture();
                if (screenshot == null || screenshot.width < 100 || screenshot.height < 100) throw new InvalidOperationException("No rendered diagnostic frame was available.");
                File.WriteAllBytes(Path.Combine(output, name + ".png"), screenshot.EncodeToPNG());
                Destroy(screenshot);
            }
            IEnumerator Body()
            {
                var assets = Measure("opening.payload", OpeningAssets.LoadDefault);
                var battlefield = Measure("opening.battlefield", () => OpeningBattlefield.Load(transform, UnityEngine.Debug.Log));
                var hud = Measure("opening.hud", OfficialBattleHudCatalog.LoadDefault);
                var ui = Measure("opening.ui", () => new OpeningUiView(assets.Ui, hud.Font, null, 60));
                var models = Measure("opening.models", OfficialBattleModelCatalog.LoadDefault);
                var playback = Measure("opening.playback", () => new OpeningFightPlayback(assets, ui, models, battlefield.UnitRoot, battlefield, () => false, UnityEngine.Debug.Log));
                var watch = Stopwatch.StartNew();
                yield return playback.Prepare();
                result.timings.Add(new Timing { name = "opening.units", milliseconds = watch.Elapsed.TotalMilliseconds });
                if (playback.SpawnedUnits != 18) throw new InvalidOperationException("Opening must retain all 18 original fighters.");
                yield return Capture("opening");
                playback.Dispose(); ui.Dispose(); battlefield.Dispose();
                yield return null;
                string saves = Path.Combine(output, "saves");
                var service = Measure("creation.rules", () => CharacterCreationOfflineService.OpenDefault(saves));
                string slot = service.CreateSlot();
                var draft = service.OpenDraft(slot); draft.name = "加载验证"; draft.body_type = "male";
                if (!service.TryCreateCharacter(slot, draft, out string error)) throw new InvalidOperationException(error);
                if (!service.TrySetInitialWeapon(slot, CharacterCreationOfflineService.SwordInitialWeaponType, out error)) throw new InvalidOperationException(error);
                var home = Measure("home.begin", () => HomeFeatureRuntime.Begin(slot, saves, null));
                home.TutorialAutoStartEnabled = false;
                if (home.Hud == null || home.Profile.Save.Player.CharacterName != draft.name) throw new InvalidOperationException("Home entry lost the created character.");
                yield return Capture("home");
                if (!CharacterCreationOfflineService.OpenDefault(saves).HasCharacter(slot)) throw new InvalidOperationException("Created character did not survive disk reload.");
                VerifyPanelFormats(home.Catalog);
                // Deferred data must retain the full original behavior when requested.
                if (home.NpcAssistanceCatalog == null || home.PetGachaAssets == null) throw new InvalidOperationException("Deferred home resources failed to load.");
                var combatAssets = OfficialCombatAssetCatalog.LoadDefault();
                var display = combatAssets.LoadMonsterPresentation();
                var combat = combatAssets.Load();
                foreach (int id in display.MonsterIds)
                    if (display.MonsterType(id) != combat.MonsterType(id) || display.MonsterName(id) != combat.MonsterName(id))
                        throw new InvalidOperationException("Recorded monster presentation differs for " + id);
                foreach (string sex in new[] { "male", "female" })
                {
                    var data = Zjcs.Offline.ProfessionUI.ProfessionNativeSkeletonData.LoadResource(sex);
                    if (!ReferenceEquals(data, Zjcs.Offline.ProfessionUI.ProfessionNativeSkeletonData.LoadResource(sex))) throw new InvalidOperationException("Player source was decoded twice.");
                    var first = data.CreateBonePose(); var second = data.CreateBonePose();
                    float original = second.LocalRotation(0);
                    first.SetRotation(0, original + 15);
                    if (second.LocalRotation(0) != original) throw new InvalidOperationException("Cached player data shares live pose state.");
                    var firstSlots = data.CreateSlotPose(first); var secondSlots = data.CreateSlotPose(second);
                    if (ReferenceEquals(firstSlots, secondSlots)) throw new InvalidOperationException("Cached player data shares slot state.");
                }
                home.CloseForNavigation();
                yield return null; yield return null;
                if (EventSystem.current == null) new GameObject("DiagnosticEventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
                var flow = new GameObject("DiagnosticOpeningFlow").AddComponent<CharacterOpeningFlow>();
                flow.Begin("loading-" + Guid.NewGuid().ToString("N"), () => { }, UnityEngine.Debug.Log);
                TMP_Text line = null;
                double dialogueDeadline = Time.realtimeSinceStartupAsDouble + 90;
                while (line == null)
                {
                    foreach (var text in FindObjectsOfType<TMP_Text>())
                        if (text.text.Contains("又到最后的时刻了")) { line = text; break; }
                    if (Time.realtimeSinceStartupAsDouble > dialogueDeadline) throw new TimeoutException("Asynchronous opening did not reach its original dialogue.");
                    yield return null;
                }
                string firstLine = line.text;
                yield return Capture("opening-dialogue");
                Button next = null;
                foreach (var button in FindObjectsOfType<Button>())
                    if (button.name.EndsWith("NextBtn", StringComparison.Ordinal) && button.gameObject.activeInHierarchy) { next = button; break; }
                if (next == null) throw new InvalidOperationException("Original dialogue NextBtn is unavailable.");
                for (int i = 0; i < 2; i++)
                {
                    var pointer = new PointerEventData(EventSystem.current) { button = PointerEventData.InputButton.Left };
                    ExecuteEvents.Execute(next.gameObject, pointer, ExecuteEvents.pointerClickHandler);
                    yield return null; yield return null;
                }
                if (line != null && line.text == firstLine) throw new InvalidOperationException("Process-local dialogue click did not advance the opening.");
                yield return Capture("opening-dialogue-advanced");
                flow.StopAllCoroutines();
                typeof(CharacterOpeningFlow).GetMethod("Cleanup", System.Reflection.BindingFlags.Instance | System.Reflection.BindingFlags.NonPublic).Invoke(flow, null);
                Destroy(flow.gameObject);
            }

            void VerifyPanelFormats(HomeAssetCatalog catalog)
            {
                string file = Path.Combine(output, "panel-format.json");
                string flat = "{\"panels\":[{\"key\":\"loading-format\",\"root\":{\"path\":\"Root\"},\"nodes\":[{\"path\":\"Root/Child\",\"parent_path\":\"Root\"}]}]}";
                string nested = "{\"panels\":[{\"key\":\"loading-format\",\"root\":{\"path\":\"Root\",\"children\":[{\"path\":\"Root/Child\"}]}}]}";
                foreach (string json in new[] { flat, nested, nested.Replace("children", "childr\\u0065n") })
                {
                    File.WriteAllText(file, json);
                    catalog.LoadPanelExtension(file);
                    var panel = catalog.Panel("loading-format");
                    if (panel?.root?.children == null || panel.root.children.Length != 1 || panel.root.children[0].path != "Root/Child")
                        throw new InvalidOperationException("Flat/nested/escaped-key UI hierarchy differs.");
                }
                File.WriteAllText(file, flat.Replace("\"path\":\"Root\"", "\"path\":\"Root\",\"children\":[{\"path\":\"Root/Other\"}]"));
                bool rejected = false;
                try { catalog.LoadPanelExtension(file); } catch (InvalidDataException) { rejected = true; }
                if (!rejected) throw new InvalidOperationException("Mixed flat and nested UI nodes were accepted.");
            }
        }
    }
}
