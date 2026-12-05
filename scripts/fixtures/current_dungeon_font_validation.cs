using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using TMPro;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Presentation.Home;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentDungeonFontValidation
{
    const string Key = "CurrentDungeonFontValidation.Active";
    static CurrentDungeonFontValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Current dungeon font probe").AddComponent<CurrentDungeonFontRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Current dungeon font validation timed out"));
        };
    }
    public static void Run()
    {
        var work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (!Application.isBatchMode || !File.Exists(Path.Combine(work, ".zjcs-validation.json")))
            throw new InvalidOperationException("Quiet owned validation required");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Key, true);
        SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 300);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        var work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        File.WriteAllText(Path.Combine(work, "font-unity-result.json"), JsonUtility.ToJson(new Result {
            passed = error == null, error = error?.ToString(), plan_sha256 = File.ReadAllText(Path.Combine(work, "font-plan-sha.txt"))
        }, true));
        if (error != null) Debug.LogException(error);
        else Debug.Log("CURRENT_DUNGEON_FONT_PASSED");
        EditorApplication.Exit(error == null ? 0 : 1);
    }
    [Serializable] sealed class Result { public bool passed; public string error, plan_sha256; }
}

public sealed class CurrentDungeonFontRunner : MonoBehaviour
{
    [Serializable] sealed class Fixture
    {
        public string font_path, material_path, atlas_path, regional_path;
        public int glyphs, characters; public Label[] labels;
    }
    [Serializable] sealed class Label { public string path, key; public long object_id, text_id; }
    void Require(bool condition, string message) { if (!condition) throw new InvalidOperationException(message); }
    IEnumerator Start()
    {
        Exception error = null;
        try { Exercise(); } catch (Exception e) { error = e; }
        yield return null;
        CurrentDungeonFontValidation.Finish(error);
    }
    void Exercise()
    {
        string work = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var fixture = JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work, "font-fixture.json")));
        var font = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(fixture.font_path);
        var material = AssetDatabase.LoadAssetAtPath<Material>(fixture.material_path);
        var atlas = AssetDatabase.LoadAssetAtPath<Texture2D>(fixture.atlas_path);
        Require(font && material && atlas, "Current font, material or native atlas did not import as its actual type");
        Require(font.material == material && font.atlasTextures.Length == 1 && font.atlasTextures[0] == atlas,
            "Current font/material/atlas ownership mismatch");
        Require(material.mainTexture == atlas && atlas.width == 0 && atlas.height == 0 && atlas.format == TextureFormat.Alpha8,
            "Current native empty Alpha8 atlas changed");
        Require(font.glyphTable.Count == fixture.glyphs && font.characterTable.Count == fixture.characters,
            "Current initial glyph/character cache differs");
        Require(font.sourceFontFile == null && font.fallbackFontAssetTable.Count == 0, "Unexpected source-font or fallback substitution");
        Require(font.atlasPopulationMode == AtlasPopulationMode.Dynamic, "Current dynamic population mode changed");
        var regional = AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(fixture.regional_path);
        Require(regional && regional.sourceFontFile, "Existing actual zh_CN regional font closure is unavailable");
        GraphicsSettings.defaultRenderPipeline = null; QualitySettings.renderPipeline = null;
        var target = new RenderTexture(720, 360, 24, RenderTextureFormat.ARGB32); target.Create();
        var camera = new GameObject("Font validation camera").AddComponent<Camera>();
        camera.orthographic = true; camera.orthographicSize = 180; camera.transform.position = new Vector3(0, 0, -1000);
        camera.clearFlags = CameraClearFlags.SolidColor; camera.backgroundColor = new Color(.09f, .12f, .17f, 1); camera.targetTexture = target;
        var canvas = new GameObject("Original dungeon label probe", typeof(RectTransform), typeof(Canvas)).GetComponent<Canvas>();
        canvas.renderMode = RenderMode.WorldSpace; canvas.worldCamera = camera;
        ((RectTransform)canvas.transform).sizeDelta = new Vector2(720, 360);
        using (var ownedFont = new OfflineUiFontInstance(regional))
        using (var bindings = new DailyDungeonUiBindingModule(ownedFont.Font))
        {
            var localized = typeof(DailyDungeonUiBindingModule).GetMethod("LocalizedText", BindingFlags.Instance | BindingFlags.NonPublic);
            Require(localized != null, "Production dungeon localization entry is unavailable");
            int index = 0;
            foreach (var item in fixture.labels)
            {
                var prefab = AssetDatabase.LoadAssetAtPath<GameObject>(item.path);
                Require(prefab, "Original label component subset did not import");
                var instance = Object.Instantiate(prefab, canvas.transform, false);
                var text = instance.GetComponent<TMP_Text>();
                Require(text && text.font == font, "Original affected TMP label lost its existing font reference");
                var rect = text.rectTransform;
                rect.anchorMin = rect.anchorMax = new Vector2(.5f, .5f); rect.pivot = new Vector2(.5f, .5f);
                rect.sizeDelta = new Vector2(660, 130); rect.anchoredPosition = new Vector2(0, index++ == 0 ? 80 : -80);
                var language = instance.AddComponent<WorldMultiLanguageText>();
                language.FontProvider = () => ownedFont.Font;
                language.Localizer = key => (string)localized.Invoke(bindings, new object[] {key, new object[0]});
                int fontChanges = 0, textChanges = 0;
                language.OnFontChanged += () => fontChanges++;
                language.OnTextRefresh += () => textChanges++;
                language.SetKey(item.key);
                Require(text.font == ownedFont.Font && fontChanges == 1 && textChanges == 1,
                    "Production language refresh did not replace the initial regional font exactly once");
                Require(!string.IsNullOrEmpty(text.text) && text.text != item.key, "Actual dungeon language entry did not resolve");
                instance.SetActive(true);
                text.ForceMeshUpdate(true, true);
                Require(text.textInfo.characterCount > 0 && text.textInfo.meshInfo.Any(m => m.vertexCount > 0), "Localized dungeon label generated no geometry");
                foreach (var character in text.textInfo.characterInfo.Take(text.textInfo.characterCount))
                    if (character.isVisible) Require(character.character == character.textElement.unicode, "Regional font substituted a missing glyph");
                language.Refresh(); text.ForceMeshUpdate(true, true);
                Require(fontChanges == 1 && textChanges == 2, "Repeated language refresh changed font ownership");
                Debug.Log("CURRENT_DUNGEON_FONT_LABEL " + item.key + "=" + text.text);
            }
            Canvas.ForceUpdateCanvases(); camera.Render();
            var previous = RenderTexture.active; RenderTexture.active = target;
            var screenshot = new Texture2D(720, 360, TextureFormat.RGBA32, false);
            screenshot.ReadPixels(new Rect(0, 0, 720, 360), 0, 0); screenshot.Apply(); RenderTexture.active = previous;
            var pixels = screenshot.GetPixels32(); var background = pixels[0];
            Require(pixels.Count(p => Math.Abs(p.r-background.r)+Math.Abs(p.g-background.g)+Math.Abs(p.b-background.b) > 60) > 300,
                "Localized dungeon font render is blank");
            File.WriteAllBytes(Path.Combine(work, "current-dungeon-font.png"), screenshot.EncodeToPNG());
            Object.Destroy(screenshot);
        }
        Require(font.glyphTable.Count == fixture.glyphs && font.characterTable.Count == fixture.characters &&
            font.material == material && material.mainTexture == atlas, "Language rendering changed the installed source font");
        Object.Destroy(canvas.gameObject); Object.Destroy(camera.gameObject); target.Release(); Object.Destroy(target);
    }
}
