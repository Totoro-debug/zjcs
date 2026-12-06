using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.HomeSceneUiControls;
using Object = UnityEngine.Object;

public static class HomeOutdoorControlsValidation
{
    static int checks;
    static readonly List<string> errors = new List<string>();
    static void Need(bool value, string message) { if (!value) throw new Exception(message); checks++; }
    static void OnLog(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors.Add(message); }

    sealed class Settings : IHomeRendererLightingSettings
    {
        public bool IsSupported { get; }
        public float Value = .72f;
        public int Writes;
        public Settings(bool supported) { IsSupported = supported; }
        public float ShadowlessLightTextureScale
        {
            get { if (!IsSupported) throw new Exception("An unsupported pipeline cannot read its missing member"); return Value; }
            set { if (!IsSupported) throw new Exception("An unsupported pipeline cannot write its missing member"); Value = value; Writes++; }
        }
    }

    public static void Run()
    {
        Application.logMessageReceived += OnLog;
        try {
            CheckSupported();
            CheckUnsupported();
            CheckInstalledPipeline();
            Need(errors.Count == 0, "Unexpected native control diagnostics: " + string.Join("; ", errors));
            Debug.Log("HOME_OUTDOOR_CONTROLS_PASSED: " + checks + " checks; original enable/disable restoration and optional pipeline boundary");
        } finally { Application.logMessageReceived -= OnLog; }
    }

    static void CheckSupported()
    {
        var root = new GameObject("OriginalSupportedLightOverride");
        root.SetActive(false);
        var state = new Settings(true);
        try {
            var control = root.AddComponent<HomeLightSettingOverride>();
            control.Settings = state;
            control.ShadowlessLightTextureScale = .23f;
            root.SetActive(true);
            Need(state.Value == .23f, "Enabling a supported original override applies its serialized scale");
            root.SetActive(false);
            Need(state.Value == .72f, "Disabling restores the exact captured renderer scale");
            state.Value = .91f;
            root.SetActive(true);
            Need(state.Value == .23f, "Re-enabling applies the override again");
            root.SetActive(false);
            Need(state.Value == .91f, "A new activation captures the renderer's current value");
            state.Value = .42f;
            root.SetActive(true);
            Object.DestroyImmediate(root); root = null;
            Need(state.Value == .42f && state.Writes == 6, "Destroying an active override restores its owner state exactly once");
        } finally { if (root) Object.DestroyImmediate(root); }
    }

    static void CheckUnsupported()
    {
        var root = new GameObject("OriginalUnsupportedLightOverride"); root.SetActive(false);
        var state = new Settings(false);
        try {
            var control = root.AddComponent<HomeLightSettingOverride>(); control.Settings = state;
            for (int i = 0; i < 3; i++) { root.SetActive(true); root.SetActive(false); }
            Need(state.Value == .72f && state.Writes == 0, "The original unsupported-feature branch never accesses the absent renderer member");
        } finally { Object.DestroyImmediate(root); }
    }

    static void CheckInstalledPipeline()
    {
        var root = new GameObject("InstalledPipelineLightOverride"); root.SetActive(false);
        var control = root.AddComponent<HomeLightSettingOverride>();
        var settings = control.Settings;
        float previous = settings.IsSupported ? settings.ShadowlessLightTextureScale : 0;
        try { root.SetActive(true); }
        finally { Object.DestroyImmediate(root); }
        Need(!settings.IsSupported || settings.ShadowlessLightTextureScale == previous,
            "The actual installed pipeline completes the original component lifecycle without retaining an override");
    }
}
