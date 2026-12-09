using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.SceneManagement;
#endif
using UnityEngine;
using Object = UnityEngine.Object;

namespace Zjcs.Validation.HomeCommon
{
    // Lifecycle shared by opt-in Editor and Windows Player home scenarios.
    public sealed class HomeValidationRuntime : MonoBehaviour
    {
        [Serializable] private sealed class Result { public bool passed; public string error; public int checks; }
        private readonly Stack<IEnumerator> stack = new Stack<IEnumerator>();
        private string work, activeKey, resultFile, successMarker;
        private Func<int> countChecks;
        private Action cleanup;
        private float deadline;
        private int errors;
        private bool finished;

        public static void Begin(string directory, string key, string resultFilename, string marker,
            Func<IEnumerator> scenario, Func<int> checks, Action close, float timeoutSeconds = 900f)
        {
            string output = HomeValidationWorkspace.Require(directory);
            Application.runInBackground = true;
            AudioListener.volume = 0f;
            Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
            var go = new GameObject(key + ".Runner");
            Object.DontDestroyOnLoad(go);
            if (!Object.FindObjectOfType<AudioListener>()) go.AddComponent<AudioListener>();
            var runner = go.AddComponent<HomeValidationRuntime>();
            runner.work = output; runner.activeKey = key;
            runner.resultFile = resultFilename; runner.successMarker = marker;
            runner.countChecks = checks; runner.cleanup = close;
            runner.deadline = Time.realtimeSinceStartup + timeoutSeconds;
            Application.logMessageReceived += runner.OnLog;
            try { runner.stack.Push(scenario()); }
            catch (Exception failure) { runner.Finish(failure); }
        }

        private void Update()
        {
            if (!finished && Time.realtimeSinceStartup > deadline)
                Finish(new TimeoutException(activeKey + " timed out."));
        }

        private IEnumerator Start()
        {
            while (!finished && stack.Count > 0)
            {
                var current = stack.Peek();
                bool next;
                try { next = current.MoveNext(); }
                catch (Exception failure) { Finish(failure); yield break; }
                if (!next) {
                    stack.Pop();
                    try { (current as IDisposable)?.Dispose(); }
                    catch (Exception failure) { Finish(failure); yield break; }
                    continue;
                }
                if (current.Current is IEnumerator nested) stack.Push(nested);
                else yield return current.Current;
            }
            if (!finished) Finish(null);
        }

        private void OnLog(string text, string trace, LogType type)
        {
            if (type != LogType.Error && type != LogType.Exception && type != LogType.Assert) return;
            errors++;
            Debug.LogWarning("[CapturedError] " + text + "\n" + trace);
        }

        private void Finish(Exception error)
        {
            if (finished) return;
            finished = true;
#if UNITY_EDITOR
            SessionState.SetBool(activeKey, false);
#endif
            while (stack.Count > 0)
            {
                try { (stack.Pop() as IDisposable)?.Dispose(); }
                catch (Exception failure) { error ??= failure; }
            }
            try { cleanup?.Invoke(); }
            catch (Exception failure) { error ??= failure; }
            Application.logMessageReceived -= OnLog;
            if (error == null && errors > 0) error = new Exception("Unexpected Unity errors including cleanup: " + errors);
            if (error == null) Debug.Log(successMarker);
            else Debug.LogException(error);
            WriteResult(work, resultFile, error, countChecks?.Invoke() ?? 0);
            Exit(error == null ? 0 : 1);
        }

        private static void WriteResult(string directory, string filename, Exception error, int checks)
            => File.WriteAllText(Path.Combine(directory, filename), JsonUtility.ToJson(new Result {
                passed = error == null, error = error?.ToString(), checks = checks }, true));

        private static void Exit(int code)
        {
#if UNITY_EDITOR
            EditorApplication.Exit(code);
#else
            Application.Quit(code);
#endif
        }

