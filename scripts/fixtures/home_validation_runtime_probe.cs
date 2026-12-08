using System;
using System.Collections;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using Zjcs.Validation.HomeCommon;

[InitializeOnLoad]
public static class HomeValidationRuntimeProbe
{
    const string Active = "Zjcs.HomeValidationRuntimeProbe.Active";
    static string Work => HomeValidationWorkspace.Require(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
    static string Mode => Environment.GetEnvironmentVariable("ZJCS_HOME_RUNNER_PROBE");
    static int checks;

    static HomeValidationRuntimeProbe()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool(Active, false)) return;
            checks = 0;
            HomeValidationRuntime.Begin(Work, Active, "result.json", "HOME_RUNNER_PROBE_PASSED", Scenario,
                () => checks, () => Trace("cleanup"), Mode == "timeout" ? .5f : 15f);
        };
    }

    public static void Run()
    {
        HomeValidationWorkspace.Require(Work);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true);
        EditorApplication.EnterPlaymode();
    }

    static void Trace(string text) => File.AppendAllText(Path.Combine(Work, "cleanup.txt"), text + "\n");
    static IEnumerator Scenario()
    {
        try { yield return Nested(); checks++; }
        finally { Trace("outer-finally"); }
    }
    static IEnumerator Nested()
    {
        try {
            checks++; yield return null;
            if (Mode == "nested-failure") throw new InvalidOperationException("Expected nested scenario failure");
            if (Mode == "timeout") yield return new WaitForSeconds(30f);
            if (Mode == "logged-error") Debug.LogError("Expected captured Unity error");
            checks++;
        }
        finally { Trace("nested-finally"); }
    }
}
