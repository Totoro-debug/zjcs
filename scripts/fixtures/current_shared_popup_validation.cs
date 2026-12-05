using System;
using System.IO;
using System.Threading;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

[InitializeOnLoad]
public static class CurrentSharedPopupValidation
{
    const string Active = "Zjcs.CurrentSharedPopupValidation.Active";
    static CurrentSharedPopupValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
                new GameObject("Current official popup validation").AddComponent<Runner>();
        };
    }
    public static void Run()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(work) || !File.Exists(Path.Combine(work, ".zjcs-validation.json"))
            || Path.GetFullPath(Application.dataPath) != Path.GetFullPath(Path.Combine(work, "popup-unity/Assets")))
            throw new InvalidOperationException("Use the owned popup validation project.");
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    public sealed class Runner : MonoBehaviour
    {
        string failure;
        void Observe(string message, string stack, LogType type)
        { if (CurrentWindowManagerChecks.ConsumeExpectedDiagnostic(message)) return;
          if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) failure ??= message; }
        async void Start()
        {
            Application.runInBackground = true; AudioListener.volume = 0;
            Application.logMessageReceived += Observe;
            try
            {
                using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(30));
                await CurrentSharedPopupChecks.Verify(deadline.Token);
                await CurrentWindowContainerChecks.Verify(deadline.Token);
                await CurrentWindowFactoryChecks.Verify(deadline.Token);
                await CurrentWindowManagerChecks.Verify(deadline.Token);
                if (failure != null) throw new InvalidOperationException("Popup logged an error: " + failure);
                Debug.Log("CURRENT_SHARED_POPUP_NATIVE_PASSED");
                SessionState.SetBool(Active, false); EditorApplication.Exit(0);
            }
            catch (Exception error)
            { Debug.LogException(error); SessionState.SetBool(Active, false); EditorApplication.Exit(1); }
        }
    }
}