        public static IEnumerator Capture(string directory, string filename, Action<bool, string> require)
        {
            yield return new WaitForEndOfFrame();
            Texture2D texture = ScreenCapture.CaptureScreenshotAsTexture();
            try
            {
                require(texture && texture.height > texture.width && texture.width >= 500 && texture.height >= 900,
                    "Rendered Game View screenshot must be portrait: " + (texture ? texture.width + "x" + texture.height : "null"));
                File.WriteAllBytes(Path.Combine(HomeValidationWorkspace.Require(directory), filename), texture.EncodeToPNG());
                int magenta = texture.GetPixels32().Count(pixel => pixel.r > 230 && pixel.b > 230 && pixel.g < 25);
                Debug.Log("FRAME " + filename + ": " + texture.width + "x" + texture.height + " magenta=" + magenta);
            }
            finally { if (texture) Object.Destroy(texture); }
        }

        public static IEnumerator CaptureScene(string directory, string filename, Camera camera,
            Action<bool, string> require)
        {
            yield return new WaitForEndOfFrame();
            require(camera != null, "The original scene camera is available for effect inspection");
            RenderTexture original = camera.targetTexture;
            RenderTexture active = RenderTexture.active;
            RenderTexture target = RenderTexture.GetTemporary(Screen.width, Screen.height, 24);
            Texture2D frame = null;
            try
            {
                camera.targetTexture = target;
                camera.Render();
                RenderTexture.active = target;
                frame = new Texture2D(Screen.width, Screen.height, TextureFormat.RGB24, false);
                frame.ReadPixels(new Rect(0, 0, Screen.width, Screen.height), 0, 0);
                frame.Apply();
                File.WriteAllBytes(Path.Combine(HomeValidationWorkspace.Require(directory), filename), frame.EncodeToPNG());
            }
            finally
            {
                camera.targetTexture = original;
                RenderTexture.active = active;
                RenderTexture.ReleaseTemporary(target);
                if (frame) Object.Destroy(frame);
            }
        }

#if UNITY_EDITOR
        public static void RegisterEditor(string key, string resultFilename, Action begin)
        {
            EditorApplication.playModeStateChanged += state => {
                if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(key, false)) {
                    ConfigurePortraitView();
                    begin();
                }
            };
            EditorApplication.update += () => {
                if (!SessionState.GetBool(key, false)
                    || EditorApplication.timeSinceStartup <= SessionState.GetFloat(key + ".Deadline", float.MaxValue)) return;
                var error = new TimeoutException(key + " timed out.");
                var live = Object.FindObjectOfType<HomeValidationRuntime>();
                if (live) live.Finish(error);
                else {
                    SessionState.SetBool(key, false);
                    WriteResult(HomeValidationWorkspace.Require(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR")), resultFilename, error, 0);
                    Debug.LogException(error);
                    Exit(1);
                }
            };
        }

        public static void StartEditor(string key, string projectVariable, float timeoutSeconds = 900f)
        {
            string project = Environment.GetEnvironmentVariable(projectVariable);
            if (string.IsNullOrEmpty(project)
                || Path.GetFullPath(Application.dataPath) != Path.Combine(Path.GetFullPath(project), "Assets"))
                throw new InvalidOperationException("Select the independent validation project explicitly.");
            HomeValidationWorkspace.Require(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
            Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
            ConfigurePortraitView();
            EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            SessionState.SetBool(key, true);
            SessionState.SetFloat(key + ".Deadline", (float)EditorApplication.timeSinceStartup + timeoutSeconds);
            EditorApplication.EnterPlaymode();
        }

        private static void ConfigurePortraitView()
            => Type.GetType("Zjcs.Editor.Home.HomeAcceptanceLauncher, Zjcs.Editor", true)
                .GetMethod("ConfigurePortraitGameView", System.Reflection.BindingFlags.Static | System.Reflection.BindingFlags.NonPublic)
                .Invoke(null, new object[] { 675, 1463 });
#endif
    }
}
