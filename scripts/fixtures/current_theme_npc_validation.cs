#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.BattleThemeUI;
using Zjcs.Official.BattleThemeUI;
using Zjcs.Presentation.Combat;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.BattleResultUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentThemeNpcValidation
{
    const string Key="Zjcs.CurrentThemeNpc";
    static CurrentThemeNpcValidation()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Key,false))
                new GameObject("ThemeNpcFixture").AddComponent<CurrentThemeNpcRunner>();
        };
        EditorApplication.update+=()=>{
            if(SessionState.GetBool(Key,false)&&EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+"Deadline",float.MaxValue))
                Finish(new TimeoutException("Current demon result panel timeout."));
        };
    }
    public static void Run()
    {
        string work=Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if(!Path.GetFullPath(Application.dataPath).StartsWith(work+Path.DirectorySeparatorChar))throw new InvalidOperationException("Owned isolated project required.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Key,true);SessionState.SetFloat(Key+"Deadline",(float)EditorApplication.timeSinceStartup+180);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key,false);
        if(error!=null)Debug.LogException(error);
        else Debug.Log("CURRENT_THEME_NPC_PASSED: native HUD theme slot, localization, skeleton geometry, show and loop animations, reenable and disposal.");
        EditorApplication.Exit(error==null?0:1);
    }
}
public sealed class CurrentThemeNpcRunner:MonoBehaviour
{
    Camera cameraUi;RenderTexture target;Canvas canvas;FontAssetFontService fonts;int errors;
    IEnumerator Start()
    {
        Application.runInBackground=true;AudioListener.volume=0;
        Application.logMessageReceived+=(message,trace,type)=>{if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;};
        var stack=new Stack<IEnumerator>();stack.Push(Check());
        while(stack.Count>0){bool more;object current=null;try{more=stack.Peek().MoveNext();if(more)current=stack.Peek().Current;}
            catch(Exception e){CurrentThemeNpcValidation.Finish(e);yield break;}
            if(!more){stack.Pop();continue;}if(current is IEnumerator nested){stack.Push(nested);continue;}yield return current;}
        CurrentThemeNpcValidation.Finish(errors==0?null:new Exception("Unexpected Unity errors: "+errors));
    }
    IEnumerator Check()
    {
        fonts=OfflineHomeHudAssets.LoadDefault().CreateFontService();fonts.Initialize();
        var pipeline=UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;
        cameraUi=new GameObject("ThemeNpcCamera",typeof(Camera),typeof(AudioListener)).GetComponent<Camera>();cameraUi.orthographic=true;cameraUi.clearFlags=CameraClearFlags.SolidColor;cameraUi.backgroundColor=new Color(.12f,.16f,.18f);
        target=new RenderTexture(608,1080,24);target.Create();cameraUi.targetTexture=target;
        canvas=new GameObject("ThemeNpcCanvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=cameraUi;canvas.planeDistance=1;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,1920);scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        var catalog=OfficialBattleHudCatalog.LoadDefault();var original=catalog.FindPrefab("main");
        string[] ancestors={"/FightMainPanel","/FightMainPanel/Content","/FightMainPanel/Content/ThemeNpcSlot"};
        for(int i=0;i<ancestors.Length-1;i++)
        {
            var parent=original.nodes.Single(row=>row.path==ancestors[i]);var child=original.nodes.Single(row=>row.path==ancestors[i+1]);
            Require(parent.children.Contains(child),"original HUD parent relationship");parent.children=new[]{child};
        }
        var renderer=new OfficialBattleHudRenderer(catalog);renderer.CreateSubtree(original.root,canvas.transform);
        GameObject slot=renderer.Find(ancestors[2]);Require(slot,"original HUD theme slot");var previous=ProfessionAppearanceTextureBindings.Current;
        var empty=OfflineBattleThemeNpcView.Mount(slot.transform,null);yield return null;Require(slot.transform.childCount==0,"no theme has no actor");empty.Dispose();Object.Destroy(empty);yield return null;
        var previousLocalizer=WorldMultiLanguageText.Localize;Func<string,string> unrelated=key=>"Unrelated host text: "+key;WorldMultiLanguageText.Localize=unrelated;
        var view=OfflineBattleThemeNpcView.Mount(slot.transform,"UI/Fight/FightMainPanel/ThemeNpc/FightThemeNpcLuoTianYi");
        yield return new WaitForSeconds(.2f);Require(slot.transform.childCount==1,"native theme instance");var npc=slot.transform.GetChild(0).gameObject;
        var labels=npc.GetComponentsInChildren<WorldMultiLanguageText>(true);Require(labels.Length==1&&labels[0].myKey=="LuoTianYi_npc_txt"&&labels[0].Text=="加油！","native localized cheer");
        Require(ReferenceEquals(WorldMultiLanguageText.Localize,unrelated),"global text binding preserved");var label=labels[0].GetComponent<TMP_Text>();fonts.SetupFont(label.font);label.ForceMeshUpdate();
        foreach(char c in "加油！")Require(label.font.characterLookupTable.ContainsKey(c),"glyph available");
        var animation=npc.GetComponent<Animation>();Require(animation&&animation.IsPlaying("FightThemeNpcLuoTianYi_Show")&&npc.GetComponent<AnimationSequence>(),"original entrance sequence");
        var actors=npc.GetComponentsInChildren<PartnerNativeUiActor>(true);Require(actors.Length==2&&actors.All(actor=>actor.IsValid),"native actor skeletons");
        Require(actors.Any(actor=>actor.Pose.GetCurrent(0)?.Animation.Name=="map/cheer_01"),"native cheer animation");
        Capture("theme-npc-entrance.png");string geometry=Geometry(actors);yield return new WaitForSeconds(1.5f);
        Require(animation.IsPlaying("FightThemeNpcLuoTianYi_Loop"),"original loop");Capture("theme-npc-loop.png");Require(geometry!=Geometry(actors),"animated original geometry");
        slot.SetActive(false);yield return new WaitForSeconds(.2f);slot.SetActive(true);yield return new WaitForSeconds(.2f);
        Require(animation.IsPlaying("FightThemeNpcLuoTianYi_Show"),"native animation restart");Capture("theme-npc-reenabled.png");
        view.Dispose();Object.Destroy(view);yield return null;Require(slot.transform.childCount==0,"native instance disposed");
        Require(ReferenceEquals(previous,ProfessionAppearanceTextureBindings.Current),"texture bindings restored");WorldMultiLanguageText.Localize=previousLocalizer;fonts.Dispose();
        cameraUi.targetTexture=null;target.Release();Object.Destroy(target);
    }
    static string Geometry(PartnerNativeUiActor[] actors)
    {
        using var stream=new MemoryStream();using var writer=new BinaryWriter(stream);int vertices=0;
        foreach(var renderer in actors.SelectMany(actor=>new[]{actor.Graphic.canvasRenderer}.Concat(actor.Graphic.canvasRenderers)).Distinct())
        {var mesh=renderer.GetMesh();if(!mesh)continue;foreach(Vector3 v in mesh.vertices){writer.Write(v.x);writer.Write(v.y);writer.Write(v.z);vertices++;}}
        Require(vertices>0,"native actor geometry");using var hash=SHA256.Create();return Convert.ToBase64String(hash.ComputeHash(stream.ToArray()));
    }
    void Capture(string name){Canvas.ForceUpdateCanvases();RenderPipeline.SubmitRenderRequest(cameraUi,new UniversalRenderPipeline.SingleCameraRequest{destination=target});var old=RenderTexture.active;RenderTexture.active=target;var image=new Texture2D(target.width,target.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,target.width,target.height),0,0);image.Apply();RenderTexture.active=old;File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),image.EncodeToPNG());Object.Destroy(image);}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException(message);}
}
#endif
