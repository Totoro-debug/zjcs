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
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentPartnerProfileValidation
{
    static CurrentPartnerProfileValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool("CurrentPartnerProfile", false))
                new GameObject("CurrentPartnerProfileValidation").AddComponent<CurrentPartnerProfileRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool("CurrentPartnerProfile", false) && EditorApplication.timeSinceStartup > SessionState.GetFloat("CurrentPartnerProfile.Deadline", float.MaxValue))
                Finish(new TimeoutException("Current profile validation timeout"));
        };
    }
    public static void Run()
    {
        Environment.SetEnvironmentVariable("ZJCS_BATTLE_INPUT_AUTOMATION", "1");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool("CurrentPartnerProfile", true);
        SessionState.SetFloat("CurrentPartnerProfile.Deadline", (float)EditorApplication.timeSinceStartup + 240);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception exception)
    {
        SessionState.SetBool("CurrentPartnerProfile", false);
        if (exception != null) Debug.LogException(exception);
        else Debug.Log("CURRENT_PARTNER_PROFILE_PASSED: current standalone prefab, native chapters, simulated pointer and scroll, real isolated reward transactions, rollback, retry and disk reload.");
        EditorApplication.Exit(exception == null ? 0 : 1);
    }
}

public sealed class CurrentPartnerProfileRunner : MonoBehaviour
{
    int errors;
    IEnumerator Start()
    {
        var check = Check();
        while (true)
        {
            object current;
            try { if (!check.MoveNext()) break; current = check.Current; }
            catch (Exception exception) { CurrentPartnerProfileValidation.Finish(exception); yield break; }
            yield return current;
        }
        CurrentPartnerProfileValidation.Finish(errors == 0 ? null : new Exception("Unexpected current profile errors: " + errors));
    }
    IEnumerator Check()
    {
        Application.logMessageReceived += (message, stack, type) => { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; };
        var assets = OfficialPartnerProfileAssetCatalog.Load();
        var font = Object.Instantiate((TMP_FontAsset)assets.Common.RegionFont);
        font.atlasTextures = font.atlasTextures.Select(texture => Object.Instantiate(texture)).ToArray();
        font.material = Object.Instantiate(font.material); font.material.mainTexture = font.atlasTexture;
        typeof(TMP_FontAsset).GetField("m_SourceFontFile", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(font, assets.Common.SourceFont);
        font.fallbackFontAssetTable.Clear();
        var pipeline = UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline = pipeline; QualitySettings.renderPipeline = pipeline;
        var camera = new GameObject("CurrentProfileCamera", typeof(Camera)).GetComponent<Camera>();
        camera.transform.position = new Vector3(0, 0, -10); camera.backgroundColor = new Color(0.15f, 0.18f, 0.2f);
        camera.targetTexture = new RenderTexture(768, 1600, 24);
        var canvas = new GameObject("CurrentProfileCanvas", typeof(RectTransform), typeof(Canvas), typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.ScreenSpaceCamera; canvas.worldCamera = camera; canvas.planeDistance = 1; canvas.scaleFactor = 768f / 1080;
        var events = new GameObject("SimulatedProfilePointer", typeof(EventSystem)).GetComponent<EventSystem>();
        var check = PartnerProfileUiValidation.Check(canvas.transform, camera, events, font);
        while (check.MoveNext()) yield return check.Current;
    }
}
