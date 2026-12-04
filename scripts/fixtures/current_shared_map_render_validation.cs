using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;
using Object = UnityEngine.Object;

namespace Zjcs.Editor.Map14
{
    public static class CurrentSharedMapRenderValidation
    {
        private const string Key = "Zjcs.CurrentSharedMapRender.";
        public static bool Restoring => SessionState.GetBool(Key + "restore", false);
        private static string Output => Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        private static string ImageName => Restoring ? "shared-map14-restored.png" : "shared-map14-moved.png";

        public static void Run()
        {
            SessionState.SetBool(Key + "restore", false);
            SessionState.EraseString(Key + "slot");
            SessionState.SetBool(Key + "moved", false);
            OfficialMap14EntityPrefabPlayAcceptance.Run();
        }

        public static string Slot(ProfileSlotCatalog slots)
        {
            if (Restoring)
            {
                string slot = SessionState.GetString(Key + "slot", "");
                Require(slots.Contains(slot) && File.Exists(slots.GetProgressPath(slot)), "The exact isolated slot must exist before cold restoration.");
                return slot;
            }
            string created = slots.CreateSlot();
            SessionState.SetString(Key + "slot", created);
            return created;
        }

        public static void VerifyPosition(object save, OfficialMap10EntityInfo entry)
        {
            var grid = Grid(save);
            int x = Restoring ? SessionState.GetInt(Key + "x", int.MinValue) : entry.Grid[0];
            int y = Restoring ? SessionState.GetInt(Key + "y", int.MinValue) : entry.Grid[1];
            Require(grid.X == x && grid.Y == y, "Formal map entry or exact-slot cold-restored position differs.");
        }

        public static void VerifyEntryDisplay(OfficialMap10EntityInfo entry, Component world)
        {
            // Official class 6000 is an empty birth-point marker. Dragon Country
            // displays its terrain through the native partition, not this marker.
            Require(entry.EntityClassId == 6000 && entry.ModelPath == "Map14/NativeEntity/empty",
                "The official empty birth-point binding changed.");
            Require(world && world.GetComponentsInChildren<Renderer>(true).Any(r => r.enabled && r.gameObject.activeInHierarchy),
                "The ready native partition has no active rendered content.");
        }

