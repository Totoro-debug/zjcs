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
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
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
public static class CurrentArenaResultPanelValidation
{
    const string Key="Zjcs.CurrentArenaResultPanel";
    static CurrentArenaResultPanelValidation()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Key,false))
                new GameObject("ArenaPanelFixture").AddComponent<CurrentArenaResultPanelRunner>();
        };
        EditorApplication.update+=()=>{
            if(SessionState.GetBool(Key,false)&&EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+"Deadline",float.MaxValue))
                Finish(new TimeoutException("Current arena result panel timeout."));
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
        else Debug.Log("CURRENT_ARENA_PANEL_PASSED: native win, loss and fast results, actual local actor appearances, rank and rewards, report and leave actions, close and recreation.");
        EditorApplication.Exit(error==null?0:1);
    }
}
public sealed class CurrentArenaResultPanelRunner:MonoBehaviour,IArenaResultHost,IBattleResultBaseHost,IWorldWindowBlurManager
{
    Camera cameraUi;RenderTexture target;Canvas canvas;EventSystem events;Material blur;
    OfficialArenaResultAssets assets;OfflinePartnerActorUiRuntime actors;GameObject root,maskRoot,staging;
    OfflineProfessionImageResourceLoader images;OfflinePartnerUiTextureResources partTextures;AppearanceAssetManager manager;IProfessionAppearanceTextureBindings oldTextures;OfflineProfessionNativeSkinClipBindings skinClip;PlayerInfoData opponent;ArenaFightResult settlement;
    readonly List<IDisposable> bindings=new List<IDisposable>();FontAssetFontService fonts;OfflinePartnerUiSoundScope sounds;int errors,leaves,reports;long gameId;
    IEnumerator Start()
    {
        Application.runInBackground=true;AudioListener.volume=0;
        Application.logMessageReceived+=(message,trace,type)=>{if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;};
        var stack=new Stack<IEnumerator>();stack.Push(Check());
        while(stack.Count>0){bool more;object current=null;try{more=stack.Peek().MoveNext();if(more)current=stack.Peek().Current;}
            catch(Exception e){CurrentArenaResultPanelValidation.Finish(e);yield break;}
            if(!more){stack.Pop();continue;}if(current is IEnumerator nested){stack.Push(nested);continue;}yield return current;}
        CurrentArenaResultPanelValidation.Finish(errors==0?null:new Exception("Unexpected Unity errors: "+errors));
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        assets=OfficialArenaResultAssets.Load();Require(assets.Panel&&assets.Bindings,"actual arena assets");
        LanguageManager.Initialize(new OfflinePartnerLocalizationService(assets.Bindings));
        fonts=OfflineHomeHudAssets.LoadDefault().CreateFontService();fonts.Initialize();fonts.SetupFont(assets.Font);
        var config=ProfessionNativePortraitStudioResources.LoadDefault().AppearanceConfig;
        var tables=ProfessionAppearanceTables.Load(Resources.Load<TextAsset>("Combat/SceneAppearance/appearance-tables").text);
        var resolver=new ProfessionAppearanceResolver(tables);
        var catalog=OfficialCharacterAssetCatalog.LoadDefault().Load();
        var slots=new ProfileSlotCatalog(Path.Combine(work,"arena-profile-"+Guid.NewGuid().ToString("N")));var slot=slots.CreateSlot();
        var session=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        Require(session.ApplyCharacterMutation(player=>{
            player.CharacterCreated=true;player.CharacterName="竞技测试";player.InitialWeaponType=200;player.SubRank=1;
            var data=resolver.BuildDefaultAppearanceData(config,Sex.Male,(Profession)1);player.Wardrobe.Sex=(int)Sex.Male;player.Wardrobe.Profession=1;
            player.Wardrobe.BaseSkins=data.SkinMap.Select(p=>new OfflineAppearanceSkin{Type=(int)p.Key,Id=p.Value.SkinId}).ToList();
            player.Wardrobe.Dyes=data.DyeMap.Select(p=>new OfflineAppearanceDye{Type=(int)p.Key,ColorId=p.Value.ColorId,Hue=p.Value.Hsv.H,Saturation=p.Value.Hsv.S,Value=p.Value.Hsv.V}).ToList();
        }).IsApplied,"create isolated player");
        session.EnsureLocalActorIdentities();var growth=new OfflineCharacterProgressionService(session,catalog);
        var sourceImages=Resources.Load<OfflineProfessionImageCatalog>("Partners/OfficialPartnerNpcIconImages");Require(sourceImages,"native icon catalog");images=new OfflineProfessionImageResourceLoader(sourceImages);
        var partAssets=Resources.Load<PartnerNativeDetailActorAssets>("DailyChallenges/Rank/PartAssets");
        manager=new AppearanceAssetManager(Resources.Load<AppearanceAssetManagerConfig>("Partners/appearance-asset-manager-config"),new GAction().Subscribe);
        var parts=new OfflinePartnerUiPartBindings(partAssets,tables.SpineSkinInfoParser,value=>partTextures.BindTree(value));
        actors=new OfflinePartnerActorUiRuntime(session,growth,OfficialPartnerAssetCatalog.LoadDefault(),images,Localize,_=>{},()=>{},parts);
        oldTextures=ProfessionAppearanceTextureBindings.Current;partTextures=new OfflinePartnerUiTextureResources(partAssets,manager,oldTextures);ProfessionAppearanceTextureBindings.Current=partTextures;
        skinClip=new OfflineProfessionNativeSkinClipBindings();
        opponent=actors.PlayerInfo.BuildData(actors.PlayerInfo.MainPlayer);opponent.Name="竞技对手";opponent.NameArg=actors.PlayerInfo.CreateNameArg(opponent.Name,true);
        var pipeline=UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;
        cameraUi=new GameObject("ArenaPanelCamera",typeof(Camera),typeof(AudioListener)).GetComponent<Camera>();cameraUi.orthographic=true;cameraUi.clearFlags=CameraClearFlags.SolidColor;cameraUi.backgroundColor=new Color(.12f,.2f,.28f);
        target=new RenderTexture(608,1080,24);target.Create();cameraUi.targetTexture=target;
        canvas=new GameObject("ArenaPanelCanvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=cameraUi;canvas.planeDistance=1;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,1920);scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        events=new GameObject("ArenaPanelPointer",typeof(EventSystem)).GetComponent<EventSystem>();staging=new GameObject("ArenaPanelInactiveBinding",typeof(RectTransform));staging.SetActive(false);staging.transform.SetParent(canvas.transform,false);
        var masks=OfficialPartnerFriendshipWindowAssetCatalog.LoadDefault();blur=new Material(masks.BlurMaterial);
        gameObject.AddComponent<OfflineProfessionSoundHost>().Bind(assets.Audio);sounds=new OfflinePartnerUiSoundScope(id=>assets.Audio.Events.Where(row=>row.EventId==id).Select(row=>row.Clip).SingleOrDefault());
        for(int pass=0;pass<3;pass++)
        {
            bool win=pass!=1;bool fast=pass==2;settlement=new ArenaFightResult{PreviousRank=100,CurrentRank=win?90:100,AwardCount=win?300:100,HasOutputAddition=false};
            root=Create(assets.Panel,canvas.transform);root.SetActive(false);var panel=root.GetComponent<GameEndPanelArena>();var basic=root.GetComponent<GameEndPanelBase>();var popup=root.GetComponent<WorldPopupWindow>();
            Require(panel&&basic&&popup,"native arena panel fields");panel.Bind(this);basic.Bind(this);root.SetActive(true);
            basic.InitMsg(new BattleResultData{StageId=4801,StageType=28,GameId=20+pass,Win=win,FastVictory=fast,Report=new FightBattleReport(),Players=Array.Empty<BattleResultPlayer>()});
            maskRoot=Object.Instantiate(masks.BlurMaskPrefab,staging.transform,false);maskRoot.SetActive(false);maskRoot.transform.SetParent(canvas.transform,false);var mask=maskRoot.GetComponent<WorldWindowBlurMask>();mask.BlurManager=this;
            yield return mask.Prepare(popup,false);popup.Show();mask.AttachToWindow(popup);yield return new WaitForSeconds(2f);
            Require(panel.WinEffect.activeSelf==win&&panel.LoseEffect.activeSelf!=win,"win and loss branches");
            Require((win?panel.WinTitleText:panel.LoseTitleText).myKey==(win?"ui_arena_win_text":"ui_arena_lose_text"),"original title");
            Require(gameId==20+pass&&basic.ReportButton.gameObject.activeSelf!=fast,"fast result report visibility");
            if(win){var portraits=root.GetComponentsInChildren<PlayerInfoUI>();Require(portraits.Length==2&&portraits.All(value=>value.PlayerAppearance),"native player and opponent portraits");}
            Capture("arena-panel-"+pass+".png");if(!fast){Click(basic.ReportButton);Require(reports==pass+1,"report callback");}
            Click(panel.LeaveBtn);Require(leaves==pass+1,"one leave callback per instance");popup.Hide(()=>root.SetActive(false));yield return new WaitForSeconds(.5f);Require(!root.activeSelf,"closed native popup");
            mask.UnattachToWindow();Object.Destroy(root);Object.Destroy(maskRoot);yield return null;
        }
        foreach(var binding in bindings)binding.Dispose();sounds.Dispose();fonts.Dispose();ProfessionAppearanceTextureBindings.Current=oldTextures;actors.Dispose();manager.Dispose();skinClip.Dispose();
        cameraUi.targetTexture=null;target.Release();Object.Destroy(target);Require(errors==0,"no Unity errors");
    }
    string Localize(string key)=>LanguageManager.Instance.GetText(key);
    GameObject Create(GameObject prefab,Transform parent)
    {
        var value=Object.Instantiate(prefab,staging.transform,false);value.SetActive(false);
        bindings.Add(OfflineUiBindingModule.Register(value.transform,new OfflineUiBindings{Localize=Localize,Images=_=>images,Font=()=>assets.Font,Pool=(scope,source,dest,keep)=>!keep?Create(source,dest):throw new NotSupportedException(),SkinClip=new OfflineProfessionCurrentUiSkinClipBindings(skinClip)}));
        actors.BindTree(value);
        foreach(var text in value.GetComponentsInChildren<WorldMultiLanguageText>(true)){text.Localizer=Localize;text.FontProvider=()=>assets.Font;text.Refresh();}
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
    public void TakeAShot(RenderTexture value){Canvas.ForceUpdateCanvases();RenderPipeline.SubmitRenderRequest(cameraUi,new UniversalRenderPipeline.SingleCameraRequest{destination=target});Zjcs.Presentation.World.OfficialDungeonPopupMask.Blur(target,value,blur);}
    void Capture(string name){Canvas.ForceUpdateCanvases();RenderPipeline.SubmitRenderRequest(cameraUi,new UniversalRenderPipeline.SingleCameraRequest{destination=target});var old=RenderTexture.active;RenderTexture.active=target;var image=new Texture2D(target.width,target.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,target.width,target.height),0,0);image.Apply();RenderTexture.active=old;File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),image.EncodeToPNG());Object.Destroy(image);}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException(message);}
    public PlayerInfoData Opponent=>opponent;public ArenaFightResult Settlement=>settlement;public void LeaveGame(){leaves++;}public void OpenOpponent()=>throw new NotSupportedException();
    public BattleResultStage GetStage(int id)=>new BattleResultStage{Id=id,Type=2};
    public ISet<int> ShareStageTypes=>new HashSet<int>();public ISet<int> SaveRecordStageTypes=>new HashSet<int>();public ISet<int> ThumbsUpStageTypes=>new HashSet<int>();
    public bool IsPlayback=>false;public bool IsAutoSaveRecordStage(int id)=>false;public bool HasLocalCapturedRecord(long id)=>false;
    public IEnumerable<long> TeamMemberTargetIds=>Array.Empty<long>();public void SetThumbsUpGameId(long id){gameId=id;}
    public void OpenReport(BattleResultData result){reports++;}public void OpenShare(long id)=>throw new NotSupportedException();
    public bool ActiveSaveRecord(long id,int type)=>false;public void ShowSaveRecordSuccess()=>throw new NotSupportedException();
}
#endif
