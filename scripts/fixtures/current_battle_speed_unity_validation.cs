using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Presentation.Combat;
using Object=UnityEngine.Object;

public sealed class CurrentBattleSpeedUnityValidationRunner:MonoBehaviour
{
    public Action<string> Completed;
    string error;
    void Log(string text,string stack,LogType type) {if(type==LogType.Error || type==LogType.Exception || type==LogType.Assert) error=text+"\n"+stack;}
    IEnumerator Start()
    {
        Application.logMessageReceived+=Log;var routine=Check();string failure=null;
        while(true)
        {
            bool more=false;object next=null;
            try {more=routine.MoveNext();if(more) next=routine.Current;} catch(Exception e) {failure=e.ToString();}
            if(failure!=null || !more) break;yield return next;
        }
        Application.logMessageReceived-=Log;Completed(failure??error);
    }
    static void Require(bool value,string detail) {if(!value) throw new InvalidOperationException(detail);}
    static FieldInfo Field(Type type,string name)=>type.GetField(name,BindingFlags.Instance|BindingFlags.NonPublic);
    IEnumerator Check()
    {
        float previousScale=Time.timeScale;
        var host=new GameObject("Actual current speed controller");
        var canvasObject=new GameObject("Actual speed canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster));
        var cameraObject=new GameObject("Actual speed render camera");
        var eventObject=new GameObject("Synthetic speed pointer events",typeof(EventSystem));
        var target=new RenderTexture(720,1280,24);
        try
        {
            var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;camera.transform.position=new Vector3(0,0,-10);
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);camera.targetTexture=target;
            var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
            var scaler=canvasObject.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(720,1280);scaler.matchWidthOrHeight=.5f;
            var source=SourceCurrentSpeedData.Create();var settings=new FightBattleSpeedSettings();settings.Speeds.AddRange(source.Speeds.Select(v=>(double)v));settings.Labels.AddRange(source.SpeedUIs);
            foreach(var mode in source.PlayModeSpeeds)
            {
                var row=new FightBattleSpeedMode{Type=(int)mode.Type};
                foreach(var entry in mode.Speeds) {var value=new FightBattleSpeedEntry{Index=entry.SpeedIndex};value.Conditions.AddRange(entry.Conditions);row.Speeds.Add(value);}
                settings.Modes.Add(row);
            }
            var view=new OfficialBattleHudView(OfficialBattleHudCatalog.LoadDefault());
            var renderer=(OfficialBattleHudRenderer)Field(typeof(OfficialBattleHudView),"speedRenderer").GetValue(view);
            var speed=renderer.Create("speed",canvasObject.transform);Field(typeof(OfficialBattleHudView),"speedRoot").SetValue(view,speed);
            var button=renderer.Find("/FightMainPanelSpeedUI/Btn").GetComponent<Button>();
            var label=renderer.Find("/FightMainPanelSpeedUI/Btn/Text").GetComponent<TMP_Text>();
            var locked=renderer.Find("/FightMainPanelSpeedUI/Btn/Locked");
            Canvas.ForceUpdateCanvases();
            var frame=new Vector3[4];button.GetComponent<RectTransform>().GetWorldCorners(frame);
            var center=canvasObject.GetComponent<RectTransform>().TransformPoint(canvasObject.GetComponent<RectTransform>().rect.center);
            speed.transform.position+=center-(frame[0]+frame[2])*.5f;
            var controller=host.AddComponent<OfficialBattleRuntimeController>();
            Field(typeof(OfficialBattleRuntimeController),"hudView").SetValue(controller,view);
            Field(typeof(OfficialBattleRuntimeController),"hudRoot").SetValue(controller,speed);
            var phases=(FightBattlePhaseMachine)Field(typeof(OfficialBattleRuntimeController),"phases").GetValue(controller);
            var phaseMethod=typeof(OfficialBattleRuntimeController).GetMethod("OnPhaseChanged",BindingFlags.Instance|BindingFlags.NonPublic);
            phases.PhaseChanged+=(Action<FightBattlePhase,FightBattlePhase>)Delegate.CreateDelegate(typeof(Action<FightBattlePhase,FightBattlePhase>),controller,phaseMethod);
            var click=typeof(OfficialBattleRuntimeController).GetMethod("OnSpeedCycled",BindingFlags.Instance|BindingFlags.NonPublic);
            button.onClick.AddListener((UnityEngine.Events.UnityAction)Delegate.CreateDelegate(typeof(UnityEngine.Events.UnityAction),controller,click));
            var configure=typeof(OfficialBattleRuntimeController).GetMethod("ConfigureSpeeds",BindingFlags.Instance|BindingFlags.NonPublic);
            configure.Invoke(controller,new object[]{settings,900,(Func<int,bool>)(id=>true)});
            Require(controller.UnlockedSpeedIndices.SequenceEqual(new[]{0,1,2}) && !locked.activeSelf,"Actual controller uses the current None-mode fallback and unlocks its widget");
            Require(controller.SpeedIndex==0 && label.text=="1" && Mathf.Approximately(Time.timeScale,1),"Initial configured label and preparation clock");
            var pointer=new PointerEventData(eventObject.GetComponent<EventSystem>()){button=PointerEventData.InputButton.Left};
            ExecuteEvents.Execute(button.gameObject,pointer,ExecuteEvents.pointerClickHandler);
            Require(controller.SpeedIndex==1 && controller.SpeedMultiplier==1.5 && label.text=="2" && Mathf.Approximately(Time.timeScale,1),"Actual button changes the selected speed while preparation retains its clock");
            Require(controller.Ready() && controller.Phase==FightBattlePhase.Play && Mathf.Approximately(Time.timeScale,1.5f),"Real phase transition applies the selected multiplier");
            yield return null;Canvas.ForceUpdateCanvases();Capture(camera,button.transform as RectTransform,target,"current-speed-ui-2.png");
            ExecuteEvents.Execute(button.gameObject,pointer,ExecuteEvents.pointerClickHandler);
            Require(controller.SpeedIndex==2 && label.text=="3" && Mathf.Approximately(Time.timeScale,2),"Actual speed pointer cycles to the next configured multiplier");
            Require(!controller.SetSpeedIndex(3) && controller.SpeedIndex==2,"Unselected mode speed is rejected without changing the current speed");
            controller.SetPaused(true);Require(controller.IsPaused && Mathf.Approximately(Time.timeScale,0),"Pause owns the clock");
            Require(controller.SetSpeedIndex(1) && label.text=="2" && Mathf.Approximately(Time.timeScale,0),"Changing selection while paused retains the paused clock");
            controller.SetPaused(false);Require(Mathf.Approximately(Time.timeScale,1.5f),"Resume applies the selected multiplier");
            // This fixture mounts only the speed subtree; omit unrelated main-panel refreshes.
            controller.SetHudVisible(false);Require(!speed.activeSelf,"Production speed widget hides");
            controller.SetHudVisible(true);Require(speed.activeSelf && controller.SpeedIndex==1 && label.text=="2","Production speed widget retains state after reactivation");
            ExecuteEvents.Execute(button.gameObject,pointer,ExecuteEvents.pointerClickHandler);
            ExecuteEvents.Execute(button.gameObject,pointer,ExecuteEvents.pointerClickHandler);
            Require(controller.SpeedIndex==0 && label.text=="1" && Mathf.Approximately(Time.timeScale,1),"Production speed cycling wraps in configured order");
            configure.Invoke(controller,new object[]{settings,13,(Func<int,bool>)(id=>true)});
            Require(controller.UnlockedSpeedIndices.SequenceEqual(new[]{1}) && locked.activeSelf && label.text=="2" && !controller.CycleSpeed(),"Single-entry source mode keeps its real configured speed and lock state");
            yield return null;Canvas.ForceUpdateCanvases();Capture(camera,button.transform as RectTransform,target,"current-speed-ui-locked.png");
            Debug.Log("Current speed Unity flow passed: actual controller, widget, synthetic pointer clicks, mode fallback, labels, multipliers, phase clock, pause, reactivation and raster.");
        }
        finally
        {
            Object.Destroy(host);Object.Destroy(canvasObject);Object.Destroy(cameraObject);Object.Destroy(eventObject);Object.Destroy(target);Time.timeScale=previousScale;
        }
    }
    static void Capture(Camera camera,RectTransform rect,RenderTexture target,string name)
    {
        var previous=RenderTexture.active;var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
        try
        {
            camera.Render();RenderTexture.active=target;pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
            var corners=new Vector3[4];rect.GetWorldCorners(corners);var points=corners.Select(v=>camera.WorldToScreenPoint(v)).ToArray();
            Require(points.All(v=>v.x>=0 && v.x<=target.width && v.y>=0 && v.y<=target.height),"The complete speed widget stays inside the validation camera");
            int x=Mathf.Clamp(Mathf.FloorToInt(points.Min(v=>v.x))-20,0,target.width-1),y=Mathf.Clamp(Mathf.FloorToInt(points.Min(v=>v.y))-20,0,target.height-1);
            int width=Mathf.Clamp(Mathf.CeilToInt(points.Max(v=>v.x))-x+20,1,target.width-x),height=Mathf.Clamp(Mathf.CeilToInt(points.Max(v=>v.y))-y+20,1,target.height-y);
            var crop=new Texture2D(width,height,TextureFormat.RGBA32,false);
            try
            {
                crop.SetPixels(pixels.GetPixels(x,y,width,height));crop.Apply();Require(crop.GetPixels32().Count(p=>p.r>90 || p.g>90 || p.b>90)>15,"Actual speed widget raster is not blank");
                File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),crop.EncodeToPNG());
            }
            finally {Object.Destroy(crop);}
        }
        finally {RenderTexture.active=previous;Object.Destroy(pixels);}
    }
}
