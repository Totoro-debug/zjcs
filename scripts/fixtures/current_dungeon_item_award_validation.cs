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
using Zjcs.Official.HomeAwardUI;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonItemAwardRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current award container: "+reason);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var camera=new GameObject("Current award-container camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,720,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current composed award canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var staging=new GameObject("Inactive current award staging");staging.SetActive(false);
        var row=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/AwardPanelItem"),staging.transform,false);
        var award=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/ItemAwardIcon"),row.transform.Find("DelayShow"),false);
        var view=award.GetComponent<HomeAwardIcon>();Require(view&&view.Anchor,"actual full shared controller and serialized anchor");
        var icon=Object.Instantiate(Resources.Load<GameObject>(DailyDungeonResultItemIconAdapter.ResourcePath),view.Anchor,false);
        using(var binder=new DailyDungeonUiBindingModule(Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic")))
        {
            binder.Apply(row,"AwardPanelItem");binder.Apply(award,"ItemAwardIcon");binder.Apply(icon,"ItemIcon");
            var iconView=icon.AddComponent<DailyDungeonResultItemIconAdapter>();
            iconView.ConfigureVisuals(OfficialDungeonResultGradeCatalog.Find(5),null,1,42,true);
            var switcher=typeof(HomeAwardIcon).GetField("mIconStateSwitcher",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(view);
            var set=switcher.GetType().GetMethod("SetState");var stateType=set.GetParameters()[0].ParameterType;
            foreach(int state in new[]{1,2,3,0})
            {
                set.Invoke(switcher,new[]{Enum.ToObject(stateType,state)});
                Require(award.GetComponentsInChildren<Transform>(true).Single(t=>t.name=="AgioObj").gameObject.activeSelf==(state!=0),"native conversion-overlay state "+state);
                Require(award.GetComponentsInChildren<Transform>(true).Single(t=>t.name=="AgiotagePiece").gameObject.activeSelf==(state==1||state==3),"native pieces state "+state);
                Require(award.GetComponentsInChildren<Transform>(true).Single(t=>t.name=="RecyclePiece").gameObject.activeSelf==(state==2||state==3),"native token state "+state);
            }
            // Match both local hosts: the host owns reward data and instantiates its icon in Anchor.
            // No inventory, conversion service or complete result-window claim is exercised here.
            view.Anchor.gameObject.SetActive(true);row.transform.SetParent(canvas.transform,false);row.SetActive(true);
            var rect=(RectTransform)row.transform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=Vector2.zero;
            var rowView=row.GetComponent<AwardPanelItem>();rowView.Hide();rowView.Show();yield return new WaitForSeconds(.3f);
            Require(view.Anchor.GetChild(0)==icon.transform,"actual typed anchor retains host item");
            Require(icon.transform.Find("Content/BgCountText/CountText").GetComponent<TMP_Text>().text=="42","composed native quantity survives activation");
            for(int frame=0;frame<90&&row.GetComponent<CanvasGroup>().alpha<.99f;frame++)yield return null;
            var track=row.GetComponent<Animation>()[row.GetComponent<Animation>().clip.name];
            Require(row.GetComponent<CanvasGroup>().alpha>.99f,"original show playback reaches visible alpha; actual="+row.GetComponent<CanvasGroup>().alpha+" time="+track.time+" length="+track.length+" playing="+row.GetComponent<Animation>().isPlaying);
            Canvas.ForceUpdateCanvases();Capture(camera,texture,Path.Combine(work,"current-dungeon-item-award-composed.png"));
            rowView.Hide();Require(!award.activeInHierarchy,"original row hides its complete reward container");rowView.OnGameObjectPoolReset();rowView.Show();yield return new WaitForSeconds(.3f);
            Require(award.activeInHierarchy&&view.Anchor.GetChild(0)==icon.transform,"pooled row reuses the composed native hierarchy");
            row.SetActive(false);Object.Destroy(row);yield return null;
        }
        Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);yield return null;
        Require(errors==0,"runtime errors");Debug.Log("Current native award container passed: complete hierarchy, full shared controller fields, typed native anchor and image proxies, all managed overlay states, actual row/item composition, persistent quantity, pool show/hide and render with controlled current sprite input.");
    }
    static void Capture(Camera camera,RenderTexture texture,string path)
    {
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();
        var colors=pixels.GetPixels32();var bg=colors[0];File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
        Require(colors.Count(c=>Math.Abs(c.r-bg.r)+Math.Abs(c.g-bg.g)+Math.Abs(c.b-bg.b)>60)>1000,"composed native reward renders");
    }
}
