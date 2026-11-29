using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.BattleResultUI;
using Zjcs.Official.DungeonImages;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonAwardRowRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current award row: "+reason);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var camera=new GameObject("Current award row camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,720,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current native award row canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var staging=new GameObject("Inactive award row staging");staging.SetActive(false);
        var root=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/AwardPanelItem"),staging.transform,false);
        var view=root.GetComponent<AwardPanelItem>();var anchor=(Transform)typeof(AwardPanelItem).GetField("mAnchor",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(view);
        var animation=root.GetComponent<Animation>();
        Type binder=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        using(var binding=(IDisposable)Activator.CreateInstance(binder,new object[]{Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic")}))binder.GetMethod("Apply").Invoke(binding,new object[]{root,"AwardPanelItem"});
        root.transform.SetParent(canvas.transform,false);root.SetActive(true);var rect=(RectTransform)root.transform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=Vector2.zero;
        // A controlled icon makes this otherwise empty pooled container visible.
        // The production item icon and its data continue to belong to the host.
        var icon=new GameObject("Controlled current sprite in actual native award anchor",typeof(RectTransform),typeof(CanvasRenderer),typeof(Image));icon.transform.SetParent(anchor,false);
        var image=icon.GetComponent<Image>();image.sprite=OfficialDungeonResultGradeCatalog.Find(5);image.preserveAspect=true;image.rectTransform.sizeDelta=new Vector2(160,160);
        view.Hide();Require(!anchor.gameObject.activeSelf,"original Hide clears the anchor");view.Show();Require(anchor.gameObject.activeSelf&&animation.isPlaying,"original Show reveals and plays");
        animation[animation.clip.name].time=.15f;view.Show();Require(Mathf.Abs(animation[animation.clip.name].time-.15f)<.001f,"repeated Show does not restart native playback");
        animation.Stop();var alpha=root.GetComponent<CanvasGroup>();Require(alpha,"original alpha binding");
        foreach(var point in new[]{(time:0f,scale:1.5f,alpha:0f),(time:.13333334f,scale:.8f,alpha:0f),(time:.2f,scale:1f,alpha:1f)})
        {
            animation.clip.SampleAnimation(root,point.time);Require(Mathf.Abs(rect.localScale.x-point.scale)<.0001f,"imported original scale key "+point.time);
            if(point.time==0||point.time==.2f)Require(Mathf.Abs(alpha.alpha-point.alpha)<.0001f,"imported original alpha key "+point.time);
        }
        rect.localScale=Vector3.one*3;yield return null;Canvas.ForceUpdateCanvases();Capture(camera,texture,Path.Combine(work,"current-dungeon-award-row.png"));
        view.Hide();view.OnGameObjectPoolReset();view.Show();Require(anchor.gameObject.activeSelf&&animation.isPlaying,"pooled row starts its original animation again");
        view.OnGameObjectPoolClear();root.SetActive(false);Object.Destroy(root);Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);yield return null;
        Require(errors==0,"runtime errors");Debug.Log("Current native award row passed: complete hierarchy and serialized fields, actual shared view bindings, original show/hide and repeated-show guard, scale/alpha keys, pool reset and render with a controlled icon boundary.");
    }
    static void Capture(Camera camera,RenderTexture texture,string path)
    {
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();
        var colors=pixels.GetPixels32();var bg=colors[0];Require(colors.Count(c=>Math.Abs(c.r-bg.r)+Math.Abs(c.g-bg.g)+Math.Abs(c.b-bg.b)>60)>1000,"native anchor content renders");
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
