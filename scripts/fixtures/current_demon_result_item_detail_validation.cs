#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentDemonItemDetailValidation
{
    const string Key="Zjcs.CurrentDemonItemDetail";
    static CurrentDemonItemDetailValidation()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Key,false))
                new GameObject("DemonItemDetailFixture").AddComponent<CurrentDemonItemDetailRunner>();
        };
        EditorApplication.update+=()=>{
            if(SessionState.GetBool(Key,false)&&EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+"Deadline",float.MaxValue))
                Finish(new TimeoutException("Current demon item detail timeout."));
        };
    }
    public static void Run()
    {
        string work=Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if(!Path.GetFullPath(Application.dataPath).StartsWith(work+Path.DirectorySeparatorChar))throw new InvalidOperationException("Owned isolated project required.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Key,true);SessionState.SetFloat(Key+"Deadline",(float)EditorApplication.timeSinceStartup+180);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key,false);
        if(error!=null)Debug.LogException(error);
        else Debug.Log("CURRENT_DEMON_ITEM_DETAIL_PASSED: actual demon item and existing item bindings, native popup, icon, description, inventory count and mask close; home inventory is a controlled zero-count port.");
        EditorApplication.Exit(error==null?0:1);
    }
}
public sealed class CurrentDemonItemDetailRunner:MonoBehaviour,IWorldWindowBlurManager
{
    Camera cameraUi;RenderTexture target;Canvas canvas;EventSystem events;Material blur;
    OfficialDemonResultAssets assets;OfflineDemonResultItemBindings items;GameObject root,maskRoot,staging;
    IDisposable binding;FontAssetFontService fonts;OfflinePartnerUiSoundScope sounds;int errors;
    IEnumerator Start()
    {
        Application.runInBackground=true;AudioListener.volume=0;
        Application.logMessageReceived+=(message,trace,type)=>{if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;};
        var stack=new Stack<IEnumerator>();stack.Push(Check());
        while(stack.Count>0){bool more;object current=null;try{more=stack.Peek().MoveNext();if(more)current=stack.Peek().Current;}
            catch(Exception e){CurrentDemonItemDetailValidation.Finish(e);yield break;}
            if(!more){stack.Pop();continue;}if(current is IEnumerator nested){stack.Push(nested);continue;}yield return current;}
        CurrentDemonItemDetailValidation.Finish(errors==0?null:new Exception("Unexpected Unity errors: "+errors));
    }
    IEnumerator Check()
    {
        assets=OfficialDemonResultAssets.Load();Require(assets.ItemDetail&&assets.RewardIcon&&assets.DetailQualityBackground,"actual demon item detail bindings");
        LanguageManager.Initialize(new OfflinePartnerLocalizationService(assets.Bindings));
        fonts=OfflineHomeHudAssets.LoadDefault().CreateFontService();fonts.Initialize();fonts.SetupFont(assets.Font);
        cameraUi=new GameObject("DemonItemCamera",typeof(Camera),typeof(AudioListener)).GetComponent<Camera>();
        cameraUi.orthographic=true;cameraUi.clearFlags=CameraClearFlags.SolidColor;cameraUi.backgroundColor=new Color(.12f,.2f,.28f);
        target=new RenderTexture(608,1080,24);target.Create();cameraUi.targetTexture=target;
        canvas=new GameObject("DemonItemCanvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=cameraUi;canvas.planeDistance=1;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,1920);scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        events=new GameObject("DemonItemPointer",typeof(EventSystem)).GetComponent<EventSystem>();
        staging=new GameObject("DemonItemInactiveBinding",typeof(RectTransform));staging.SetActive(false);staging.transform.SetParent(canvas.transform,false);
        var homeGo=new GameObject("InactiveControlledHome");homeGo.SetActive(false);var home=homeGo.AddComponent<HomeFeatureRuntime>();
        var shared=ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();shared.Entries=Array.Empty<OfflineProfessionImageCatalog.Entry>();
        var masks=OfficialPartnerFriendshipWindowAssetCatalog.LoadDefault();blur=new Material(masks.BlurMaterial);
        var soundHost=gameObject.AddComponent<OfflineProfessionSoundHost>();soundHost.Bind(assets.Audio);
        sounds=new OfflinePartnerUiSoundScope(id=>assets.Audio.Events.Where(row=>row.EventId==id).Select(row=>row.Clip).SingleOrDefault());
        items=new OfflineDemonResultItemBindings(home,assets,shared,Create,canvas.transform,Show,Close);
        items.PopupInfoDialog(items.GetItemInfo(41021),null,0,opened=>root=opened);
        Require(root,"actual demon detail opened by existing binding");
        var popup=root.GetComponent<WorldPopupWindow>();maskRoot=Object.Instantiate(masks.BlurMaskPrefab,staging.transform,false);maskRoot.SetActive(false);maskRoot.transform.SetParent(canvas.transform,false);
        var mask=maskRoot.GetComponent<WorldWindowBlurMask>();mask.BlurManager=this;popup.SetMaskClickAction(()=>Close(root));
        yield return mask.Prepare(popup,false);popup.Show();mask.AttachToWindow(popup);
        yield return new WaitForSeconds(.9f);
        var detail=root.GetComponent<ItemDetailDialog>();Require(popup.State==WorldPopupWindow.EState.Show&&detail.ItemInfo.ClassId==41021,"native popup and actual item");
        Require(detail.ItemImage.sprite==assets.RewardIcon&&detail.QualityBg.sprite==assets.DetailQualityBackground,"actual reward and quality sprites");
        Require(detail.ItemCountGo.activeSelf&&detail.ItemCountText.Text.Contains("0")&&!detail.ItemSourceObj.activeSelf,"controlled empty count and original source-free branch");
        Require(detail.NameText.Text==items.Localize("item_41021_name")&&!string.IsNullOrEmpty(detail.DescText.Text),"original item title and description");
        Capture("demon-item-detail-open.png");yield return new WaitForSeconds(.6f);
        var pointer=new PointerEventData(events){button=PointerEventData.InputButton.Left};
        ExecuteEvents.Execute(mask.Button.gameObject,pointer,ExecuteEvents.pointerDownHandler);
        ExecuteEvents.Execute(mask.Button.gameObject,pointer,ExecuteEvents.pointerUpHandler);
        ExecuteEvents.Execute(mask.Button.gameObject,pointer,ExecuteEvents.pointerClickHandler);
        yield return new WaitForSeconds(popup.mHideClip.length+.2f);Require(!root.activeSelf,"native mask closes detail");Capture("demon-item-detail-closed.png");
        Object.Destroy(root);Object.Destroy(maskRoot);yield return null;
        binding.Dispose();items.Dispose();sounds.Dispose();fonts.Dispose();Object.Destroy(shared);Object.Destroy(homeGo);
        cameraUi.targetTexture=null;target.Release();Object.Destroy(target);
    }
    GameObject Create(GameObject prefab,Transform parent)
    {
        var value=Object.Instantiate(prefab,staging.transform,false);value.SetActive(false);
        binding=OfflineUiBindingModule.Register(value.transform,new OfflineUiBindings{Localize=items.Localize,Images=_=>items.Resources,Font=()=>assets.Font});
        items.BindTree(value);
        foreach(var text in value.GetComponentsInChildren<WorldMultiLanguageText>(true)){text.Localizer=items.Localize;text.FontProvider=()=>assets.Font;text.Refresh();}
        foreach(var text in value.GetComponentsInChildren<TMP_Text>(true))if(text.font)fonts.SetupFont(text.font);
        foreach(var sound in value.GetComponentsInChildren<WorldButtonSound>(true))sound.Post=Post;
        foreach(var sound in value.GetComponentsInChildren<WorldPopupWindowSound>(true))sound.Post=Post;
        value.transform.SetParent(parent,false);value.SetActive(true);return value;
    }
    void Post(AudioClip clip,GameObject owner){Require(clip&&owner,"actual bound sound");}
    void Show(GameObject value){}
    void Close(GameObject value){value.GetComponent<WorldPopupWindow>().Hide(()=>{maskRoot.GetComponent<WorldWindowMask>().UnattachToWindow();value.SetActive(false);});}
    public RenderTexture GetRenderTexture()=>RenderTexture.GetTemporary(target.width/13,target.height/13);
    public void ReleaseRenderTexture(RenderTexture value)=>RenderTexture.ReleaseTemporary(value);
    public void TakeAShot(RenderTexture value){Canvas.ForceUpdateCanvases();cameraUi.Render();Zjcs.Presentation.World.OfficialDungeonPopupMask.Blur(target,value,blur);}
    void Capture(string name){Canvas.ForceUpdateCanvases();cameraUi.Render();var old=RenderTexture.active;RenderTexture.active=target;var image=new Texture2D(target.width,target.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,target.width,target.height),0,0);image.Apply();RenderTexture.active=old;File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),image.EncodeToPNG());Object.Destroy(image);}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException(message);}
}
#endif
