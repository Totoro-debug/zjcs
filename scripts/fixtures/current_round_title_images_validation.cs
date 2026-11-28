using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Presentation.Combat;
using Object=UnityEngine.Object;

public static class CurrentRoundTitleImagesValidation
{
    const string Key="Zjcs.CurrentRoundTitleImagesValidation";
    static string Work=>Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
    [Serializable] sealed class Result{public bool passed;public string error,inputs;}
    [Serializable] sealed class Fixture{public Alias[] bindings;}
    [Serializable] sealed class Alias{public string file,node,path;}
    [InitializeOnLoadMethod] static void Hook()
    {
        EditorApplication.playModeStateChanged+=state=>
        {
            if(!SessionState.GetBool(Key,false))return;
            if(state==PlayModeStateChange.EnteredPlayMode)
            {
                try
                {
                    CurrentRoundTitleImageObjects.Check();
                    var runner=new GameObject("Current round-title actual production HUD flow").AddComponent<CurrentNativeSpeedIntegrationValidationRunner>();
                    runner.Completed=Finish;
                }
                catch(Exception error){Finish(error.ToString());}
            }
            if(state==PlayModeStateChange.EnteredEditMode)
            {
                SessionState.SetBool(Key,false);
                if(SessionState.GetInt(Key+".exit",1)==0 || Environment.GetEnvironmentVariable("ZJCS_ROUND_KEEP_EDITOR")!="1")
                    EditorApplication.delayCall+=()=>EditorApplication.Exit(SessionState.GetInt(Key+".exit",1));
            }
        };
        EditorApplication.update+=()=>
        {
            if(EditorApplication.isCompiling || EditorApplication.isPlayingOrWillChangePlaymode || string.IsNullOrEmpty(Work))return;
            string request=Path.Combine(Work,"round-title-images-run.request");
            if(File.Exists(request)){File.Delete(request);SessionState.SetBool(Key+".request",true);AssetDatabase.Refresh();return;}
            if(SessionState.GetBool(Key+".request",false)){SessionState.SetBool(Key+".request",false);Run();}
        };
    }
    public static void Run()
    {
        typeof(CurrentNativeSpeedIntegrationValidation).GetMethod("ConfigureView",BindingFlags.Static|BindingFlags.NonPublic).Invoke(null,null);
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Key,true);SessionState.SetInt(Key+".exit",1);EditorApplication.isPlaying=true;
    }
    static void Require(bool value,string detail){if(!value)throw new InvalidOperationException(detail);}
    public static void Render()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Work,"round-title-images-fixture.json")));
        var catalog=OfficialBattleHudCatalog.LoadDefault();
        foreach(var alias in fixture.bindings)
            Require(catalog.FindSprite(alias.file)==AssetDatabase.LoadAssetAtPath<Sprite>(alias.path),"The actual round-title alias resolves the current native Sprite: "+alias.file);
        var canvasObject=new GameObject("Production round-title image canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster));
        var cameraObject=new GameObject("Round-title image render camera");var target=new RenderTexture(720,1280,24);
        try
        {
            var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;camera.transform.position=new Vector3(0,0,-10);camera.targetTexture=target;
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);camera.cullingMask=1<<30;
            var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
            var scaler=canvasObject.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(720,1280);scaler.matchWidthOrHeight=.5f;
            const string title="/FightMainPanel/Content/Top/FixedContent/RoundTitle";
            var renderer=new OfficialBattleHudRenderer(catalog);int clicks=0;
            var node=catalog.FindPrefab("main").nodes.Single(n=>n.path==title);
            var root=renderer.CreateSubtree(node,canvasObject.transform,(_,go)=>{var b=go.GetComponent<Button>();if(b!=null)b.onClick.AddListener(()=>clicks++);});
            foreach(var t in canvasObject.GetComponentsInChildren<Transform>(true))t.gameObject.layer=30;
            renderer.SetActive(title+"/SaveToggle",true);
            var button=renderer.Find(title+"/SaveToggle/Btn").GetComponent<Button>();
            var hashes=new List<string>();
            for(int state=0;state<2;state++)
            {
                renderer.SetActive(title+"/SaveToggle/Btn/Nor",state==0);renderer.SetActive(title+"/SaveToggle/Btn/Pre",state==1);
                var alias=fixture.bindings[state];var image=renderer.Find(alias.node).GetComponent<Image>();
                Require(image.isActiveAndEnabled && image.sprite==catalog.FindSprite(alias.file),"The original round-title visual variant uses its actual current image");
                button.OnPointerClick(new PointerEventData(null){button=PointerEventData.InputButton.Left});
                Require(clicks==state+1,"Only test-process pointer callbacks are injected into the actual mounted button");
                Canvas.ForceUpdateCanvases();var old=RenderTexture.active;var pixels=new Texture2D(720,1280,TextureFormat.RGBA32,false);
                try
                {
                    camera.Render();RenderTexture.active=target;pixels.ReadPixels(new Rect(0,0,720,1280),0,0);pixels.Apply();
                    Require(pixels.GetPixels32().Count(p=>p.r>80 || p.g>80 || p.b>80)>100,"The actual round-title Sprite raster is visible");
                    byte[] raw=pixels.EncodeToPNG();File.WriteAllBytes(Path.Combine(Work,"current-round-title-"+state+".png"),raw);hashes.Add(Convert.ToBase64String(raw));
                }
                finally{RenderTexture.active=old;Object.Destroy(pixels);}
            }
            Require(hashes[0]!=hashes[1],"Both original recording-image variants render distinct current art");
        }
        finally{canvasObject.SetActive(false);Object.Destroy(canvasObject);Object.Destroy(cameraObject);Object.Destroy(target);}
    }
    static void Finish(string error)
    {
        File.WriteAllText(Path.Combine(Work,"round-title-images-result.json"),JsonUtility.ToJson(new Result{passed=string.IsNullOrEmpty(error),error=error,
            inputs=File.ReadAllText(Path.Combine(Work,"round-title-images-input-sha256.txt")).Trim()},true));
        SessionState.SetInt(Key+".exit",string.IsNullOrEmpty(error)?0:1);EditorApplication.isPlaying=false;
    }
}
