using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.HomeExperienceUI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.HomeUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.HomePlayerInfoUI;
using Zjcs.Official.HomeSceneInput;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.TreasurePromoteUI;
using Zjcs.Official.TreasureSlotsUI;
using S=Zjcs.Official.TreasureSlots;
using Zjcs.Official.TreasureProperties;
using Zjcs.Official.TreasureUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

[InitializeOnLoad]
public static class HomeLiveRefreshValidation
{
    private const string Active="Zjcs.HomeLiveRefresh.Active";
    private static int checks,errors;
    private static double heartbeat;
    private static EditorWindow[] gameViews;
    private static HomeFeatureRuntime home;
    private static FontAssetFontService fonts;
    private static string Work=>Environment.GetEnvironmentVariable("ZJCS_HOME_LIVE_REFRESH_OUTPUT");
    private sealed class Runner:MonoBehaviour
    {
        private IEnumerator Start()
        {
            var stack=new Stack<IEnumerator>();stack.Push(Steps());
            while(stack.Count>0){var steps=stack.Peek();bool next;try{next=steps.MoveNext();}catch(Exception error){Finish(error);yield break;}
                if(!next){stack.Pop();continue;}if(steps.Current is IEnumerator nested)stack.Push(nested);else yield return steps.Current;}
            Finish(errors==0?null:new Exception("Unexpected Unity errors: "+errors));
        }
    }
    static HomeLiveRefreshValidation()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state!=PlayModeStateChange.EnteredPlayMode||!SessionState.GetBool(Active,false))return;
            Application.runInBackground=true;AudioListener.volume=0;Application.logMessageReceived+=Log;
            gameViews=Resources.FindObjectsOfTypeAll(typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView")).Cast<EditorWindow>().ToArray();
            var runner=new GameObject("Live main-city refresh verification");Object.DontDestroyOnLoad(runner);runner.AddComponent<Runner>();
        };
        EditorApplication.update+=()=>{
            if(SessionState.GetBool(Active,false)&&EditorApplication.isPlaying){
                EditorApplication.QueuePlayerLoopUpdate();
                foreach(var view in gameViews??Array.Empty<EditorWindow>())if(view)view.Repaint();
                if(EditorApplication.timeSinceStartup>heartbeat){heartbeat=EditorApplication.timeSinceStartup+5;
                    var runners=Object.FindObjectsOfType<Runner>(true);
                    File.WriteAllText(Path.Combine(Work,"heartbeat.txt"),"frame="+Time.frameCount+" time="+Time.time+" paused="+EditorApplication.isPaused+" background="+Application.runInBackground+" compiling="+EditorApplication.isCompiling+" updating="+EditorApplication.isUpdating+" runners="+string.Join(",",runners.Select(r=>r.isActiveAndEnabled+"/"+r.gameObject.activeInHierarchy)));}}
            if(SessionState.GetBool(Active,false)&&EditorApplication.timeSinceStartup>SessionState.GetFloat(Active+".Deadline",float.MaxValue))
                Finish(new TimeoutException("Live native main-city refresh verification timed out."));
        };
    }
    public static void Run()
    {
        string project=Environment.GetEnvironmentVariable("ZJCS_HOME_LIVE_REFRESH_PROJECT");
        if(string.IsNullOrEmpty(project)||Path.GetFullPath(Application.dataPath)!=Path.Combine(Path.GetFullPath(project),"Assets")||string.IsNullOrEmpty(Work))
            throw new InvalidOperationException("Use the explicit independent source project.");
        PlayerSettings.runInBackground=true;
        UnityEditorInternal.ProfilerDriver.enabled=false;
        DockGameViewWithoutFocus();
        typeof(Zjcs.Editor.Home.HomeAcceptanceLauncher).GetMethod("ConfigurePortraitGameView",BindingFlags.Static|BindingFlags.NonPublic)
            .Invoke(null,new object[]{675,1463});
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Active,true);SessionState.SetFloat(Active+".Deadline",(float)EditorApplication.timeSinceStartup+900);EditorApplication.EnterPlaymode();
    }
    private static void DockGameViewWithoutFocus()
    {
        var assembly=typeof(EditorWindow).Assembly;var type=assembly.GetType("UnityEditor.GameView",true);
        var parent=typeof(EditorWindow).GetField("m_Parent",BindingFlags.Instance|BindingFlags.NonPublic);
        var hierarchy=Resources.FindObjectsOfTypeAll(assembly.GetType("UnityEditor.SceneHierarchyWindow",true)).Cast<EditorWindow>()
            .OrderByDescending(window=>window.position.width*window.position.height).First();
        var dock=parent.GetValue(hierarchy);
        if(dock.GetType()!=assembly.GetType("UnityEditor.DockArea",true))throw new InvalidOperationException("The isolated validation requires the main hierarchy dock.");
        var existing=Resources.FindObjectsOfTypeAll(type).Cast<EditorWindow>().ToArray();
        var game=existing.FirstOrDefault(window=>parent.GetValue(window)==dock);
        if(!game){game=(EditorWindow)ScriptableObject.CreateInstance(type);game.titleContent=new GUIContent("Game");
            dock.GetType().GetMethod("AddTab",new[]{typeof(EditorWindow),typeof(bool)}).Invoke(dock,new object[]{game,false});}
        foreach(var old in existing)if(old!=game)old.Close();
        var behavior=assembly.GetType("UnityEditor.PlayModeView",true).GetProperty("enterPlayModeBehavior");
        behavior.SetValue(game,Enum.Parse(behavior.PropertyType,"PlayUnfocused"));
    }
    private static void Require(bool value,string detail){checks++;if(!value)throw new InvalidOperationException(detail);}
    private static void Log(string text,string stack,LogType type)
    {if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert||text.Contains("was not found in the ["))errors++;}
    private static T Field<T>(object instance,string name)
    {
        for(Type type=instance.GetType();type!=null;type=type.BaseType)
        {var field=type.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic|BindingFlags.Public);if(field!=null)return (T)field.GetValue(instance);}
        throw new MissingFieldException(instance.GetType().FullName,name);
    }
    private sealed class Pointer:IHomeSceneClickPointer
    {public bool LeftDown=>false;public bool LeftUp=>false;public Vector2 Position=>Vector2.zero;public int Width=>Screen.width;public int Height=>Screen.height;}
    private static IEnumerator Capture(string name)
    {
        yield return new WaitForEndOfFrame();var texture=new Texture2D(Screen.width,Screen.height,TextureFormat.RGBA32,false);
        texture.ReadPixels(new Rect(0,0,Screen.width,Screen.height),0,0);texture.Apply();
        Require(texture.GetRawTextureData().Where((v,i)=>i%4<3).Distinct().Count()>32,"Actual full original window renders with the source main city.");
        File.WriteAllBytes(Path.Combine(Work,name+".png"),texture.EncodeToPNG());Object.Destroy(texture);
    }
    private static IEnumerator Steps()
    {
        float deadline=Time.realtimeSinceStartup+15;
        while((Screen.width!=675||Screen.height!=1463)&&Time.realtimeSinceStartup<deadline)yield return null;
        Require(Screen.width==675&&Screen.height==1463,"Native city uses the actual portrait surface.");
        string saveRoot=Path.Combine(Work,"isolated-saves");
        var creation=CharacterCreationOfflineService.OpenDefault(saveRoot);
        string slot=creation.CreateSlot();var draft=creation.OpenDraft(slot);draft.name="主城刷新";
        Require(creation.TryCreateCharacter(slot,draft,out string error)&&
            creation.TrySetInitialWeapon(slot,CharacterCreationOfflineService.SwordInitialWeaponType,out error),"Create isolated source role: "+error);
        fonts=OfflineHomeHudAssets.LoadDefault().CreateFontService();fonts.Initialize();
        File.WriteAllText(Path.Combine(Work,"step.txt"),"opening-city");
        home=HomeFeatureRuntime.BeginWithNativePointer(slot,saveRoot,null,new Pointer());
        home.TutorialAutoStartEnabled=false;
        Require(home.enabled,"Real main-city update stays enabled throughout validation.");
        var storage=Field<object>(home,"storage");
        var manager=Field<AppearanceAssetManager>(storage,"materials");
        var assets=(IAppearanceAssetManager)manager;
        var notify=storage.GetType().GetMethod("NotifyHomeChanged",BindingFlags.Instance|BindingFlags.NonPublic);
        Require(notify!=null,"Use the actual furniture change publisher.");
        var original=new Material(Shader.Find("UI/Default"));
        var pooled=assets.GetRendererMaterial(original);assets.ReturnRendererMaterial(pooled,original);
        Require(assets.RendererMaterials[original].Count==1,"Native appearance manager owns a reusable material.");
        var timings=new List<double>();
        for(int i=0;i<6;i++)
        {
            home.Profile.Reload();
            var watch=System.Diagnostics.Stopwatch.StartNew();notify.Invoke(storage,null);watch.Stop();timings.Add(watch.Elapsed.TotalMilliseconds);
            Require(assets.RendererMaterials[original].Count==1&&assets.RendererMaterials[original].Peek()==pooled,
                "Reloading a durable role and notifying furniture preserves the original material pool.");
            File.WriteAllText(Path.Combine(Work,"step.txt"),"live-frame "+i);
            yield return null;
        }
        var reused=assets.GetRendererMaterial(original);
        Require(reused==pooled,"A normal home refresh reuses the existing material instance.");
        assets.ReturnRendererMaterial(reused,original);
        Require(home.enabled,"Continuous native city updates remain active after repeated profile replacements.");
        File.WriteAllText(Path.Combine(Work,"refresh-milliseconds.json"),Newtonsoft.Json.JsonConvert.SerializeObject(timings));
        yield return Capture("01-live-city-after-reloads");
        // Send Unity's process-local application notification; no OS memory pressure is induced.
        var lowMemory=typeof(Application).GetMethod("CallLowMemory",BindingFlags.Static|BindingFlags.NonPublic);
        Require(lowMemory!=null,"Unity exposes its actual low-memory event dispatcher.");
        var critical=new object[]{Enum.Parse(lowMemory.GetParameters().Single().ParameterType,"Critical")};
        int memoryCalls=0;
        var subscription=OfflineProfessionApplicationEvents.SubscribeLowMemory(()=>memoryCalls++);
        lowMemory.Invoke(null,critical);
        Require(memoryCalls==1&&assets.RendererMaterials[original].Count==0,"Actual application low memory clears the original pool exactly once.");
        subscription.Dispose();subscription.Dispose();
        lowMemory.Invoke(null,critical);
        Require(memoryCalls==1,"Disposed application subscription no longer receives notifications.");
        yield return null;
        Require(!pooled,"Original low-memory cleanup destroys the returned material.");
        var replacement=assets.GetRendererMaterial(original);
        Require(replacement&&replacement!=pooled,"Rendering can borrow a fresh material after real low memory.");
        assets.ReturnRendererMaterial(replacement,original);
        yield return Capture("02-live-city-after-low-memory");
        Object.Destroy(original);
        Object.Destroy(home.gameObject);yield return null;home=null;
        fonts.Dispose();fonts=null;
        Require(errors==0,"No unexpected runtime or original resource errors.");
    }
    private static void Finish(Exception error)
    {
        SessionState.SetBool(Active,false);Application.logMessageReceived-=Log;
        if(home)home.Close();home=null;fonts?.Dispose();fonts=null;
        if(error==null){File.WriteAllText(Path.Combine(Work,"result.json"),"{\"success\":true,\"checks\":"+checks+"}");Debug.Log("HOME_LIVE_REFRESH_PASSED: "+checks);}
        else Debug.LogException(error);EditorApplication.Exit(error==null?0:1);
    }
}
