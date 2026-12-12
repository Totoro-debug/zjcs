// Validate the changed lock-prefab layout in an isolated copy of the real project.
using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Offline.State;
using Object = UnityEngine.Object;

namespace Zjcs.Editor.Map14
{
    public static class CurrentMap14LockFormatValidation
    {
        private const string Prefix = "Zjcs.CurrentMap14LockFormat.";
        [Serializable] private sealed class Input { public string manifest, plan_sha256; public Row[] rows; }
        [Serializable] private sealed class Row
        {
            public string path, asset_path, staged_path, sha256, previous_sha256, guid;
            public long file_id;
            public int game_objects;
        }
        [Serializable] private sealed class Baseline
        {
            public string path, guid, hierarchy, component_types;
            public long file_id;
            public int game_objects, missing_scripts;
        }
        [Serializable] private sealed class ImportResult { public bool completed; public Baseline[] rows; }
        [Serializable] private sealed class Result
        {
            public bool completed, map_entry_passed, map_restore_passed;
            public string manifest, plan_sha256, engine;
            public int imported_prefabs, runtime_instantiated_prefabs;
            public Row[] outputs;
            public string limitation;
        }
        private static string Output => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR")
            ?? throw new InvalidDataException("An isolated validation directory is required.");
        private static Input Plan => JsonUtility.FromJson<Input>(File.ReadAllText(Path.Combine(Output, "input.json")));
        public static bool IsRestorePass => SessionState.GetBool(Prefix + "restore", false);
        public static string ScreenshotName => IsRestorePass ? "map14-lock-restored.png" : "map14-lock-entry.png";

        [InitializeOnLoadMethod]
        private static void Hook()
        {
            if (!SessionState.GetBool(Prefix + "active", false)) return;
            EditorApplication.playModeStateChanged -= OnMode;
            EditorApplication.playModeStateChanged += OnMode;
        }

        public static void Run()
        {
            try
            {
                SessionState.SetBool(Prefix + "restore", false);
                SessionState.SetBool(Prefix + "active", true);
                SessionState.SetInt(Prefix + "instances", 0);
                SessionState.EraseString(Prefix + "slot");
                var plan = Plan;
                Require(plan.rows != null && plan.rows.Length > 0, "No changed prefabs selected.");
                var before = plan.rows.Select(row => Describe(row, true)).ToArray();
                File.WriteAllText(Path.Combine(Output, "import-before.json"), JsonUtility.ToJson(new ImportResult { rows = before }, true));
                AssetDatabase.StartAssetEditing();
                try
                {
                    foreach (var row in plan.rows)
                    {
                        Require(Sha(File.ReadAllBytes(row.staged_path)) == row.sha256, "Staged current payload changed: " + row.path);
                        string target = Path.GetFullPath(Path.Combine(Application.dataPath, "..", row.asset_path));
                        Require(target.StartsWith(Path.GetFullPath(Application.dataPath) + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase), "Asset target escapes project.");
                        File.Copy(row.staged_path, target, true);
                        AssetDatabase.ImportAsset(row.asset_path, ImportAssetOptions.ForceUpdate);
                    }
                }
                finally { AssetDatabase.StopAssetEditing(); }
                AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
                var after = plan.rows.Select(row => Describe(row, false)).ToArray();
                File.WriteAllText(Path.Combine(Output, "import-after.json"), JsonUtility.ToJson(new ImportResult { rows = after }, true));
                for (int i = 0; i < before.Length; i++)
                {
                    Require(JsonUtility.ToJson(before[i]) == JsonUtility.ToJson(after[i]),
                        "Changed layout alters hierarchy, component identity, missing-script count or local pose: " + plan.rows[i].path);
                }
                File.WriteAllText(Path.Combine(Output, "import-result.json"), JsonUtility.ToJson(new ImportResult { completed = true, rows = after }, true));
                Debug.Log("Current Map14 lock format imported: " + after.Length + " original prefabs; all GUIDs/local IDs, hierarchy, component slots and existing script bindings retained.");
                EditorApplication.playModeStateChanged -= OnMode;
                EditorApplication.playModeStateChanged += OnMode;
                OfficialMap14EntityPrefabPlayAcceptance.Run();
            }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        private static Baseline Describe(Row row, bool previous)
        {
            string file = Path.GetFullPath(Path.Combine(Application.dataPath, "..", row.asset_path));
            Require(Sha(File.ReadAllBytes(file)) == (previous ? row.previous_sha256 : row.sha256), "Unexpected imported payload: " + row.path);
            var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(row.asset_path);
            Require(prefab, "Unity cannot import the native prefab: " + row.path);
            Require(AssetDatabase.TryGetGUIDAndLocalFileIdentifier(prefab, out string guid, out long id), "Missing native loading identity.");
            Require(guid == row.guid && id == row.file_id, "Native GUID or root local ID changed: " + row.path);
            var nodes = prefab.GetComponentsInChildren<Transform>(true);
            Require(nodes.Length == row.game_objects, "Original native hierarchy count changed: " + row.path);
            string hierarchy = string.Join("\n", nodes.Select(t =>
                t.name + "|" + t.GetSiblingIndex() + "|" + t.localPosition.ToString("R") + "|" + t.localRotation.ToString("R") + "|" + t.localScale.ToString("R")));
            string components = string.Join("\n", nodes.Select(t => string.Join("|", t.GetComponents<Component>()
                .Select(c => c ? c.GetType().FullName : "<missing historical script>"))));
            return new Baseline { path = row.path, guid = guid, file_id = id, hierarchy = hierarchy,
                component_types = components, game_objects = nodes.Length,
                missing_scripts = nodes.Sum(t => GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject)) };
        }

