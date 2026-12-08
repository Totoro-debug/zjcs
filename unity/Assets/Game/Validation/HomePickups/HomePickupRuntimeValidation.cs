using System;
using System.Collections;
using System.Reflection;
#if UNITY_EDITOR
using UnityEditor;
#endif
using UnityEngine;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Presentation.Home;
using Zjcs.Validation.HomeCommon;

#if UNITY_EDITOR
[InitializeOnLoad]
#endif
public static partial class HomePickupRuntimeValidation
{
    public const string Argument = "--zjcs-validate-home-pickups";
    private const string Active = "Zjcs.HomePickupRuntimeValidation.Active";
    private static string work;
    private static HomeFeatureRuntime home;
    private static int checksCount;
    private static string Work => work;

    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void Boot()
    {
        work = HomeValidationWorkspace.FromCommandLine(Argument);
        if (work != null) BeginRunner();
    }

    private static void BeginRunner()
    {
        work = HomeValidationWorkspace.Require(work ?? Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        checksCount = 0;
        HomeValidationRuntime.Begin(work, Active, "pickup-result.json", "HOME_PICKUP_RUNTIME_PASSED",
            RunPickupChecks, () => checksCount, () => { try { home?.Close(); } finally { home = null; } });
    }

#if UNITY_EDITOR
    static HomePickupRuntimeValidation() => HomeValidationRuntime.RegisterEditor(Active, "pickup-result.json", BeginRunner);
    public static void Run() => HomeValidationRuntime.StartEditor(Active, "ZJCS_PICKUP_PROJECT");
#endif

    private static void Require(bool condition, string message)
    {
        if (!condition) throw new InvalidOperationException("CHECK FAILED: " + message);
        checksCount++;
        Debug.Log("CHECK(" + checksCount + "): " + message);
    }

    private static T Field<T>(object target, string name)
    {
        for (var type = target.GetType(); type != null; type = type.BaseType) {
            var field = type.GetField(name, BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic);
            if (field != null) return (T)field.GetValue(target);
        }
        throw new MissingFieldException(target.GetType().FullName, name);
    }

    private sealed class NativePointer : IHomeSceneClickPointer
    {
        private readonly HomeValidationScenePointer pointer = new HomeValidationScenePointer();
        public bool LeftDown => pointer.LeftDown;
        public bool LeftUp => pointer.LeftUp;
        public Vector2 Position => pointer.Position;
        public int Width => pointer.Width;
        public int Height => pointer.Height;
        public void ClickWorldPoint(HomeFeatureRuntime runtime, Vector3 point)
        {
            object input = Field<object>(runtime, "nativeSceneInput");
            pointer.ClickWorldPoint(runtime.Scene.Camera, point,
                () => input.GetType().GetMethod("Tick").Invoke(input, null),
                () => input.GetType().GetMethod("LateTick").Invoke(input, null));
        }
    }

    private static HomeFeatureRuntime OpenHome(string slot, string root, NativePointer pointer)
    {
        var instance = HomeFeatureRuntime.BeginWithNativePointer(slot, root, null, pointer);
        instance.TutorialAutoStartEnabled = false;
        return instance;
    }
    private static IEnumerator WaitFrames(int count) { for (int i = 0; i < count; i++) yield return null; }
    private static IEnumerator Capture(string filename) => HomeValidationRuntime.Capture(Work, filename, Require);
}
