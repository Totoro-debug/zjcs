using System;
using System.Collections;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.SystemMessages;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

public sealed class CurrentSystemMessageValidationRunner:MonoBehaviour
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
    IEnumerator Check()
    {
        float oldScale=Time.timeScale;
        var parent=new GameObject("Native system message canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler));
        var cameraObject=new GameObject("Native system message render camera");
        var target=new RenderTexture(Math.Max(1,Screen.width),Math.Max(1,Screen.height),24);GameObject instance=null;SystemMessageFontBinding fontBinding=null;
        try
        {
            Time.timeScale=1;parent.SetActive(false);
            var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;camera.transform.position=new Vector3(0,0,-10);camera.targetTexture=target;
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);
            var canvas=parent.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
            var scaler=parent.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(720,1280);scaler.matchWidthOrHeight=.5f;
            var prefab=Resources.Load<GameObject>("UI/SystemMessages/SystemMsgPanel");Require(prefab!=null,"The complete current system-message prefab loads");
            instance=Object.Instantiate(prefab,parent.transform,false);
            var scripts=instance.GetComponentsInChildren<MonoBehaviour>(true);Require(scripts.Length==10 && scripts.All(v=>v!=null),"All ten original system-message scripts are bound");
            var panel=instance.GetComponent<SystemMsgPanel>();var messages=new SystemMessageSource();panel.Messages=messages;
            fontBinding=new SystemMessageFontBinding(instance);
            foreach(var text in instance.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=key=>key;
            var animator=instance.GetComponentInChildren<Animator>(true);Require(animator!=null && animator.runtimeAnimatorController!=null,"The original message controller and animation clips are bound");
            var background=instance.GetComponentInChildren<MirrorImage>(true);Require(background!=null && background.sprite!=null,"The source mirrored background uses the current native Sprite");
            parent.SetActive(true);yield return null;yield return null;
            messages.SystemMsg("角色等级5级开启");yield return new WaitForSeconds(.25f);yield return null;
            Require(panel.MsgText.Text=="角色等级5级开启","The original system-message coroutine binds its text");
            Require(animator.GetCurrentAnimatorStateInfo(0).IsName("Show"),"The original show trigger selects its native controller state");
            var actualText=panel.MsgText.GetComponent<TMP_Text>();actualText.ForceMeshUpdate();
            Require(actualText.font.name=="FZY4K SDF - dynamic","The original current Chinese font resolves its complete native dependencies");
            Require(actualText.textInfo.characterCount==actualText.text.Length && actualText.textInfo.characterInfo.Take(actualText.textInfo.characterCount)
                .Select(v=>v.character).SequenceEqual(actualText.text),"Every original Chinese character renders without fallback squares");
            Canvas.ForceUpdateCanvases();Capture(camera,target,"current-system-message.png");
            messages.SystemMsg("当前只有队长可以操作");yield return null;
            Require(panel.MsgText.Text=="当前只有队长可以操作","A later message cancels and replaces the earlier show coroutine");
            Time.timeScale=10;yield return new WaitForSecondsRealtime(.5f);yield return null;
            Require(animator.GetCurrentAnimatorStateInfo(0).IsName("Hide"),"The original scaled stay time invokes the native hide animation");
            instance.SetActive(false);messages.SystemMsg("inactive message");Require(panel.MsgText.Text=="当前只有队长可以操作","Disabling unsubscribes the original broadcast handler");
            instance.SetActive(true);Time.timeScale=1;messages.SystemMsg("角色等级5级开启");yield return null;yield return null;
            Require(panel.MsgText.Text=="角色等级5级开启","Reactivation reconnects the original broadcast lifecycle");
            instance.SetActive(false);
            Debug.Log("Current system message passed: complete native hierarchy, scripts, mirrored background, Chinese text raster, replacing coroutines, scaled hide animation and enable/disable subscriptions.");
        }
        finally
        {
            if(instance!=null)instance.SetActive(false);fontBinding?.Dispose();Object.Destroy(instance);Object.Destroy(parent);Object.Destroy(cameraObject);Object.Destroy(target);Time.timeScale=oldScale;
        }
    }
    static void Capture(Camera camera,RenderTexture target,string name)
    {
        var old=RenderTexture.active;var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
        try
        {
            camera.Render();RenderTexture.active=target;pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
            File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),pixels.EncodeToPNG());
            Require(pixels.GetPixels32().Count(v=>v.r>100 && v.g>100 && v.b>100)>30,"The actual current message text raster is not blank");
        }
        finally{RenderTexture.active=old;Object.Destroy(pixels);}
    }
}