        public static IEnumerator CaptureFrame(GameObject ui)
        {
            for (int i = 0; i < 4; i++) yield return null;
            var target = new RenderTexture(450, 800, 24, RenderTextureFormat.ARGB32);
            var request = new RenderPipeline.StandardRequest { destination = target };
            var cameras = Object.FindObjectsOfType<Camera>().Where(c => c.enabled && c.gameObject.activeInHierarchy
                && c.cameraType == CameraType.Game).OrderBy(c => c.targetTexture != null)
                .ThenBy(c => c != Camera.main).ThenBy(c => c.depth).ToArray();
            var camera = cameras.FirstOrDefault(c => GraphicsSettings.currentRenderPipeline == null
                || RenderPipeline.SupportsRenderRequest(c, request));
            Require(camera, "No actual formal camera supports frame capture.");
            var canvases = ui.GetComponentsInChildren<Canvas>(true).Where(c => c.renderMode == RenderMode.ScreenSpaceOverlay).ToArray();
            var modes = canvases.Select(c => c.renderMode).ToArray();
            var canvasCameras = canvases.Select(c => c.worldCamera).ToArray();
            var distances = canvases.Select(c => c.planeDistance).ToArray();
            var oldTarget = camera.targetTexture;
            int oldMask = camera.cullingMask;
            float oldAspect = camera.aspect;
            var oldActive = RenderTexture.active;
            Texture2D image = null;
            try
            {
                target.Create();
                camera.targetTexture = target;
                camera.aspect = 450f / 800f;
                foreach (var transform in ui.GetComponentsInChildren<Transform>(true)) camera.cullingMask |= 1 << transform.gameObject.layer;
                foreach (var canvas in canvases)
                {
                    canvas.renderMode = RenderMode.ScreenSpaceCamera;
                    canvas.worldCamera = camera;
                    canvas.planeDistance = Mathf.Max(camera.nearClipPlane + .1f, 1f);
                }
                Canvas.ForceUpdateCanvases();
                if (GraphicsSettings.currentRenderPipeline != null) RenderPipeline.SubmitRenderRequest(camera, request);
                else camera.Render();
                RenderTexture.active = target;
                image = new Texture2D(450, 800, TextureFormat.RGBA32, false);
                image.ReadPixels(new Rect(0, 0, 450, 800), 0, 0);
                image.Apply(false, false);
                Require(image.GetPixels32().Count(p => p.r > 24 || p.g > 24 || p.b > 24) > 100, "Formal frame capture is empty.");
                File.WriteAllBytes(Path.Combine(Output, ScreenshotName), image.EncodeToPNG());
            }
            finally
            {
                RenderTexture.active = oldActive;
                for (int i = 0; i < canvases.Length; i++)
                {
                    canvases[i].renderMode = modes[i]; canvases[i].worldCamera = canvasCameras[i]; canvases[i].planeDistance = distances[i];
                }
                camera.targetTexture = oldTarget; camera.cullingMask = oldMask; camera.aspect = oldAspect;
                if (image) Object.Destroy(image);
                target.Release(); Object.Destroy(target);
            }
        }

