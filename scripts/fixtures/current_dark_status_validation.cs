using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Offline.BattleNativePlayables;
using Zjcs.Official.BattleStatusPlayables;
using Zjcs.Official.EntityLifecycle;
using Zjcs.Official.EntityViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.StoryAttachment;
using Zjcs.Official.StoryFollowBone;
using Zjcs.Official.StoryPlayables;
using Zjcs.Presentation.Combat;
using Object = UnityEngine.Object;

namespace Zjcs.Editor
{
    public static class CurrentDarkStatusValidation
    {
        const string Key = "Zjcs.CurrentDarkStatusValidation";
        [InitializeOnLoadMethod] static void Hook()
        {
            EditorApplication.playModeStateChanged += state =>
            {
                if (!SessionState.GetBool(Key, false)) return;
                if (state == PlayModeStateChange.EnteredPlayMode)
                {
                    var runner = new GameObject("Current native dark status validation").AddComponent<CurrentDarkStatusRunner>();
                    runner.Completed = Finish;
                }
                if (state == PlayModeStateChange.EnteredEditMode)
                {
                    SessionState.SetBool(Key, false);
                    EditorApplication.delayCall += () => EditorApplication.Exit(SessionState.GetInt(Key + ".exit", 1));
                }
            };
        }
        public static void Run()
        {
            foreach (string name in new[] { "MyPlayableSequence", "MyPlayableFollowBone", "MyPlayableSound", "ApplyEnableOnPlay", "ApplyOnStopFadeOut" })
            {
                var scripts = AssetDatabase.FindAssets(name + " t:MonoScript");
                foreach (string guid in scripts)
                {
                    string path = AssetDatabase.GUIDToAssetPath(guid);
                    AssetDatabase.ImportAsset(path, ImportAssetOptions.ForceUpdate | ImportAssetOptions.ForceSynchronousImport);
                    var script = AssetDatabase.LoadAssetAtPath<MonoScript>(path);
                    Debug.Log("Current dark status script: " + path + " => " + script.GetClass());
                    if (script.GetClass() == null) throw new InvalidOperationException("Native script importer did not bind: " + path);
                }
            }
            foreach (string guid in AssetDatabase.FindAssets("t:Prefab", new[] { "Assets/Official/Combat/DarkStatus" }))
                AssetDatabase.ImportAsset(AssetDatabase.GUIDToAssetPath(guid), ImportAssetOptions.ForceUpdate);
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SessionState.SetBool(Key, true);
            SessionState.SetInt(Key + ".exit", 1);
            EditorApplication.isPlaying = true;
        }
        static void Finish(string error)
        {
            File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "current-dark-status-result.json"),
                JsonUtility.ToJson(new Result { passed = error == null, error = error, statuses = 1, lifecyclePasses = 2 }, true));
            SessionState.SetInt(Key + ".exit", error == null ? 0 : 1);
            EditorApplication.isPlaying = false;
        }
        [Serializable] sealed class Result { public bool passed; public string error; public int statuses, lifecyclePasses; }
    }

    public sealed class CurrentDarkStatusRunner : MonoBehaviour
    {
        sealed class Sound : IProfessionSoundHost
        {
            public readonly List<uint> Events = new List<uint>();
            public uint PostEvent(uint id, GameObject emitter) { Events.Add(id); return 0; }
        }
        public Action<string> Completed;
        int errors;
        void OnEnable() => Application.logMessageReceived += Observe;
        void OnDisable() => Application.logMessageReceived -= Observe;
        void Observe(string message, string trace, LogType type)
        { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
        static void Require(bool value, string reason)
        { if (!value) throw new InvalidOperationException("Current dark status: " + reason); }
        IEnumerator Start()
        {
            var routine = Check();
            while (true)
            {
                bool next;
                try { next = routine.MoveNext(); }
                catch (Exception error) { Debug.LogException(error); Completed?.Invoke(error.ToString()); yield break; }
                if (!next) break;
                yield return routine.Current;
            }
            Completed?.Invoke(errors == 0 ? null : "Runtime errors: " + errors);
        }
        IEnumerator Check()
        {
            string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
            var root = new GameObject("Actual status playback and native effects");
            var owner = new GameObject("Status owner attachment boundary"); owner.transform.SetParent(root.transform, false);
            owner.AddComponent<MyEntity>();
            var bone = new GameObject("body").transform; bone.SetParent(owner.transform, false);
            var attach = owner.AddComponent<AttachAgent>(); attach.myBoneNameList.Add("body"); attach.myBoneList.Add(bone); attach.Init();
            var creator = new GameObject("Status creator boundary"); creator.transform.SetParent(root.transform, false); creator.AddComponent<MyEntity>();
            var camera = new GameObject("Native effect raster camera").AddComponent<Camera>();
            camera.transform.SetParent(root.transform, false); camera.transform.position = new Vector3(0, 0, -10);
            camera.orthographic = true; camera.orthographicSize = 3; camera.clearFlags = CameraClearFlags.SolidColor;
            camera.backgroundColor = new Color(.04f, .04f, .04f); camera.gameObject.AddComponent<AudioListener>();
            var catalog = OfficialCombatAssetCatalog.LoadDefault().Load();
            var initial = new FightBattleCheckpoint { StageId = 1, RandomSeed = 23 };
            foreach (int id in new[] { 1, 2 })
            {
                var unit = new FightBattleUnitState { Id = id, CharacterType = 1, Hp = 100, MaxHp = 100 };
                unit.Turn.Id = id; initial.Units.Add(unit);
            }
            var template = catalog.CreateStatus(24222, 1, 2, 24222, 12950, 1295, 5, 20, 1);
            FightStatusLifecycle.Apply(initial.Units[0], template, 0, 24222);
            initial = FightBattleCheckpointSerializer.Load(FightBattleCheckpointSerializer.Save(initial));
            string snapshotPath = Path.Combine(work, "dark-status-checkpoint.json");
            File.WriteAllText(snapshotPath, FightBattleCheckpointSerializer.Save(initial));
            for (int pass = 0; pass < 2; pass++)
            {
                var checkpoint = pass == 0 ? initial : FightBattleCheckpointSerializer.Load(File.ReadAllText(snapshotPath));
                var unit = checkpoint.Units[0]; var status = unit.Statuses.Single();
                var sound = new Sound();
                using (var scope = new OfflineBattleNativePlayableScope(root.transform, sound))
                using (var playback = new OfficialBattleStatusPlayback(checkpoint, root.transform, scope,
                    id => id == 1 ? owner.transform : creator.transform, _ => true, "Combat/dark-status"))
                {
                    int starts = 0; scope.NativePlayableStarted += (_, __) => starts++;
                    if (pass == 0) playback.ApplyRecordedStatus(Event(FightBattleStatusViewEventKind.Start, unit, status));
                    else playback.Restore();
                    Require(playback.Count == 1, "actual formal consumer did not register the status");
                    var shell = root.GetComponentsInChildren<MyFightStatus>().Single();
                    var driver = shell.GetComponentInChildren<ECViewDriver>();
                    Require(driver && driver.GetView<ECFightStatusPlayableView>() != null, "current managed view failed to deserialize");
                    var declared = new HashSet<GameObject>(); driver.GetView<ECFightStatusPlayableView>().TryGetPlayables(ref declared);
                    Require(declared.Count == 1 && declared.All(p => p.GetComponentsInChildren<Component>(true).All(c => c != null)),
                        "native playable dependency has a missing script");
                    var observedState = shell.Context.State;
                    Require(Listeners(observedState) > 0 && shell.IconShowCustomCount == 3, "native counter/events did not initialize");
                    for (int frame = 0; frame < 45; frame++) { yield return null; scope.Tick(.03f); scope.LateTick(); camera.Render(); }
                    foreach (var particle in scope.PlayableSlot.GetComponentsInChildren<ParticleSystem>()) particle.Simulate(.5f, false, true, true);
                    Require(starts > 0, "actual original manager did not start the native graph");
                    Capture(camera, scope.PlayableSlot, Path.Combine(work, "dark-status-" + pass + ".png"));
                    var follow = scope.PlayableSlot.GetComponentsInChildren<MyPlayableFollowBone>().First(p => p.myAttach.myBoneName == "body");
                    var before = follow.myApplyComponent.transform.position;
                    bone.localPosition += new Vector3(.6f, .4f, 0);
                    for (int frame = 0; frame < 3; frame++) { yield return null; scope.Tick(.03f); scope.LateTick(); }
                    var delta = follow.myApplyComponent.transform.position - before;
                    Require(Mathf.Abs(delta.x - .6f) < .01f && Mathf.Abs(delta.y - .4f) < .01f, "native effect did not follow its body bone");
                    var calls = FightStatusTriggerRuntime.CollectRoundStartInvocations(unit, unit, checkpoint.Units, new FightRandomStream(23), catalog, status);
                    Require(calls.Count == 1, "actual round-start transition did not consume its invocation");
                    playback.ApplyRecordedStatus(Event(FightBattleStatusViewEventKind.Update, unit, status));
                    Require(shell.IconShowCustomCount == 2, "native counter did not track the remaining actual invocations");
                    FightStatusLifecycle.SetForbidden(unit, status, 2, true);
                    playback.ApplyRecordedStatus(Event(FightBattleStatusViewEventKind.Update, unit, status));
                    for (int frame = 0; frame < 45; frame++) { yield return null; scope.Tick(.03f); scope.LateTick(); }
                    FightStatusLifecycle.SetForbidden(unit, status, 2, false);
                    playback.ApplyRecordedStatus(Event(FightBattleStatusViewEventKind.Update, unit, status));
                    for (int frame = 0; frame < 30; frame++) { yield return null; scope.Tick(.03f); scope.LateTick(); camera.Render(); }
                    Capture(camera, scope.PlayableSlot, Path.Combine(work, "dark-status-resumed-" + pass + ".png"));
                    playback.ApplyRecordedStatus(Event(FightBattleStatusViewEventKind.End, unit, status));
                    for (int frame = 0; frame < 45; frame++) { yield return null; scope.Tick(.03f); scope.LateTick(); }
                    Require(playback.Count == 0 && Listeners(observedState) == 0, "formal consumer retained the status or its listeners");
                    Require(!owner.GetComponent<MyFightStatusAgent>().MyStatuses.Any(), "status agent retained the ended instance");
                    scope.RemoveAllPlayable(true);
                    Require(!scope.PlayableSlot.GetComponentsInChildren<Renderer>().Any(), "explicit native pool release retained renderers");
                    Debug.Log("Current dark status fresh/disk restore passed: " + pass + "; native sound events=" + sound.Events.Count);
                }
                yield return null;
            }
            Object.Destroy(root); yield return null;
            Require(errors == 0, "runtime errors occurred");
        }
        static FightBattleStatusViewEvent Event(FightBattleStatusViewEventKind kind, FightBattleUnitState unit, FightBattleStatusState status)
            => new FightBattleStatusViewEvent { Kind = kind, OwnerId = unit.Id, Status = FightBattleStatusViewState.Capture(status, unit) };
        static int Listeners(object state)
        {
            int count = 0;
            for (Type type = state.GetType(); type != null; type = type.BaseType)
                foreach (var field in type.GetFields(BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.DeclaredOnly))
                    if (field.GetValue(state) is Delegate callback) count += callback.GetInvocationList().Length;
            return count;
        }
        static void Capture(Camera camera, Transform effects, string path)
        {
            var renderers = effects.GetComponentsInChildren<Renderer>().Where(r => r.enabled).ToArray();
            Require(renderers.Length > 0, "the actual native graph has no active renderers");
            var bounds = renderers[0].bounds;
            foreach (var renderer in renderers)
            {
                bounds.Encapsulate(renderer.bounds);
                Require(renderer.sharedMaterials.All(m => m && m.shader && m.shader.isSupported && m.shader.name != "Hidden/InternalErrorShader"), "native Windows material is invalid");
            }
            camera.transform.position = bounds.center - new Vector3(0, 0, 10);
            camera.orthographicSize = Mathf.Max(bounds.size.x, bounds.size.y) * .65f + .2f;
            var target = new RenderTexture(640, 640, 24); var image = new Texture2D(640, 640, TextureFormat.RGBA32, false);
            var previous = RenderTexture.active; camera.targetTexture = target; camera.Render(); RenderTexture.active = target;
            image.ReadPixels(new Rect(0, 0, 640, 640), 0, 0); image.Apply();
            var pixels = image.GetPixels32(); var background = pixels[0];
            int visible = pixels.Count(p => Math.Abs(p.r - background.r) + Math.Abs(p.g - background.g) + Math.Abs(p.b - background.b) > 40);
            File.WriteAllBytes(path, image.EncodeToPNG());
            RenderTexture.active = previous; camera.targetTexture = null; Object.Destroy(image); Object.Destroy(target);
            Require(visible > 30, "the actual native renderer produced no visible pixels: " + visible);
            Debug.Log("Current native dark status raster pixels=" + visible);
        }
    }
}
