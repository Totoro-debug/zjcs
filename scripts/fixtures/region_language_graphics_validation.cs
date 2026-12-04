using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.UI;
using Common;
using Zjcs.Official.LanguageGraphics;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.Map13MiniMap;
using Zjcs.Official.World.NativeMap13Labels;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class RegionLanguageGraphicsValidation
{
    const string Active = "RegionLanguageGraphicsValidation.Active";
    static int checks, errors;
    [Serializable] sealed class Result { public bool passed; public int checks; public string error; }
    static RegionLanguageGraphicsValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Active, false))
            {
                Application.runInBackground = true; AudioListener.volume = 0;
                Application.logMessageReceived += OnLog;
                new GameObject("NativeLanguageGraphicsChecks").AddComponent<Runner>();
            }
        };
    }
    public static void Run()
    {
        string project = Environment.GetEnvironmentVariable("ZJCS_LANGUAGE_GRAPHICS_PROJECT");
        if (string.IsNullOrEmpty(project) || Path.GetFullPath(Application.dataPath) != Path.Combine(Path.GetFullPath(project), "Assets"))
            throw new InvalidOperationException("Select the independent validation project.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        SessionState.SetBool(Active, true); EditorApplication.EnterPlaymode();
    }
    static void OnLog(string message, string stack, LogType type)
    { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; }
    static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); Debug.Log("REGION_LANGUAGE_CHECK("+(++checks)+"): "+message); }
    static void Finish(Exception failure)
    {
        Application.logMessageReceived -= OnLog;
        SessionState.SetBool(Active, false);
        if (failure == null && errors > 0) failure = new InvalidOperationException("Unexpected Unity errors: "+errors);
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), "region-language-result.json"),
            JsonUtility.ToJson(new Result { passed = failure == null, checks = checks, error = failure?.ToString() }, true));
        if (failure != null) Debug.LogException(failure);
        EditorApplication.Exit(failure == null ? 0 : 1);
    }
    sealed class Runner : MonoBehaviour
    {
        IEnumerator Start()
        {
            var test = Check();
            while (true)
            {
                bool more; Exception failure = null;
                try { more = test.MoveNext(); } catch (Exception error) { more = false; failure = error; }
                if (failure != null || !more) { Finish(failure); yield break; }
                yield return test.Current;
            }
        }
    }
    sealed class Language : ILanguageTypeService, IWorldLanguageTypeService
    {
        LanguageType current;
        Action<LanguageType> changed;
        public int Subscribers;
        public LanguageType CurrentLanguage { get => current; set { current = value; changed?.Invoke(value); } }
        public bool IsShowLanguageKey { get; set; }
        public bool IsShowMissingKeyText { get; set; }
        public event Action<LanguageType> OnLanguageChanged { add { changed += value; Subscribers++; } remove { changed -= value; Subscribers--; } }
    }
    sealed class Registry : IWorldLanguageUIRegistry, IWorldLanguageGraphicResources
    {
        public int Registered, Unregistered;
        public void RegisterMultiLanguageUI(WorldMultiLanguageUI component) { Registered++; }
        public void UnregisterMultiLanguageUI(WorldMultiLanguageUI component) { Unregistered++; }
        public IWorldLanguageSpriteHandle LoadSprite(string path) => throw new InvalidOperationException("Regional sprites use their original serialized references.");
    }
    struct ImageEntry { public LanguageType Language; public Sprite Sprite; }
    struct RegionEntry { public RegionCodeEnum Region; public ImageEntry[] Images; }
    static ImageEntry Pair(LanguageType language, Sprite sprite) => new ImageEntry { Language=language, Sprite=sprite };
    static RegionEntry Region(RegionCodeEnum region, params ImageEntry[] pairs) => new RegionEntry { Region=region, Images=pairs };
    static object SerializedMap(Type type, IEnumerable<KeyValuePair<object,object>> pairs)
    {
        var result = Activator.CreateInstance(type,true);
        var list = (IList)type.GetField("Pairs").GetValue(result);
        var pairType = list.GetType().GetGenericArguments()[0];
        foreach(var entry in pairs)
        {
            var pair = Activator.CreateInstance(pairType);
            pairType.GetField("Key").SetValue(pair,entry.Key);
            pairType.GetField("Value").SetValue(pair,entry.Value);
            list.Add(pair);
        }
        return result;
    }
    static LanguageRegionImageConfig Config(params RegionEntry[] regions)
    {
        var result = ScriptableObject.CreateInstance<LanguageRegionImageConfig>();
        const System.Reflection.BindingFlags flags = System.Reflection.BindingFlags.Instance|System.Reflection.BindingFlags.NonPublic;
        typeof(LanguageRegionImageConfig).GetField("mDefaultRegion",flags).SetValue(result,RegionCodeEnum.JP);
        var field = typeof(LanguageRegionImageConfig).GetField("mImageDict",flags);
        var innerType = field.FieldType.GetGenericArguments()[1];
        var outer = new List<KeyValuePair<object,object>>();
        foreach(var region in regions)
        {
            var entries = new List<KeyValuePair<object,object>>();
            foreach(var image in region.Images) entries.Add(new KeyValuePair<object,object>(image.Language,image.Sprite));
            outer.Add(new KeyValuePair<object,object>(region.Region,SerializedMap(innerType,entries)));
        }
        field.SetValue(result,SerializedMap(field.FieldType,outer));
        return result;
    }
    static IEnumerator Check()
    {
        // Synthetic data exercises branches; no replacement artwork enters runtime assets.
        var texture = new Texture2D(2,2);
        var first = Sprite.Create(texture,new Rect(0,0,2,2),Vector2.zero);
        var second = Sprite.Create(texture,new Rect(0,0,2,2),Vector2.one);
        var cn = Region(RegionCodeEnum.CN,Pair(LanguageType.zh_CN,first),Pair(LanguageType.en_US,second),Pair(LanguageType.ko,null));
        var jp = Region(RegionCodeEnum.JP,Pair(LanguageType.zh_CN,second));
        var config = Config(cn,jp);
        Require(config.GetSprite(LanguageType.zh_CN)==first,"Original CN region wins over the configured default region");
        Require(config.GetSprite(LanguageType.en_US)==second,"Exact language selects its serialized sprite");
        Require(config.GetSprite(LanguageType.ja)==first,"Missing language falls back to the configured default language");
        Require(config.GetSprite(LanguageType.ko)==null,"An explicitly configured null sprite is preserved");
        var fallback = Config(jp);
        Require(fallback.GetSprite(LanguageType.zh_CN)==second,"Missing CN region selects the configured default region");
        var duplicate = Config(Region(RegionCodeEnum.CN,Pair(LanguageType.zh_CN,first),Pair(LanguageType.zh_CN,second)));
        Require(duplicate.GetSprite(LanguageType.zh_CN)==second,"Native serialized dictionary keeps the last duplicate language");
        var duplicateRegion = Config(cn,Region(RegionCodeEnum.CN,Pair(LanguageType.zh_CN,second)));
        Require(duplicateRegion.GetSprite(LanguageType.zh_CN)==second,"Native serialized dictionary keeps the last duplicate region");
        var missing = Config(Region(RegionCodeEnum.CN,Pair(LanguageType.en_US,first)));
        bool rejected = false;
        try { missing.GetSprite(LanguageType.ja); } catch (KeyNotFoundException) { rejected = true; }
        Require(rejected,"An absent default-language entry retains the native lookup failure");
        var language = new Language(); var registry = new Registry();
        var imageRoot = new GameObject("RegionalImage",typeof(RectTransform)); imageRoot.SetActive(false);
        var image = imageRoot.AddComponent<LanguageRegionImage>();
        typeof(LanguageRegionImage).GetField("mConfig",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(image,config);
        image.Configure(registry,language,registry); imageRoot.SetActive(true); yield return null;
        Require(registry.Registered==1 && imageRoot.GetComponent<Image>().sprite==first,"Real Awake/Start register and refresh the native regional image");
        image.Refresh(LanguageType.en_US);
        Require(imageRoot.GetComponent<Image>().sprite==second,"Native component changes its actual Unity Image sprite");
        var groups = ScriptableObject.CreateInstance<LanguageGroupConfig>();
        groups.LanguageGroupMappingDict = new MonoDictionary<LanguageGroup,List<LanguageType>>();
        groups.LanguageGroupMappingDict.Add(LanguageGroup.Zh,new List<LanguageType>{LanguageType.zh_CN});
        groups.LanguageGroupMappingDict.Add(LanguageGroup.West,new List<LanguageType>{LanguageType.en_US});
        var sizeRoot = new GameObject("NativeLanguageSizing",typeof(RectTransform),typeof(LayoutElement)); sizeRoot.SetActive(false);
        var rect = sizeRoot.GetComponent<RectTransform>(); rect.sizeDelta=new Vector2(101,73);
        var layout = sizeRoot.GetComponent<LayoutElement>();
        var sizing = sizeRoot.AddComponent<MultiLanguageImgControler>();
        var sizes = new MonoDictionary<LanguageGroup,MultiLanguageImgControler.SizeSetting>();
        sizes.Add(LanguageGroup.Zh,new MultiLanguageImgControler.SizeSetting{Width=459,Height=199.8f});
        sizes.Add(LanguageGroup.West,new MultiLanguageImgControler.SizeSetting{Width=356,Height=199.8f});
        typeof(MultiLanguageImgControler).GetField("mLanguageType2Size",System.Reflection.BindingFlags.NonPublic|System.Reflection.BindingFlags.Instance).SetValue(sizing,sizes);
        sizing.Configure(language,groups); sizeRoot.SetActive(true); yield return null;
        Require(language.Subscribers==1 && rect.sizeDelta==new Vector2(459,199.8f),"Actual enable binds one language event and applies the original Chinese size");
        Require(layout.preferredWidth==459 && Mathf.Approximately(layout.preferredHeight,199.8f),"Original resize synchronizes LayoutElement preferences");
        language.CurrentLanguage=LanguageType.en_US;
        Require(rect.sizeDelta==new Vector2(356,199.8f),"Language event selects the existing native West group");
        sizes.Remove(LanguageGroup.West); language.CurrentLanguage=LanguageType.en_US;
        Require(rect.sizeDelta==new Vector2(101,73) && layout.preferredWidth==101 && layout.preferredHeight==73,"Missing group size restores the size captured by actual Awake");
        sizeRoot.SetActive(false); language.CurrentLanguage=LanguageType.zh_CN;
        Require(language.Subscribers==0 && rect.sizeDelta==new Vector2(101,73),"Disable unsubscribes and prevents hidden updates");
        sizeRoot.SetActive(true); yield return null;
        Require(language.Subscribers==1 && rect.sizeDelta==new Vector2(459,199.8f),"Re-enable subscribes once and refreshes the current language");
        layout.preferredWidth=123; language.CurrentLanguage=LanguageType.zh_CN;
        Require(layout.preferredWidth==123,"Equal dimensions preserve the native no-layout-write branch");
        language.CurrentLanguage=LanguageType.th;
        Require(groups.GetLanguageGroupByType(LanguageType.th)==LanguageGroup.Zh,"Unmapped language reuses the existing native Chinese-group fallback");
        Object.Destroy(imageRoot); Object.Destroy(sizeRoot); yield return null;
        Require(registry.Unregistered==1 && language.Subscribers==0,"Actual destruction unregisters the image and removes language events");
        foreach(var asset in new Object[]{first,second,texture,config,fallback,duplicate,duplicateRegion,missing,groups}) Object.Destroy(asset);
        yield return null;
        Require(errors==0,"No Unity errors during real component lifecycles");
    }
}
