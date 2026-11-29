using System;
using System.Collections;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.DungeonImages;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonItemIconRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current item icon: "+reason);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var camera=new GameObject("Current item-icon camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,720,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current native item-icon canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var staging=new GameObject("Inactive item-icon staging");staging.SetActive(false);
        var root=Object.Instantiate(Resources.Load<GameObject>(DailyDungeonResultItemIconAdapter.ResourcePath),staging.transform,false);
        var binder=new DailyDungeonUiBindingModule(Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic"));binder.Apply(root,"ItemIcon");
        root.transform.SetParent(canvas.transform,false);root.SetActive(true);var rect=(RectTransform)root.transform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=Vector2.zero;rect.localScale=Vector3.one*3;
        var view=root.AddComponent<DailyDungeonResultItemIconAdapter>();
        var content=root.transform.Find("Content");var icon=content.Find("mask/icon").GetComponent<Image>();var quality=content.Find("QualityImg").GetComponent<Image>();
        var count=content.Find("BgCountText");var text=count.Find("CountText").GetComponent<TMP_Text>();
        // Controlled current sprites isolate the actual visual consumer from the host's item-data lookup.
        Sprite iconSprite=OfficialDungeonResultGradeCatalog.Find(5),qualitySprite=OfficialDungeonResultGradeCatalog.Find(6);
        foreach(var point in new[]{(amount:1L,type:1,show:true,visible:false),(amount:12345L,type:1,show:true,visible:true),(amount:9L,type:110,show:true,visible:false),(amount:0L,type:1,show:false,visible:false),(amount:long.MaxValue,type:1,show:true,visible:true)})
        {
            view.ConfigureVisuals(iconSprite,qualitySprite,point.type,point.amount,point.show);
            Require(icon.sprite==iconSprite&&icon.enabled&&icon.preserveAspect&&quality.sprite==qualitySprite&&quality.enabled,"actual image bindings");
            Require(count.gameObject.activeSelf==point.visible&&text.text==(point.visible?point.amount.ToString():""),"count, preview and type branches");
            Require(root.GetComponentsInChildren<Button>(true).All(b=>!b.interactable),"local display-only click state");
        }
        view.ConfigureVisuals(iconSprite,null,1,42,true);Require(!quality.enabled,"missing quality clears the prior frame");
        view.ConfigureVisuals(iconSprite,qualitySprite,1,42,true);
        yield return null;
        text.GetComponent<WorldMultiLanguageText>().Refresh();yield return null;
        Require(count.gameObject.activeSelf&&text.text=="42","count survives Start and language refresh");
        Canvas.ForceUpdateCanvases();Capture(camera,texture,Path.Combine(work,"current-dungeon-item-icon-count.png"));
        view.ConfigureVisuals(iconSprite,qualitySprite,1,1,true);yield return null;Canvas.ForceUpdateCanvases();Capture(camera,texture,Path.Combine(work,"current-dungeon-item-icon-single.png"));
        var progress=root.GetComponentInChildren<WorldItemProgress>(true);progress.gameObject.SetActive(true);progress.Compact=value=>value.ToString();
        progress.Init(2,3,WorldItemProgress.ProgressType.Require);Require(progress.mLeftCountText.Color==progress.mDefaultLackColor,"required count lacks color");
        progress.Init(3,3,WorldItemProgress.ProgressType.Require);Require(progress.mLeftCountText.Color==progress.mDefaultEnoughColor,"required count equality enough color");
        progress.Init(3,0,WorldItemProgress.ProgressType.Submit);Require(progress.mLeftCountText.Color==progress.mDefaultLackColor,"submit zero lacks color");
        progress.Init(3,2,WorldItemProgress.ProgressType.Cost);Require(progress.mLeftCountText.Color==progress.mDefaultLackColor,"cost strictly greater lacks color");
        progress.Init(3,3,WorldItemProgress.ProgressType.Cost);Require(progress.mLeftCountText.Color==progress.mDefaultEnoughColor,"cost equality enough color");
        progress.Init("{0}",new object[]{"local"},Color.cyan);Require(progress.mRightCountText.Color==Color.cyan,"custom progress color");
        progress.gameObject.SetActive(false);progress.gameObject.SetActive(true);progress.Init(1,1,WorldItemProgress.ProgressType.Require);Require(progress.mRightCountText.Color==progress.mDefaultTextColor,"pooled progress colors reset");
        root.SetActive(false);Object.Destroy(root);Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);binder.Dispose();yield return null;
        Require(errors==0,"runtime errors");Debug.Log("Current native item icon passed: complete hierarchy, managed state references, actual shared bindings and visual consumer, all count/type/preview branches, repeated refresh, native progress branches and two renders with controlled current sprite inputs.");
    }
    static void Capture(Camera camera,RenderTexture texture,string path)
    {
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();
        var colors=pixels.GetPixels32();var bg=colors[0];Require(colors.Count(c=>Math.Abs(c.r-bg.r)+Math.Abs(c.g-bg.g)+Math.Abs(c.b-bg.b)>60)>1000,"native icon content renders");
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
