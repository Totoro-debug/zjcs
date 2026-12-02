using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Official.ProfessionUI;
using Object = UnityEngine.Object;

public static class CurrentGenJyuuFontValidation
{
    const string Pending="CurrentGenJyuuFontValidation.Pending";
    [Serializable] sealed class Fixture { public string font_path,material_path,atlas_path,source_font_path,source_font_sha256,font_name,config_path,config_sha256; public FontAssetFontConfig.Info config; }
    [Serializable] sealed class Result { public bool passed; public int visiblePixels,glyphs,characters,sourceLoads,releases,lifecycleChecks; public string error,graphicsDevice; }
    static readonly Result result=new Result();
    static string Work=>Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    static IEnumerator steps;
    static bool unexpected;
    static double deadline;
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("GenJyuu current font: "+message);}
    static string Hash(byte[] bytes){using(var h=SHA256.Create())return BitConverter.ToString(h.ComputeHash(bytes)).Replace("-","").ToLowerInvariant();}
    [InitializeOnLoadMethod] static void Initialize()
    {
        EditorApplication.playModeStateChanged+=state=>{if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Pending,false))EditorApplication.delayCall+=Begin;};
        if(EditorApplication.isPlaying&&SessionState.GetBool(Pending,false))EditorApplication.delayCall+=Begin;
    }
    public static void Run(){Require(Directory.Exists(Work),"isolated work directory");EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);SessionState.SetBool(Pending,true);EditorApplication.EnterPlaymode();}
    static void Begin(){if(!SessionState.GetBool(Pending,false))return;SessionState.SetBool(Pending,false);AudioListener.volume=0;Application.runInBackground=true;Application.logMessageReceived+=Observe;steps=Check();deadline=EditorApplication.timeSinceStartup+300;EditorApplication.update+=Advance;}
    static void Observe(string message,string trace,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)unexpected=true;}
    static void Advance()
    {
        try{Require(EditorApplication.timeSinceStartup<deadline,"deadline");if(steps.MoveNext()){EditorApplication.QueuePlayerLoopUpdate();return;}Require(!unexpected,"no runtime/import/graphics errors");result.passed=true;Finish(0);}
        catch(Exception error){result.error=error.ToString();Debug.LogException(error);Finish(1);}
    }
    static void Finish(int code){EditorApplication.update-=Advance;Application.logMessageReceived-=Observe;(steps as IDisposable)?.Dispose();steps=null;File.WriteAllText(Path.Combine(Work,"genjyuu-result.json"),JsonUtility.ToJson(result,true));EditorApplication.Exit(code);}
    static IEnumerator Check()
    {
        var fixture=JsonConvert.DeserializeObject<Fixture>(File.ReadAllText(Path.Combine(Work,"genjyuu-fixture.json")));
        var font=AssetDatabase.LoadAssetAtPath<TMP_FontAsset>(fixture.font_path);
        var material=AssetDatabase.LoadAssetAtPath<Material>(fixture.material_path);
        var atlas=AssetDatabase.LoadAssetAtPath<Texture2D>(fixture.atlas_path);
        Require(font&&material&&atlas,"actual installed font, material and recovered native Texture2D import");
        Require(font.name==fixture.font_name&&font.atlasPopulationMode==AtlasPopulationMode.Dynamic,"native font identity and dynamic mode");
        Require(font.atlasTextures.Length==1&&font.atlasTextures[0]==atlas&&font.material==material&&material.mainTexture==atlas,"exact owner/material/atlas object references");
        Require(atlas.width==0&&atlas.height==0&&atlas.format==TextureFormat.Alpha8&&atlas.isReadable,"official empty readable Alpha8 state");
        Require(font.glyphTable.Count==0&&font.characterTable.Count==0&&font.sourceFontFile==null,"original cold dynamic cache");
        Require(font.atlasWidth==2048&&font.atlasHeight==2048&&font.atlasPadding==4,"original dynamic atlas configuration");
        Require(material.shader&&material.shader.isSupported&&!ShaderUtil.ShaderHasError(material.shader),"actual current shader supported");
        var source=AssetDatabase.LoadAssetAtPath<Font>(fixture.source_font_path);
        Require(source&&Hash(File.ReadAllBytes(fixture.source_font_path))==fixture.source_font_sha256,"exact current configured source TTF");
        var configRaw=File.ReadAllBytes(Path.Combine(Work,"FontAssetFontConfig.json"));Require(Hash(configRaw)==fixture.config_sha256,"actual current font-service config");
        var config=JsonConvert.DeserializeObject<FontAssetFontConfig>(System.Text.Encoding.UTF8.GetString(configRaw));
        Require(config.FontAssetInfoDict[fixture.font_name].FontPath==fixture.config.FontPath,"actual current configured font path");
        var loader=new Loader(source,new TextAsset(System.Text.Encoding.UTF8.GetString(configRaw)),fixture.config.FontPath);
        var service=new FontAssetFontService(loader,raw=>JsonConvert.DeserializeObject<FontAssetFontConfig>(raw));
        var local=Object.Instantiate(font);local.name=font.name;var localAtlas=Object.Instantiate(atlas);var localMaterial=Object.Instantiate(material);local.atlasTextures=new[]{localAtlas};local.material=localMaterial;localMaterial.mainTexture=localAtlas;
        service.SetupFont(local);service.SetupFont(local);Require(local.sourceFontFile==source&&loader.Loads==1,"actual common service source binding and retained lease");result.lifecycleChecks++;
        const string sample="GenJyuu ABC 123\nあいうえお 漢字";
        Require(local.TryAddCharacters(sample,out string missing),"current source glyph generation: "+missing);
        Require(local.atlasTextures[0].width==2048&&local.glyphTable.Count>15,"empty atlas grows to native configured size");
        result.glyphs=local.glyphTable.Count;result.characters=local.characterTable.Count;
        foreach(var guid in AssetDatabase.FindAssets("t:ScriptableObject",new[]{"Assets/Official/World/Map/13/NativePipeline"}))foreach(var asset in AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GUIDToAssetPath(guid)))if(asset is ScriptableObject)ResourceReloader.ReloadAllNullIn(asset,"Packages/com.unity.render-pipelines.universal");
        var pipeline=AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");Require(pipeline,"actual native render pipeline");GraphicsSettings.renderPipelineAsset=pipeline;QualitySettings.renderPipeline=null;ShaderUtil.allowAsyncCompilation=false;
        var cameraObject=new GameObject("Isolated GenJyuu font camera");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=8;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;camera.cullingMask=1<<30;camera.nearClipPlane=.01f;camera.farClipPlane=100;camera.transform.position=new Vector3(0,0,-20);
        var textObject=new GameObject("Actual current GenJyuu dynamic text");textObject.layer=30;var text=textObject.AddComponent<TextMeshPro>();text.font=local;text.fontSharedMaterial=localMaterial;text.fontSize=6;text.alignment=TextAlignmentOptions.Center;text.enableWordWrapping=false;text.rectTransform.sizeDelta=new Vector2(42,12);text.text=sample;text.color=Color.white;text.ForceMeshUpdate();
        yield return null;yield return null;result.visiblePixels=Capture(camera,"genjyuu-render.png");Require(result.visiblePixels>150,"actual rendered Latin/Japanese glyph pixels");result.lifecycleChecks++;
        Object.DestroyImmediate(textObject);local.ClearFontAssetData();Require(local.glyphTable.Count==0&&local.characterTable.Count==0,"dynamic cache clear");Require(local.TryAddCharacters("ABC 漢字",out missing),"dynamic cache rebuild: "+missing);result.lifecycleChecks++;
        service.ReleaseFont(local.name);Require(loader.Releases==1,"actual common service release");service.SetupFont(local);Require(loader.Loads==1,"existing bound source is reused");service.Dispose();result.lifecycleChecks++;result.sourceLoads=loader.Loads;result.releases=loader.Releases;
        Require(font.glyphTable.Count==0&&font.characterTable.Count==0&&atlas.width==0&&atlas.height==0,"installed source resources remain cold and unchanged");
        result.graphicsDevice=SystemInfo.graphicsDeviceType+" "+SystemInfo.graphicsDeviceName;
        Object.DestroyImmediate(cameraObject);Object.DestroyImmediate(localMaterial);Object.DestroyImmediate(localAtlas);Object.DestroyImmediate(local);yield return null;
    }
    static int Capture(Camera camera,string name)
    {
        var target=new RenderTexture(1200,600,24,RenderTextureFormat.ARGB32);target.Create();var prior=RenderTexture.active;camera.targetTexture=target;camera.Render();RenderTexture.active=target;var image=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);image.ReadPixels(new Rect(0,0,target.width,target.height),0,0);image.Apply();int visible=image.GetPixels32().Count(c=>c.r>25||c.g>25||c.b>25);File.WriteAllBytes(Path.Combine(Work,name),image.EncodeToPNG());camera.targetTexture=null;RenderTexture.active=prior;Object.DestroyImmediate(image);target.Release();Object.DestroyImmediate(target);return visible;
    }
    sealed class Loader:IProfessionImageResourceLoader
    {
        readonly Font font;readonly TextAsset config;readonly string fontPath;public int Loads,Releases;
        public Loader(Font font,TextAsset config,string path){this.font=font;this.config=config;fontPath=path;}
        public IProfessionAssetOperation<T> LoadAsset<T>(string path)where T:Object
        {if(path==FontAssetFontService.kFontAssetFontConfigPath)return new Lease<T>((T)(Object)config,null);Require(path==fontPath&&typeof(T)==typeof(Font),"current font-service requested path "+path);Loads++;return new Lease<T>((T)(Object)font,()=>Releases++);}
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string path)where T:Object=>throw new NotSupportedException();
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string guid)where T:Object=>throw new NotSupportedException();
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string guid)where T:Object=>throw new NotSupportedException();
    }
    sealed class Lease<T>:IProfessionAssetOperation<T>where T:Object
    {readonly Action release;public Lease(T result,Action release){Result=result;this.release=release;}public bool IsValid=>true;public int Status=>2;public T Result{get;}public event Action<IProfessionAssetOperation<T>> Completed{add{}remove{}}public void Dispose()=>release?.Invoke();}
}
