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
using Zjcs.Combat.Official;
using Zjcs.Offline.HomeHudUI;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.BattleResultUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentDemonResultPanelValidation
{
    const string Key="Zjcs.CurrentDemonResultPanel";
    static CurrentDemonResultPanelValidation()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Key,false))
                new GameObject("DemonPanelFixture").AddComponent<CurrentDemonResultPanelRunner>();
        };
        EditorApplication.update+=()=>{
            if(SessionState.GetBool(Key,false)&&EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+"Deadline",float.MaxValue))
                Finish(new TimeoutException("Current demon result panel timeout."));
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
        else Debug.Log("CURRENT_DEMON_PANEL_PASSED: native panel, controlled battle report, original reward binding, transform branches, report and leave actions, reopen and disposal.");
        EditorApplication.Exit(error==null?0:1);
    }
}
public sealed class CurrentDemonResultPanelRunner:MonoBehaviour,IBattleBossResultHost,IBattleResultBaseHost,IWorldWindowBlurManager
{
    Camera cameraUi;RenderTexture target;Canvas canvas;EventSystem events;Material blur;
    OfficialDemonResultAssets assets;OfflineDemonResultItemBindings items;GameObject root,maskRoot,staging;
    readonly List<IDisposable> bindings=new List<IDisposable>();FontAssetFontService fonts;OfflinePartnerUiSoundScope sounds;int errors,leaves,reports;long gameId;
    IEnumerator Start()
    {
        Application.runInBackground=true;AudioListener.volume=0;
        Application.logMessageReceived+=(message,trace,type)=>{if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;};
        var stack=new Stack<IEnumerator>();stack.Push(Check());
        while(stack.Count>0){bool more;object current=null;try{more=stack.Peek().MoveNext();if(more)current=stack.Peek().Current;}
            catch(Exception e){CurrentDemonResultPanelValidation.Finish(e);yield break;}
            if(!more){stack.Pop();continue;}if(current is IEnumerator nested){stack.Push(nested);continue;}yield return current;}
        CurrentDemonResultPanelValidation.Finish(errors==0?null:new Exception("Unexpected Unity errors: "+errors));
    }
    IEnumerator Check()
    {
        assets=OfficialDemonResultAssets.Load();Require(assets.Panel&&assets.RewardIcon,"actual demon panel and reward");
        LanguageManager.Initialize(new OfflinePartnerLocalizationService(assets.Bindings));
        fonts=OfflineHomeHudAssets.LoadDefault().CreateFontService();fonts.Initialize();fonts.SetupFont(assets.Font);
        cameraUi=new GameObject("DemonPanelCamera",typeof(Camera),typeof(AudioListener)).GetComponent<Camera>();
        cameraUi.orthographic=true;cameraUi.clearFlags=CameraClearFlags.SolidColor;cameraUi.backgroundColor=new Color(.12f,.2f,.28f);
        target=new RenderTexture(608,1080,24);target.Create();cameraUi.targetTexture=target;
        canvas=new GameObject("DemonPanelCanvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=cameraUi;canvas.planeDistance=1;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,1920);scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        events=new GameObject("DemonPanelPointer",typeof(EventSystem)).GetComponent<EventSystem>();
        staging=new GameObject("DemonPanelInactiveBinding",typeof(RectTransform));staging.SetActive(false);staging.transform.SetParent(canvas.transform,false);
        var homeGo=new GameObject("InactiveControlledHome");homeGo.SetActive(false);var home=homeGo.AddComponent<HomeFeatureRuntime>();
        var shared=ScriptableObject.CreateInstance<OfflineProfessionImageCatalog>();shared.Entries=Array.Empty<OfflineProfessionImageCatalog.Entry>();
        var masks=OfficialPartnerFriendshipWindowAssetCatalog.LoadDefault();blur=new Material(masks.BlurMaterial);
        var soundHost=gameObject.AddComponent<OfflineProfessionSoundHost>();soundHost.Bind(assets.Audio);
        sounds=new OfflinePartnerUiSoundScope(id=>assets.Audio.Events.Where(row=>row.EventId==id).Select(row=>row.Clip).SingleOrDefault());
        items=new OfflineDemonResultItemBindings(home,assets,shared,Create,canvas.transform,_=>{},_=>{});
        root=Create(assets.Panel,canvas.transform);root.SetActive(false);
        var panel=root.GetComponent<GameEndPanelDemonKing>();var basic=root.GetComponent<GameEndPanelBase>();var popup=root.GetComponent<WorldPopupWindow>();
        Require(panel&&basic&&popup&&panel.GameEndPanelBoss&&panel.LeaveGameBtn,"native panel fields");
        basic.Bind(this);root.SetActive(true);panel.Init(this);
        basic.InitMsg(new BattleResultData{StageId=4800,StageType=2,GameId=20,DamageValue=12345,Report=new FightBattleReport(),Players=Array.Empty<BattleResultPlayer>()});
        Require(gameId==20&&basic.ResultMsg.StageId==4800,"result and local game id");
        panel.RefreshAward(Array.Empty<OfficialBattleAwardEntry>());
        Require(!panel.GameEndPanelBoss.AwardContent.gameObject.activeSelf,"empty award branch");
        maskRoot=Object.Instantiate(masks.BlurMaskPrefab,staging.transform,false);maskRoot.SetActive(false);maskRoot.transform.SetParent(canvas.transform,false);
        var mask=maskRoot.GetComponent<WorldWindowBlurMask>();mask.BlurManager=this;
        yield return mask.Prepare(popup,false);popup.Show();mask.AttachToWindow(popup);yield return new WaitForSeconds(1.5f);
        Require(popup.State==WorldPopupWindow.EState.Show,"native popup shown");Capture("demon-panel-no-award.png");
        var transforms=root.GetComponentsInChildren<RectTransform>(true).ToDictionary(x=>x.GetInstanceID(),x=>new {x.anchoredPosition,x.localScale});
        panel.RefreshAward(new[]{new OfficialBattleAwardEntry{ItemId=41021,Count=300}});
        yield return new WaitForSeconds(3f);
        Require(panel.GameEndPanelBoss.AwardContent.gameObject.activeSelf,"native reward list active");
        Require(root.GetComponentsInChildren<RectTransform>(true).Any(x=>transforms.ContainsKey(x.GetInstanceID())&&(transforms[x.GetInstanceID()].anchoredPosition!=x.anchoredPosition||transforms[x.GetInstanceID()].localScale!=x.localScale)),"reward layout changed");
        Require(root.GetComponentsInChildren<AwardPanelItem>(false).Length>0,"native reward row instantiated");Capture("demon-panel-award.png");
        Click(basic.ReportButton);Require(reports==1,"report callback");Click(panel.LeaveGameBtn);Require(leaves==1,"leave callback");
        popup.Hide(()=>root.SetActive(false));yield return new WaitForSeconds(.5f);Require(!root.activeSelf,"popup closed");
        mask.UnattachToWindow();Object.Destroy(root);yield return null;
        root=Create(assets.Panel,canvas.transform);root.SetActive(false);panel=root.GetComponent<GameEndPanelDemonKing>();basic=root.GetComponent<GameEndPanelBase>();basic.Bind(this);root.SetActive(true);panel.Init(this);basic.InitMsg(new BattleResultData{StageId=4800,StageType=2,GameId=21,Report=new FightBattleReport(),Players=Array.Empty<BattleResultPlayer>()});
        Click(panel.LeaveGameBtn);Require(leaves==2&&gameId==21,"reopen has single leave subscription");
        root.SetActive(false);Object.Destroy(root);Object.Destroy(maskRoot);yield return null;
        foreach(var binding in bindings)binding.Dispose();items.Dispose();sounds.Dispose();fonts.Dispose();Object.Destroy(shared);Object.Destroy(homeGo);
        cameraUi.targetTexture=null;target.Release();Object.Destroy(target);
    }
    GameObject Create(GameObject prefab,Transform parent)
    {
        var value=Object.Instantiate(prefab,staging.transform,false);value.SetActive(false);
        bindings.Add(OfflineUiBindingModule.Register(value.transform,new OfflineUiBindings{Localize=items.Localize,Images=_=>items.Resources,Font=()=>assets.Font,Pool=(scope,source,dest,keep)=>!keep?Create(source,dest):throw new NotSupportedException()}));
        items.BindTree(value);
        foreach(var text in value.GetComponentsInChildren<WorldMultiLanguageText>(true)){text.Localizer=items.Localize;text.FontProvider=()=>assets.Font;text.Refresh();}
        foreach(var text in value.GetComponentsInChildren<TMP_Text>(true))if(text.font)fonts.SetupFont(text.font);
        foreach(var sound in value.GetComponentsInChildren<WorldButtonSound>(true))sound.Post=Post;
        foreach(var sound in value.GetComponentsInChildren<WorldPopupWindowSound>(true))sound.Post=Post;
        foreach(var sound in value.GetComponentsInChildren<WorldAnimationSoundPlayer>(true))sound.Post=Post;
        value.transform.SetParent(parent,false);value.SetActive(true);return value;
    }
    void Click(Button button){Require(button&&button.gameObject.activeInHierarchy,"clickable button");var e=new PointerEventData(events){button=PointerEventData.InputButton.Left};ExecuteEvents.Execute(button.gameObject,e,ExecuteEvents.pointerDownHandler);ExecuteEvents.Execute(button.gameObject,e,ExecuteEvents.pointerUpHandler);ExecuteEvents.Execute(button.gameObject,e,ExecuteEvents.pointerClickHandler);}
    void Post(AudioClip clip,GameObject owner){Require(clip&&owner,"actual bound sound");}
    public RenderTexture GetRenderTexture()=>RenderTexture.GetTemporary(target.width/13,target.height/13);
    public void ReleaseRenderTexture(RenderTexture value)=>RenderTexture.ReleaseTemporary(value);
    public void TakeAShot(RenderTexture value){Canvas.ForceUpdateCanvases();cameraUi.Render();Zjcs.Presentation.World.OfficialDungeonPopupMask.Blur(target,value,blur);}
    void Capture(string name){Canvas.ForceUpdateCanvases();cameraUi.Render();var old=RenderTexture.active;RenderTexture.active=target;var image=new Texture2D(target.width,target.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,target.width,target.height),0,0);image.Apply();RenderTexture.active=old;File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),image.EncodeToPNG());Object.Destroy(image);}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException(message);}
    public BattleResultBoss GetBoss(int stageId)=>new BattleResultBoss{Prefab=null,StageNameKey="stage_4800_name"};
    public IProfessionInfoTarget ResolvePlayer(int id)=>throw new NotSupportedException("Controlled empty report");
    public long MainPlayerId=>1;public string PlayerName(IProfessionInfoTarget target)=>"";public bool IsTeamMember(long id)=>false;
    public IFightThumbsUpUIHost ThumbsUp=>null;public GameObject InstantiateUi(GameObject prefab,Transform parent)=>Create(prefab,parent);public void LeaveGame(){leaves++;}
    public BattleResultStage GetStage(int id)=>new BattleResultStage{Id=id,Type=2};
    public ISet<int> ShareStageTypes=>new HashSet<int>();public ISet<int> SaveRecordStageTypes=>new HashSet<int>();public ISet<int> ThumbsUpStageTypes=>new HashSet<int>();
    public bool IsPlayback=>false;public bool IsAutoSaveRecordStage(int id)=>false;public bool HasLocalCapturedRecord(long id)=>false;
    public IEnumerable<long> TeamMemberTargetIds=>Array.Empty<long>();public void SetThumbsUpGameId(long id){gameId=id;}
    public void OpenReport(BattleResultData result){reports++;}public void OpenShare(long id)=>throw new NotSupportedException();
    public bool ActiveSaveRecord(long id,int type)=>false;public void ShowSaveRecordSuccess()=>throw new NotSupportedException();
}
#endif
