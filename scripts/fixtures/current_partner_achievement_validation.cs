using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentPartnerAchievementValidation
{
    static CurrentPartnerAchievementValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool("CurrentPartnerAchievement", false))
                new GameObject("CurrentPartnerAchievementValidation").AddComponent<CurrentPartnerAchievementRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool("CurrentPartnerAchievement", false) && EditorApplication.timeSinceStartup > SessionState.GetFloat("CurrentPartnerAchievement.Deadline", float.MaxValue))
                Finish(new TimeoutException("Current achievement validation timeout"));
        };
    }
    public static void Run()
    {
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool("CurrentPartnerAchievement", true);
        SessionState.SetFloat("CurrentPartnerAchievement.Deadline", (float)EditorApplication.timeSinceStartup + 240);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception exception)
    {
        SessionState.SetBool("CurrentPartnerAchievement", false);
        if (exception != null) Debug.LogException(exception);
        else Debug.Log("CURRENT_PARTNER_ACHIEVEMENT_PASSED: current standalone prefab, native row sorting and progress, simulated reward clicks, real isolated group claims, rollback, retry, disk reload and independent normal/star rewards.");
        EditorApplication.Exit(exception == null ? 0 : 1);
    }
}

public sealed class CurrentPartnerAchievementRunner : MonoBehaviour
{
    sealed class Localization : ILocalizationTextService
    {
        readonly OfficialPartnerAchievementAssetCatalog assets;
        public Localization(OfficialPartnerAchievementAssetCatalog assets) => this.assets = assets;
        public LanguageType CurrentLanguage => LanguageType.zh_CN;
        public void ReloadData() { }
        public bool ContainsKey(string key) => assets.Texts.ContainsKey(key);
        public bool TryGetOriginalText(string key, LanguageType language, out string value) => assets.Texts.TryGetValue(key, out value);
        public string GetText(string key, LanguageType language, params object[] args)
        {
            string text = assets.Texts.TryGetValue(key, out var value) ? value : key;
            return args.Length == 0 ? text : string.Format(text, args);
        }
        public string GetTextFormated(string key, LanguageType language, params object[] args) => GetText(key, language, args);
        public void SetReplacer(ITextReplacer replacer) { }
        public bool TryGetText(string key, LanguageType language, out string value) => TryGetOriginalText(key, language, out value);
        public bool TryGetText(string key, out string value) => TryGetOriginalText(key, CurrentLanguage, out value);
        public void AddDataProvider(ILanguageTextDataProvider provider) { }
    }
    int errors;
    IEnumerator Start()
    {
        var check = Check();
        while (true)
        {
            object current;
            try { if (!check.MoveNext()) break; current = check.Current; }
            catch (Exception exception) { CurrentPartnerAchievementValidation.Finish(exception); yield break; }
            yield return current;
        }
        CurrentPartnerAchievementValidation.Finish(errors == 0 ? null : new Exception("Unexpected current achievement errors: " + errors));
    }
    IEnumerator Check()
    {
        Application.logMessageReceived += (message, stack, type) => { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; };
        var assets = OfficialPartnerAchievementAssetCatalog.Load();
        LanguageManager.Initialize(new Localization(assets));
        var font = Object.Instantiate((TMP_FontAsset)assets.Common.RegionFont);
        font.atlasTextures = font.atlasTextures.Select(texture => Object.Instantiate(texture)).ToArray();
        font.material = Object.Instantiate(font.material); font.material.mainTexture = font.atlasTexture;
        typeof(TMP_FontAsset).GetField("m_SourceFontFile", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(font, assets.Common.SourceFont);
        font.fallbackFontAssetTable.Clear();
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        var camera = new GameObject("CurrentAchievementCamera", typeof(Camera)).GetComponent<Camera>();
        camera.transform.position = new Vector3(0, 0, -10); camera.backgroundColor = new Color(0.15f, 0.18f, 0.2f);
        camera.targetTexture = new RenderTexture(768, 1600, 24);
        var canvas = new GameObject("CurrentAchievementCanvas", typeof(RectTransform), typeof(Canvas), typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera; canvas.planeDistance = 1; canvas.scaleFactor = 768f / 1080;
        var events = new GameObject("SimulatedAchievementPointer", typeof(EventSystem)).GetComponent<EventSystem>();
        var check = PartnerAchievementUiValidation.Check(canvas.transform, camera, events, font);
        while (check.MoveNext()) yield return check.Current;
    }
}