        private static void OnMode(PlayModeStateChange state)
        {
            if (state != PlayModeStateChange.EnteredPlayMode || IsRestorePass) return;
            new GameObject("Current lock format runtime instantiation").AddComponent<InstanceRunner>().StartCoroutine(InstantiateAll());
        }

        private static IEnumerator InstantiateAll()
        {
            Application.runInBackground = true;
            AudioListener.pause = true;
            AudioListener.volume = 0;
            int count = 0;
            var parent = new GameObject("Isolated native lock prefab instances");
            parent.transform.position = new Vector3(10000, 10000, 0);
            foreach (var row in Plan.rows)
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(row.asset_path);
                var instance = Object.Instantiate(prefab, parent.transform, false);
                Require(instance && instance.GetComponentsInChildren<Transform>(true).Length == row.game_objects,
                    "Native prefab runtime instantiation changed: " + row.path);
                count++;
            }
            yield return null;
            yield return null;
            SessionState.SetInt(Prefix + "instances", count);
            Object.Destroy(parent);
            Debug.Log("Current Map14 lock format runtime instances: " + count);
        }

        public static string CreateOrRestoreSlot(ProfileSlotCatalog slots)
        {
            if (IsRestorePass)
            {
                string existing = SessionState.GetString(Prefix + "slot", "");
                Require(slots.Contains(existing) && File.Exists(slots.GetProgressPath(existing)), "Cold map restore requires the exact saved slot.");
                return existing;
            }
            string slot = slots.CreateSlot();
            SessionState.SetString(Prefix + "slot", slot);
            return slot;
        }

        public static void End(int code)
        {
            try { Finish(code); }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        private static void Finish(int code)
        {
            if (code != 0) { EditorApplication.Exit(code); return; }
            if (!IsRestorePass)
            {
                Require(SessionState.GetInt(Prefix + "instances", 0) == Plan.rows.Length, "Not every changed prefab was instantiated.");
                Require(File.Exists(Path.Combine(Output, ScreenshotName)), "Actual map entry screenshot is missing.");
                SessionState.SetBool(Prefix + "entry", true);
                SessionState.SetBool(Prefix + "restore", true);
                EditorApplication.delayCall += OfficialMap14EntityPrefabPlayAcceptance.Run;
                return;
            }
            var plan = Plan;
            Require(File.Exists(Path.Combine(Output, ScreenshotName)), "Actual restored-map screenshot is missing.");
            foreach (var row in plan.rows) Describe(row, false);
            var result = new Result { completed = true, manifest = plan.manifest, plan_sha256 = plan.plan_sha256,
                engine = Application.unityVersion, imported_prefabs = plan.rows.Length,
                runtime_instantiated_prefabs = SessionState.GetInt(Prefix + "instances", 0), outputs = plan.rows,
                map_entry_passed = SessionState.GetBool(Prefix + "entry", false), map_restore_passed = true,
                limitation = "Retains historical native script bindings and checks that no new missing component slots appear. This resource-format validation does not certify previously unbound native scripts or the migrated ECEntityLockView behavior." };
            File.WriteAllText(Path.Combine(Output, "unity-result.json"), JsonUtility.ToJson(result, true));
            SessionState.SetBool(Prefix + "active", false);
            Debug.Log("Current Map14 lock format passed: real prefab imports/instances, formal map entry and exact-slot cold restoration.");
            EditorApplication.Exit(0);
        }

        private static string Sha(byte[] data)
        { using (var hash = SHA256.Create()) return BitConverter.ToString(hash.ComputeHash(data)).Replace("-", "").ToLowerInvariant(); }
        private static void Require(bool value, string message)
        { if (!value) throw new InvalidDataException(message); }
        private sealed class InstanceRunner : MonoBehaviour { }
    }
}