        public static IEnumerator MoveAndCapture(OfficialMainlineMapRuntime runtime, GameObject ui)
        {
            Application.runInBackground = true;
            AudioListener.pause = true;
            var field = typeof(OfficialMainlineMapRuntime).GetField("localSave", BindingFlags.Instance | BindingFlags.NonPublic);
            var start = Grid(field.GetValue(runtime));
            if (!Restoring)
            {
                bool moved = false;
                foreach (var direction in new[] { new MapGridPoint(0, -1), new MapGridPoint(-1, 0), new MapGridPoint(0, 1), new MapGridPoint(1, 0) })
                {
                    var target = start + direction;
                    if (!runtime.TryMove(target)) continue;
                    float deadline = Time.realtimeSinceStartup + 12f;
                    while (Time.realtimeSinceStartup < deadline)
                    {
                        if (Grid(field.GetValue(runtime)).Equals(target)) { moved = true; break; }
                        yield return null;
                    }
                    if (moved) break;
                }
                var actual = Grid(field.GetValue(runtime));
                Require(moved && !actual.Equals(start), "Simulated process-local map movement did not reach an adjacent grid.");
                SessionState.SetInt(Key + "x", actual.X);
                SessionState.SetInt(Key + "y", actual.Y);
                SessionState.SetBool(Key + "moved", true);
            }
            else Require(start.X == SessionState.GetInt(Key + "x", int.MinValue) && start.Y == SessionState.GetInt(Key + "y", int.MinValue), "Moved position was not restored from the same saved slot.");
            for (int i = 0; i < 4; i++) yield return null;
            var targetTexture = new RenderTexture(450, 800, 24, RenderTextureFormat.ARGB32);
            var request = new RenderPipeline.StandardRequest { destination = targetTexture };
            var camera = Object.FindObjectsOfType<Camera>().Where(c => c.enabled && c.gameObject.activeInHierarchy && c.cameraType == CameraType.Game)
                .OrderBy(c => c.targetTexture != null).ThenBy(c => c != Camera.main).ThenBy(c => c.depth)
                .FirstOrDefault(c => GraphicsSettings.currentRenderPipeline == null || RenderPipeline.SupportsRenderRequest(c, request));
            Require(camera, "The actual formal map camera is absent.");
            var canvases = ui.GetComponentsInChildren<Canvas>(true).Where(c => c.renderMode == RenderMode.ScreenSpaceOverlay).ToArray();
            var modes = canvases.Select(c => c.renderMode).ToArray();
            var cameras = canvases.Select(c => c.worldCamera).ToArray();
            var distances = canvases.Select(c => c.planeDistance).ToArray();
            var previousTarget = camera.targetTexture;
            var previousActive = RenderTexture.active;
            int previousMask = camera.cullingMask;
            float previousAspect = camera.aspect;
            Texture2D frame = null;
            try
            {
                targetTexture.Create();
                camera.targetTexture = targetTexture;
                camera.aspect = 450f / 800f;
                foreach (var t in ui.GetComponentsInChildren<Transform>(true)) camera.cullingMask |= 1 << t.gameObject.layer;
                foreach (var canvas in canvases) { canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera; canvas.planeDistance = Mathf.Max(camera.nearClipPlane + .1f, 1f); }
                Canvas.ForceUpdateCanvases();
                if (GraphicsSettings.currentRenderPipeline != null) RenderPipeline.SubmitRenderRequest(camera, request);
                else camera.Render();
                RenderTexture.active = targetTexture;
                frame = new Texture2D(450, 800, TextureFormat.RGBA32, false);
                frame.ReadPixels(new Rect(0, 0, 450, 800), 0, 0);
                frame.Apply(false, false);
                Require(frame.GetPixels32().Count(p => p.r > 24 || p.g > 24 || p.b > 24) > 100, "The formal map frame is empty.");
                File.WriteAllBytes(Path.Combine(Output, ImageName), frame.EncodeToPNG());
            }
            finally
            {
                RenderTexture.active = previousActive;
                for (int i = 0; i < canvases.Length; i++) { canvases[i].renderMode = modes[i]; canvases[i].worldCamera = cameras[i]; canvases[i].planeDistance = distances[i]; }
                camera.targetTexture = previousTarget; camera.aspect = previousAspect; camera.cullingMask = previousMask;
                if (frame) Object.Destroy(frame);
                targetTexture.Release(); Object.Destroy(targetTexture);
            }
        }

        public static void End(int result)
        {
            try
            {
                Require(result == 0 && SessionState.GetBool(Key + "moved", false), "The formal map run failed.");
                Require(File.Exists(Path.Combine(Output, ImageName)), "The actual map render is absent.");
                if (!Restoring)
                {
                    SessionState.SetBool(Key + "restore", true);
                    EditorApplication.delayCall += OfficialMap14EntityPrefabPlayAcceptance.Run;
                    return;
                }
                string work = Environment.GetEnvironmentVariable("ZJCS_SHARED_RESOURCE_WORK");
                string plan = Sha(File.ReadAllBytes(Path.Combine(work, "complete-shared-resource-plan.json")));
                File.WriteAllText(Path.Combine(Output, "shared-render-result.json"),
                    "{\"completed\":true,\"manifest\":\"911_156995\",\"plan_sha256\":\"" + plan + "\",\"map_class_id\":14,\"process_local_movement\":true,\"same_slot_cold_restore\":true,\"actual_camera_frames\":2}");
                Debug.Log("CURRENT_SHARED_MAP_RENDER_PASS: formal map entry, process-local movement and exact-slot cold restoration.");
                EditorApplication.Exit(0);
            }
            catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
        }

        private static MapGridPoint Grid(object save) => new MapGridPoint((int)save.GetType().GetField("gridX").GetValue(save), (int)save.GetType().GetField("gridY").GetValue(save));
        private static string Sha(byte[] raw)
        { using (var hash = SHA256.Create()) return BitConverter.ToString(hash.ComputeHash(raw)).Replace("-", "").ToLowerInvariant(); }
        private static void Require(bool value, string message)
        { if (!value) throw new InvalidDataException(message); }
    }
}
