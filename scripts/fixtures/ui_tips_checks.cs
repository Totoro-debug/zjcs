using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.UiTips;
using Zjcs.Official.StoryBubbles;
using Object=UnityEngine.Object;

public static class UiTipsChecks
{
    static void Need(bool value,string message){if(!value)throw new InvalidOperationException("Original UI tip: "+message);}
    static void Capture(Camera camera)
    {
        Canvas.ForceUpdateCanvases();camera.Render();var rt=camera.targetTexture;var previous=RenderTexture.active;RenderTexture.active=rt;
        var image=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);image.Apply();RenderTexture.active=previous;
        int pixels=image.GetPixels32().Count(p=>p.r>5||p.g>5||p.b>5);File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"ui-tip-native-animation.png"),image.EncodeToPNG());Object.Destroy(image);Need(pixels>100,"native clip renders actual original status art through its source Content CanvasGroup target");
    }
    public static IEnumerator Verify()
    {
        var clip=Resources.Load<AnimationClip>("PlayerBubbles/Chat/TipAnimation");Need(clip&&clip.legacy&&Mathf.Approximately(clip.length,1),"actual current ChatMsgTip legacy animation and authored one-second duration");
        // Only the native clip's original Content/CanvasGroup target is needed
        // for this component fixture. The rendered child is existing source art.
        var owner=new GameObject("Original tip component validation");owner.SetActive(false);
        var canvasObject=new GameObject("Original tip canvas",typeof(RectTransform),typeof(Canvas));canvasObject.transform.SetParent(owner.transform,false);
        var cameraObject=new GameObject("Original tip camera");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.transform.position=new Vector3(0,0,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(576,1024,24);camera.targetTexture=rt;
        var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
        var root=new GameObject("Original tip lifecycle",typeof(RectTransform),typeof(Animation));root.transform.SetParent(canvasObject.transform,false);root.SetActive(false);
        var content=new GameObject("Content",typeof(RectTransform),typeof(CanvasGroup));content.transform.SetParent(root.transform,false);var group=content.GetComponent<CanvasGroup>();
        var art=Object.Instantiate(Resources.Load<GameObject>("PlayerBubbles/Behaviour/BehaviourStatusBattle"),content.transform,false);Need(art,"existing original diagnostic art");
        var animation=root.GetComponent<Animation>();animation.AddClip(clip,clip.name);animation.clip=clip;animation.playAutomatically=true;animation.cullingType=AnimationCullingType.AlwaysAnimate;
        var extra=Resources.Load<GameObject>("PlayerBubbles/Behaviour/PlayerBubbleBehaviour").GetComponent<Zjcs.Official.PlayerBubbles.PlayerBubbleBehaviour>().Animation.GetClip("BehaviourStatusBubbleHide");animation.AddClip(extra,extra.name);
        var finished=root.AddComponent<AnimationFinishedEvent>();var tip=root.AddComponent<OriginalUiTipsProbe>();tip.Bind(finished,1);
        int closes=0,finishEvents=0;bool activeAtClose=false;var order=new List<string>();finished.OnFinish+=()=>{finishEvents++;order.Add("finish");};
        Action close=()=>{closes++;activeAtClose=root.activeSelf;order.Add("close");};
        owner.SetActive(true);tip.SetCloseCallback(close);tip.Show(2);
        foreach(AnimationState state in animation)Need(Mathf.Approximately(state.speed,.5f),"source Show scales every animation state by its original time over requested duration");
        yield return new WaitForSeconds(.2f);Need(animation.isPlaying&&group.alpha>.9f&&closes==0,"source native alpha curve reaches its visible plateau before completion");Capture(camera);
        Time.timeScale=0;yield return new WaitForSecondsRealtime(.2f);Need(animation.isPlaying&&closes==0,"legacy tip duration follows scaled game time");Time.timeScale=1;
        float until=Time.realtimeSinceStartup+4;while(closes==0&&Time.realtimeSinceStartup<until)yield return null;
        Need(closes==1&&finishEvents==1&&activeAtClose&&root.activeSelf&&order.SequenceEqual(new[]{"finish","close"}),"source completion runs after the animation and invokes close without hiding its own GameObject");
        Need(group.alpha<.01f,"source final native fade reaches zero");
        tip.Show(1);yield return null;yield return null;Need(closes==1&&!animation.isPlaying,"source Show on an already-active finished tip changes speed without restarting activation or completion");
        root.SetActive(false);tip.Show(0);yield return new WaitForSeconds(.15f);
        foreach(AnimationState state in animation)Need(Mathf.Approximately(state.speed,1),"nonpositive duration selects original myAnimationTime");
        until=Time.realtimeSinceStartup+3;while(animation.isPlaying&&Time.realtimeSinceStartup<until)yield return null;yield return null;
        Need(finishEvents==2&&closes==1,"source disable clears the old close callback while preserving the animation-end event");
        root.SetActive(false);tip.SetCloseCallback(close);tip.Show(.5f);yield return new WaitForSeconds(.05f);root.SetActive(false);int atCancel=closes;yield return new WaitForSeconds(.7f);
        Need(closes==atCancel,"deactivating the native tip cancels its pending completion coroutine and close callback");
        var target=new GameObject("Original attach target");var offset=new Vector3(2,3,0);Need(ReferenceEquals(tip.AttachTo(target,offset),tip),"source AttachTo returns itself when no attachment component exists");
        var attachment=root.AddComponent<AttachToObjUI>();attachment.enabled=false;tip.AttachTo(target,offset);Need(attachment.AttachObject==target&&attachment.myOffset==offset,"source AttachTo binds the original shared attachment component and offset");
        var before=root.transform.position;tip.SetOffset(offset);Need(root.transform.position==before+offset,"source SetOffset adds to the current world position");
        tip.SetCloseCallback(close);tip.ShowWithConsume(new Dictionary<int,long>{{1001,2}});foreach(AnimationState state in animation)Need(Mathf.Approximately(state.speed,1),"source consume overload delegates to its default duration");
        until=Time.realtimeSinceStartup+3;while(closes==atCancel&&Time.realtimeSinceStartup<until)yield return null;
        Need(closes==atCancel+1,"repeated shows do not accumulate duplicate source finish callbacks");
        typeof(AnimationFinishedEvent).GetMethod("Validate",BindingFlags.Instance|BindingFlags.NonPublic).Invoke(finished,null);
        Object.Destroy(target);Object.Destroy(owner);Object.Destroy(cameraObject);Object.Destroy(rt);yield return null;
        Debug.Log("UI_TIPS_CHECKS_PASSED");
    }
}
