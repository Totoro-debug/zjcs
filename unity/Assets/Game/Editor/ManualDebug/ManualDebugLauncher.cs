using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

namespace Zjcs.Editor
{
    // A file request also works when this project is already open. No Player build is involved.
    [InitializeOnLoad]
    public static class ManualDebugLauncher
    {
        private const string Bootstrap = "Assets/Game/Scenes/Bootstrap.unity";
        private const string PendingKey = "Zjcs.ManualDebug.Pending";
        private const string WindowKey = "Zjcs.ManualDebug.UtilityWindow";
        private static readonly string Request = Path.GetFullPath(Path.Combine(Application.dataPath,
            "../Library/ZjcsManualDebug.request"));
        private static double nextPoll;

        static ManualDebugLauncher()
        {
            EditorApplication.update += Poll;
        }

        [MenuItem("Zjcs/Debug/Start Manual Game")]
        public static void Start()
        {
            if (EditorApplication.isPlayingOrWillChangePlaymode)
            {
                ShowManualWindow();
                return;
            }
            // Refresh first, then survive any assembly reload before entering Play Mode.
            SessionState.SetBool(PendingKey, true);
            AssetDatabase.Refresh();
        }

        [MenuItem("Zjcs/Debug/Stop Manual Game")]
        public static void Stop()
        {
            SessionState.SetBool(PendingKey, false);
            EditorApplication.isPlaying = false;
        }

        private static void Poll()
        {
            if (EditorApplication.timeSinceStartup < nextPoll) return;
            nextPoll = EditorApplication.timeSinceStartup + .5;
            if (EditorApplication.isCompiling || EditorApplication.isUpdating) return;
            try
            {
                if (File.Exists(Request))
                {
                    string action = File.ReadAllText(Request).Trim();
                    File.Delete(Request);
                    if (action == "stop") { Stop(); return; }
                    if (action == "window") { ShowManualWindow(); return; }
                    if (action != "start") throw new InvalidOperationException("Unknown manual debug request.");
                    Start();
                    return;
                }
                if (!SessionState.GetBool(PendingKey, false)) return;
                SessionState.SetBool(PendingKey, false);
                if (EditorApplication.isPlayingOrWillChangePlaymode) return;
                var scene = AssetDatabase.LoadAssetAtPath<SceneAsset>(Bootstrap);
                if (scene == null) throw new InvalidOperationException("Game bootstrap scene is missing.");
                // Do not replace or save the user's currently open scenes.
                EditorSceneManager.playModeStartScene = scene;
                ShowManualWindow();
                Debug.Log("Manual debug: starting the current workspace game without a Player build.");
                EditorApplication.EnterPlaymode();
            }
            catch (Exception error)
            {
                SessionState.SetBool(PendingKey, false);
                Debug.LogException(error);
            }
        }

        [MenuItem("Zjcs/Debug/Show Manual Game Window")]
        public static void ShowManualWindow()
        {
            // Automated validation retains its existing background-only window creation.
            if (!string.IsNullOrEmpty(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR")))
            {
                Combat.BattleGameViewInput.Focus();
                ConfigurePortrait();
                return;
            }
            var viewType = typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView", true);
            EditorWindow window = null;
            var previousBounds = new Rect(100, 100, 450, 821);
            foreach (EditorWindow candidate in Resources.FindObjectsOfTypeAll(viewType))
            {
                if (candidate.titleContent.text != "Zjcs Manual Debug") continue;
                if (SessionState.GetInt(WindowKey, 0) == candidate.GetInstanceID())
                {
                    window = candidate;
                    break;
                }
                previousBounds = candidate.position;
                candidate.Close();
            }
            if (window == null)
            {
                window = (EditorWindow)ScriptableObject.CreateInstance(viewType);
                window.titleContent = new GUIContent("Zjcs Manual Debug");
                window.minSize = new Vector2(270, 400);
                window.maxSize = new Vector2(7680, 4320);
                window.position = previousBounds;
                // Let Unity create a supported floating utility window with a native caption.
                window.ShowUtility();
                SessionState.SetInt(WindowKey, window.GetInstanceID());
            }
            ConfigurePortrait();
            window.Repaint();
        }

        private static void ConfigurePortrait()
        {
            const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance
                | System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.NonPublic;
            var editor = typeof(EditorWindow).Assembly;
            var sizesType = editor.GetType("UnityEditor.GameViewSizes", true);
            var sizes = typeof(ScriptableSingleton<>).MakeGenericType(sizesType)
                .GetProperty("instance").GetValue(null);
            var group = sizesType.GetMethod("GetGroup").Invoke(sizes, new[] {
                Enum.Parse(editor.GetType("UnityEditor.GameViewSizeGroupType", true), "Standalone") });
            int count = (int)group.GetType().GetMethod("GetTotalCount").Invoke(group, null);
            int selected = -1;
            for (int i = 0; i < count; i++)
            {
                var size = group.GetType().GetMethod("GetGameViewSize").Invoke(group, new object[] { i });
                if ((int)size.GetType().GetProperty("width").GetValue(size) == 450
                    && (int)size.GetType().GetProperty("height").GetValue(size) == 800) { selected = i; break; }
            }
            if (selected < 0)
            {
                var size = Activator.CreateInstance(editor.GetType("UnityEditor.GameViewSize", true), flags,
                    null, new[] { Enum.ToObject(editor.GetType("UnityEditor.GameViewSizeType", true), 1),
                        (object)450, 800, "Zjcs Manual Debug" }, null);
                group.GetType().GetMethod("AddCustomSize").Invoke(group, new[] { size });
                selected = count;
            }
            var viewType = editor.GetType("UnityEditor.GameView", true);
            foreach (EditorWindow view in Resources.FindObjectsOfTypeAll(viewType))
            {
                view.titleContent = new GUIContent("Zjcs Manual Debug");
                viewType.GetProperty("selectedSizeIndex", flags).SetValue(view, selected);
                view.Repaint();
            }
        }
    }
}
