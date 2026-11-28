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
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Official.BattleSpeedUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.SystemMessages;
using Zjcs.Presentation.Combat;
using Object=UnityEngine.Object;

public sealed class CurrentNativeSpeedIntegrationValidationRunner:MonoBehaviour
{
    public Action<string> Completed;
    string error;
    void Log(string text,string stack,LogType type){if(type==LogType.Error || type==LogType.Exception || type==LogType.Assert)error=text+"\n"+stack;}
    IEnumerator Start()
    {
        Application.logMessageReceived+=Log;var routine=Check();string failure=null;
        while(true)
        {
            bool more=false;object next=null;
            try{more=routine.MoveNext();if(more)next=routine.Current;}catch(Exception e){failure=e.ToString();}
            if(failure!=null || !more)break;yield return next;
        }
        Application.logMessageReceived-=Log;Completed(failure??error);
    }
    static void Require(bool value,string detail){if(!value)throw new InvalidOperationException(detail);}
    static FieldInfo Field(string name)=>typeof(OfficialBattleRuntimeController).GetField(name,BindingFlags.Instance|BindingFlags.NonPublic);
    sealed class Sound:IProfessionSoundHost{public uint Last;public int Count;public uint PostEvent(uint id,GameObject owner){Last=id;Count++;return (uint)Count;}}
    IEnumerator Check()
    {
        float oldScale=Time.timeScale;
        var owner=new GameObject("Actual native speed production controller");
        var parent=new GameObject("Production HUD canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster));
        var cameraObject=new GameObject("Production native speed camera");var pointerObject=new GameObject("Injected native pointer events",typeof(EventSystem));
        var target=new RenderTexture(720,1280,24);OfficialBattleNativeSpeed native=null;GameObject main=null;
        try
        {
            var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;camera.transform.position=new Vector3(0,0,-10);camera.targetTexture=target;
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);
            var canvas=parent.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
            var scaler=parent.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(720,1280);scaler.matchWidthOrHeight=.5f;
            string saves=Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"native-speed-integration-profile-"+Guid.NewGuid().ToString("N"));
            var slots=new ProfileSlotCatalog(saves);string slot=slots.CreateSlot();var profile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
            Require(profile.ApplyCharacterMutation(p=>{p.Level=5;p.GuildName="native-speed-preserve";}).IsApplied,"Create an isolated actual level-five profile");
            var controller=owner.AddComponent<OfficialBattleRuntimeController>();var sound=new Sound();
            var clock=typeof(OfficialBattleRuntimeController).GetMethod("ApplyTimeScale",BindingFlags.Instance|BindingFlags.NonPublic);
            var set=typeof(OfficialBattleRuntimeController).GetMethod("SetNativeSpeed",BindingFlags.Instance|BindingFlags.NonPublic);
            bool higherUnlocked=false;
            native=new OfficialBattleNativeSpeed(owner.transform,1,()=>profile.Save.Player,profile,id=>id==3005 || (higherUnlocked && id==144),
                ()=> (float)controller.SpeedMultiplier,value=>set.Invoke(controller,new object[]{value}),()=>clock.Invoke(controller,null),()=>sound);
            var view=new OfficialBattleHudView(OfficialBattleHudCatalog.LoadDefault());view.BindNativeSpeed(native);
            Field("nativeSpeed").SetValue(controller,native);Field("hudView").SetValue(controller,view);
            var configure=typeof(OfficialBattleRuntimeController).GetMethod("ConfigureSpeeds",BindingFlags.Instance|BindingFlags.NonPublic);
            configure.Invoke(controller,new object[]{native.CreateSettings(),(int)native.Mode,(Func<int,bool>)(id=>id==3005)});
            native.Initialize();main=view.Mount(parent.transform,camera);Field("hudRoot").SetValue(controller,main);
            var phases=(FightBattlePhaseMachine)Field("phases").GetValue(controller);
            var changed=typeof(OfficialBattleRuntimeController).GetMethod("OnPhaseChanged",BindingFlags.Instance|BindingFlags.NonPublic);
            phases.PhaseChanged+=(Action<FightBattlePhase,FightBattlePhase>)Delegate.CreateDelegate(typeof(Action<FightBattlePhase,FightBattlePhase>),controller,changed);
            yield return null;yield return null;yield return new WaitForSeconds(.75f);
            var speed=view.NativeSpeedRoot.GetComponent<FightMainPanelSpeedUI>();var item=speed.Item;var dot=view.NativeSpeedRoot.GetComponent<GameSpeedRedDotItem>();
            Require(view.NativeSpeedRoot.transform.parent.name=="LeftBtnListGo","The current prefab mounts in its original module slot");
            Require(speed.mySpeedText.Text=="x1" && !item.LockedGO.activeSelf && dot.IsShow,"Original current initial text, function gate and unread marker");
            var corners=new Vector3[4];((RectTransform)item.Btn.transform).GetWorldCorners(corners);
            Require(corners.Select(camera.WorldToViewportPoint).All(p=>p.x>=0 && p.x<=1 && p.y>=0 && p.y<=1),"The complete native button stays inside the production viewport");
            var pointer=new PointerEventData(pointerObject.GetComponent<EventSystem>()){button=PointerEventData.InputButton.Left};
            Action click=()=>ExecuteEvents.Execute(item.Btn.gameObject,pointer,ExecuteEvents.pointerClickHandler);
            click();Require(controller.SpeedMultiplier==1,"Native source waits for the local operation callback");yield return null;yield return null;
            Require(controller.SpeedMultiplier==1.5 && speed.mySpeedText.Text=="x2" && !dot.IsShow,"Actual production callback selects the real multiplier and clears the consumed marker");
            Require(profile.Save.Player.BattleSpeed.Clicked && profile.Save.Player.BattleSpeed.MaximumMultiplier==1.5f,"The production native click commits the confirmed local history policy");
            Require(sound.Count==1 && sound.Last==3772241779,"The production bridge posts the current native click event");
            Require(controller.Ready() && Mathf.Approximately(Time.timeScale,1.5f),"The actual production play phase applies the selected multiplier");
            controller.SetPaused(true);Require(Mathf.Approximately(Time.timeScale,0),"The real controller pause owns the clock");
            controller.SetHudVisible(false);Require(!main.activeSelf && Mathf.Approximately(Time.timeScale,0),"Native disable cannot release the paused session clock");
            controller.SetHudVisible(true);yield return null;
            Require(main.activeSelf && speed.mySpeedText.Text=="x2" && Mathf.Approximately(Time.timeScale,0),"Native HUD reactivation restores source text without changing pause state");
            controller.SetPaused(false);click();yield return null;yield return null;
            Require(controller.SpeedMultiplier==1 && profile.Save.Player.BattleSpeed.MaximumMultiplier==1.5f,"Native cycling wraps and retains the highest actual historical multiplier");
            var disk=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
            Require(disk.Save.Player.BattleSpeed.Clicked && disk.Save.Player.BattleSpeed.MaximumMultiplier==1.5f && disk.Save.Player.GuildName=="native-speed-preserve","The actual native click history survives profile reopening and preserves unrelated data");
            Canvas.ForceUpdateCanvases();Capture(camera,target,"current-native-speed-main-hud.png");
            higherUnlocked=true;main.SetActive(false);main.SetActive(true);yield return null;
            Require(dot.IsShow,"Unlocking a higher actual multiplier displays the original red dot again");
            click();yield return null;yield return null;click();yield return null;yield return null;
            Require(controller.SpeedMultiplier==2 && profile.Save.Player.BattleSpeed.MaximumMultiplier==2 && !dot.IsShow,"The actual controller accepts the newly unlocked source multiplier and saves the new historical maximum");
            Require(profile.ApplyCharacterMutation(p=>p.Level=4).IsApplied,"Lower only the isolated validation player's level");yield return null;
            main.SetActive(false);main.SetActive(true);yield return null;
            Require(item.LockedGO.activeSelf,"The original current level restriction reaches the production native view");
            double previous=controller.SpeedMultiplier;click();yield return new WaitForSecondsRealtime(.3f);
            Require(controller.SpeedMultiplier==previous,"A restricted native click does not change speed or history");
            var message=native.MessageRoot.GetComponent<SystemMsgPanel>();
            Require(message.MsgText.Text=="角色等级5级解锁","The real restricted click reaches the native Chinese message panel; actual="+message.MsgText.Text);
            Require(native.MessageRoot.GetComponentInChildren<Animator>(true).GetCurrentAnimatorStateInfo(0).IsName("Show"),"The actual restriction message remains in its native visible state");
            Capture(camera,target,"current-native-speed-limit-message.png");
            controller.DisposeSession();native=null;main=null;yield return null;
            Require(Mathf.Approximately(Time.timeScale,1),"Session disposal releases the actual clock");
            Debug.Log("Production native speed integration passed: real main HUD, original slot, source clicks, actual controller, current audio event, durable local history, pause, reactivation, restriction and raster.");
        }
        finally
        {
            native?.Dispose();if(main!=null)main.SetActive(false);Object.Destroy(main);Object.Destroy(owner);Object.Destroy(parent);Object.Destroy(cameraObject);Object.Destroy(pointerObject);Object.Destroy(target);Time.timeScale=oldScale;
        }
    }
    static void Capture(Camera camera,RenderTexture target,string name)
    {
        var old=RenderTexture.active;var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
        try{camera.Render();RenderTexture.active=target;pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();Require(pixels.GetPixels32().Count(v=>v.r>80 || v.g>80 || v.b>80)>100,"Production main HUD raster is visible");File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),pixels.EncodeToPNG());}
        finally{RenderTexture.active=old;Object.Destroy(pixels);}
    }
}
