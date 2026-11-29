using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.World;
using Object=UnityEngine.Object;
public sealed class CurrentDungeonLeaveRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current leave view: "+message);}
    sealed class MutedSound:Zjcs.Official.ProfessionUI.IProfessionSoundHost
    {public readonly System.Collections.Generic.List<uint> Events=new System.Collections.Generic.List<uint>();public uint PostEvent(uint id,GameObject emitter){Events.Add(id);return 0;}}
    IEnumerator Start()
    {
        var routine=Check();
        while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var slots=new ProfileSlotCatalog(Path.Combine(work,"dungeon-leave-profiles"));string slot=slots.CreateSlot();
        var module=DailyDungeonModule.Open(slots,slot);int entries=module.RemainEntries;
        Require(module.TryBegin(11,0,_=>true,(_,__)=>true,(_,__,___)=>true,module.Catalog.settings.DailyDungeonBuyCostItemId,
            DateTimeOffset.Now.ToUnixTimeSeconds(),out string error),error);
        int first=module.ActiveRun.currentRoomId;Require(module.RecordRoomCleared(first,string.Empty),"persist original room boundary");
        var camera=new GameObject("Current native leave camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,1280,24);camera.targetTexture=texture;camera.orthographic=true;camera.orthographicSize=960;
        camera.transform.position=new Vector3(0,0,-2000);camera.nearClipPlane=1;camera.farClipPlane=4000;
        var canvas=new GameObject("Current leave canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.WorldSpace;canvas.worldCamera=camera;((RectTransform)canvas.transform).sizeDelta=new Vector2(1080,1920);
        var staging=new GameObject("Inactive current leave staging");staging.SetActive(false);
        var root=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/DailyDungeonConfirmEnterPanel"),staging.transform,false);
        var font=Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic");
        Type languageType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        using(var language=(IDisposable)Activator.CreateInstance(languageType,new object[]{font}))
        {
            var localize=languageType.GetMethod("LocalizedText",BindingFlags.Instance|BindingFlags.NonPublic);
            foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=key=>(string)localize.Invoke(language,new object[]{key,Array.Empty<object>()});
            languageType.GetMethod("Apply").Invoke(language,new object[]{root,"DailyDungeonConfirmEnterPanel"});
            var muted=new MutedSound();
            foreach(var sound in root.GetComponentsInChildren<Zjcs.Official.ProfessionUI.ButtonSound>(true))sound.ClickEvent.InstanceHost=muted;
            foreach(var sound in root.GetComponentsInChildren<Zjcs.Official.ProfessionUI.PopupWindowSound>(true))
            { Require(sound.ShowSound.IsValid&&!sound.HideSound.IsValid,"original popup opening event and null closing event");sound.ShowSound.InstanceHost=muted;sound.HideSound.InstanceHost=muted; }
            int saved=0,settled=0,rewards=0;var view=root.GetComponent<OfficialDungeonLeaveView>();
            view.Bind(()=>saved++,()=>{settled++;Require(module.Leave((receipt,run)=>{Require(!string.IsNullOrEmpty(receipt)&&run.clearedRoomIds.Contains(first),"actual room settlement boundary");rewards++;}),"actual local leave");});
            root.transform.SetParent(canvas.transform,false);root.SetActive(true);root.GetComponent<WorldPopupWindow>().Show();
            yield return new WaitForSeconds(.6f);yield return null;Canvas.ForceUpdateCanvases();
            Require(muted.Events.Count==1&&muted.Events[0]==root.GetComponentInChildren<Zjcs.Official.ProfessionUI.PopupWindowSound>(true).ShowSound.Id,"original popup sound posted once at opening");
            Require(!view.CountDownObject.activeSelf&&!view.CountDownSlider.activeSelf,"online countdown is not started by the existing local leave flow");
            Require(view.TitleText.Text=="离开副本路线"&&view.SaveText.Text=="保存并返回"&&view.SettleText.Text=="离开并结算","local host labels survive original Start localization");
            Require(view.LanguageFont.material.shader.name=="Hidden/JSZX/TextMeshPro","original text-effect shader");
            Require(view.RefuseBtn.interactable&&view.ConfirmBtn.interactable,"both actual native local actions available");
            foreach(var text in new[]{view.TitleText,view.DescriptionText})
            {
                var label=text.GetComponent<TMP_Text>();var material=label.fontSharedMaterial;
                Require(label.gameObject.activeInHierarchy&&label.font==view.LanguageFont&&material.mainTexture==view.LanguageFont.material.mainTexture,"current language font and text material use the same glyph atlas");
                Debug.Log("Current leave text "+label.name+" active="+label.gameObject.activeInHierarchy+" color="+label.color+" material="+material.name+" atlas="+material.mainTexture+" expectedAtlas="+font.material.mainTexture+" face="+material.GetColor("_FaceColor")+" outline="+material.GetFloat("_OutlineWidth"));
            }
            Capture(camera,texture,Path.Combine(work,"current-dungeon-leave.png"));
            view.RefuseBtn.onClick.Invoke();Require(saved==1&&settled==0&&module.ActiveRun!=null,"save-return preserves run");
            var reopened=DailyDungeonModule.Open(slots,slot);Require(reopened.ActiveRun!=null&&reopened.ActiveRun.currentRoomId==first&&reopened.ActiveRun.clearedRoomIds.Contains(first),"cold saved route restore");
            Require(reopened.RemainEntries==entries,"save-return does not consume claims");
            view.Bind(()=>saved+=10,()=>{settled++;Require(module.Leave((receipt,run)=>rewards++),"local leave after rebind");});
            view.ConfirmBtn.onClick.Invoke();Require(settled==1&&saved==1&&module.ActiveRun==null,"settlement callback is replaced rather than duplicated");
            Require(rewards==0&&module.PendingClaims.Count==1&&module.PendingClaims[0].run.clearedRoomIds.Contains(first),"graded leave preserves its pending claim before room rewards");
            Require(!module.Leave((receipt,run)=>rewards++)&&rewards==0,"leaving twice does not duplicate settlement");
            reopened=DailyDungeonModule.Open(slots,slot);Require(reopened.ActiveRun==null&&reopened.RemainEntries==entries&&reopened.PendingClaims.Count==1,"cold graded settlement restore and unchanged claim count");
            string ungradedSlot=slots.CreateSlot();var ungraded=DailyDungeonModule.Open(slots,ungradedSlot);
            Require(ungraded.TryBegin(11,0,_=>true,(_,__)=>true,(_,__,___)=>true,ungraded.Catalog.settings.DailyDungeonBuyCostItemId,
                DateTimeOffset.Now.ToUnixTimeSeconds(),out error),error);
            Require(ungraded.CurrentGrade()==0,"actual ungraded entry");
            view.Bind(()=>saved+=100,()=>Require(ungraded.Leave((receipt,run)=>{Require(!string.IsNullOrEmpty(receipt)&&run.clearedRoomIds.Count==0,"ungraded room reward boundary");rewards++;}),"actual ungraded leave"));
            view.ConfirmBtn.onClick.Invoke();Require(rewards==1&&ungraded.ActiveRun==null&&ungraded.PendingClaims.Count==0,"ungraded native action settles room rewards directly once");
            Require(!ungraded.Leave((receipt,run)=>rewards++)&&rewards==1,"ungraded reward boundary is not repeated");
            bool hidden=false;root.GetComponent<WorldPopupWindow>().Hide(()=>hidden=true);
            yield return new WaitForSeconds(.6f);Require(hidden&&!root.activeSelf,"original hide animation completes before window removal");
            root.SetActive(false);Object.Destroy(root);yield return null;
        }
        Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);
        Require(errors==0,"runtime component errors");
        Debug.Log("Current native leave flow passed: typed native controls, current localization, save-return and cold restore, actual local leave settlement, callback replacement and no duplicate reward boundary.");
    }
    static void Capture(Camera camera,RenderTexture texture,string path)
    {
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;
        var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
