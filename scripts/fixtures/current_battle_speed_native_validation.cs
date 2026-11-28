using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Official.BattleHudUI;
using Zjcs.Official.BattleSpeedUI;
using Object=UnityEngine.Object;

public sealed class CurrentBattleSpeedNativeValidationRunner:MonoBehaviour
{
    public Action<string> Completed;
    string error;
    void Log(string text,string stack,LogType type) {if(type==LogType.Error || type==LogType.Exception || type==LogType.Assert) error=text+"\n"+stack;}
    IEnumerator Start()
    {
        Application.logMessageReceived+=Log;var routine=Check();string failure=null;
        while(true)
        {
            bool more=false;object next=null;
            try {more=routine.MoveNext();if(more)next=routine.Current;}catch(Exception e){failure=e.ToString();}
            if(failure!=null || !more)break;yield return next;
        }
        Application.logMessageReceived-=Log;Completed(failure??error);
    }
    static void Require(bool value,string detail){if(!value)throw new InvalidOperationException(detail);}
    IEnumerator Check()
    {
        var catalog=CurrentBattleSpeedContextChecks.Run();
        CurrentBattleSpeedHistoryChecks.Run();
        float oldScale=Time.timeScale;
        var host=new GameObject("Current speed source state");
        var canvasObject=new GameObject("Native speed canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster));
        var cameraObject=new GameObject("Native speed camera");
        var eventObject=new GameObject("Synthetic native speed pointer",typeof(EventSystem));
        var target=new RenderTexture(720,1280,24);GameObject instance=null;
        try
        {
            canvasObject.SetActive(false);
            var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;camera.transform.position=new Vector3(0,0,-10);
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);camera.targetTexture=target;
            var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
            var scaler=canvasObject.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(720,1280);scaler.matchWidthOrHeight=.5f;
            var state=new State(catalog);var fight=host.AddComponent<CurrentSpeedNativeFight>();fight.Value=state;
            state.Fight=fight;var root=new Root(state);
            var prefab=Resources.Load<GameObject>("Combat/Speed/FightMainPanelSpeedUI");Require(prefab!=null,"Complete current native speed prefab loads");
            instance=Object.Instantiate(prefab,canvasObject.transform,false);
            Require(instance.GetComponentsInChildren<Transform>(true).Length==12,"All twelve original GameObjects and transforms survive");
            var scripts=instance.GetComponentsInChildren<MonoBehaviour>(true);
            Require(scripts.Length==23 && scripts.All(v=>v!=null),"All twenty-three original script components are bound");
            var animators=instance.GetComponentsInChildren<Animator>(true);Require(animators.Length==2 && animators.All(v=>v.runtimeAnimatorController!=null),"Both original controllers are present");
            foreach(var item in instance.GetComponentsInChildren<GameUIBase>(true))item.mFightRoot=root;
            instance.GetComponent<FightMainPanelSpeedModule>().mFightRoot=root;
            BattleSpeedBindings.Bind(instance,state);
            foreach(var text in instance.GetComponentsInChildren<Zjcs.Official.WorldUI.WorldMultiLanguageText>(true))text.Localizer=key=>key;
            foreach(var image in instance.GetComponentsInChildren<Image>(true))
                Require(image.sprite!=null,"Every original speed Image uses its native current sprite");
            canvasObject.SetActive(true);yield return null;yield return null;
            var speed=instance.GetComponent<FightMainPanelSpeedUI>();var itemUI=instance.GetComponent<FightMainPanelItem>();
            var dot=instance.GetComponent<GameSpeedRedDotItem>();var button=itemUI.Btn;
            var label=speed.mySpeedText.GetComponent<TMP_Text>();
            Require(label.text=="x1" && !itemUI.LockedGO.activeSelf,"Original initial label and restriction state");
            Require(dot.IsShow && dot.myRedDotObj.activeSelf,"Initial current red dot is computed from player blackboard state");
            Require(state.SpeedSubscribers==1 && state.BlackboardSubscribers==1,"Current source owns one subscription per live view");
            Canvas.ForceUpdateCanvases();var frame=new Vector3[4];button.GetComponent<RectTransform>().GetWorldCorners(frame);
            var center=canvasObject.GetComponent<RectTransform>().TransformPoint(canvasObject.GetComponent<RectTransform>().rect.center);
            instance.transform.position+=center-(frame[0]+frame[2])*.5f;
            var pointer=new PointerEventData(eventObject.GetComponent<EventSystem>()){button=PointerEventData.InputButton.Left};
            Action click=()=>ExecuteEvents.Execute(button.gameObject,pointer,ExecuteEvents.pointerClickHandler);
            click();Require(state.Pending!=null && state.Pending.Request.Speed==1.5f && state.Speed==1,"Request success owns the speed assignment");
            Require(state.AudioPosts==1 && state.LastEvent==3772241779,"Original button sound posts the current native event ID");
            state.Pending.Succeed();Require(state.Speed==1.5f && label.text=="x2","Current labels differ from real multipliers");
            yield return null;yield return null;
            Require(animators.Single(v=>v.gameObject==instance).GetCurrentAnimatorStateInfo(0).IsName("GamePanel_SpeedIcon_SpeedUp"),"StateSwitcher managed reference drives the original speed-up controller state");
            Canvas.ForceUpdateCanvases();Capture(camera,button.transform as RectTransform,target,"current-native-speed-up.png");
            state.Limited=true;state.OnTeamUpdate.Invoke();int before=state.RequestCount;click();
            Require(itemUI.LockedGO.activeSelf && state.RequestCount==before && state.Message==catalog.GetTextFormated("function_limit_level",5),"Official function restriction precedes the other click guards");
            state.Limited=false;state.Team=new object();state.OnTeamUpdate.Invoke();click();Require(state.Message==catalog.GetText("ui_game_speed_ui_tip_text"),"Real-team restriction uses its source message");
            state.Team=null;state.Member=true;state.OnTeamUpdate.Invoke();click();Require(state.ErrorId==6105,"Member restriction retains its original error");
            state.Member=false;state.Stage.Join=true;state.OnTeamUpdate.Invoke();click();Require(state.Message==catalog.GetText("ui_game_speed_tip_join_cause_text"),"Join-in-middle restriction retains its source message");
            state.Stage.Join=false;state.Match=true;state.OnTeamUpdate.Invoke();click();Require(state.Message==catalog.GetText("ui_game_speed_change_tip_in_match_text"),"Match restriction precedes normal switching");
            state.Match=false;state.TeamChallenge=true;state.OnTeamUpdate.Invoke();before=state.RequestCount;click();Require(state.RequestCount==before,"Team challenge suppresses switching");
            state.TeamChallenge=false;state.OnTeamUpdate.Invoke();state.Clicked=true;state.MaxSeen=2;state.EmitBlackboard();Require(!dot.IsShow,"Clicked red dot stays hidden when the best unlocked speed was seen");
            state.MaxSeen=1;state.EmitBlackboard();Require(dot.IsShow,"Higher currently unlocked speed restores the red dot");
            state.ShowTips=false;state.OnTipDotShowChanged?.Invoke();Require(dot.IsShow && !dot.myRedDotObj.activeSelf,"Tip-dot visibility preserves the original IsShow semantics");
            state.ShowTips=true;state.OnTipDotShowChanged?.Invoke();
            instance.SetActive(false);Require(state.SpeedSubscribers==0 && state.BlackboardSubscribers==0 && state.OnTipDotShowChanged==null,"Disabling releases all owned source subscriptions");
            state.Playback=true;instance.SetActive(true);yield return null;
            Require(state.Speed==1 && label.text=="x1" && !itemUI.LockedGO.activeSelf,"Replay reactivation applies its configured default");
            before=state.RequestCount;click();Require(state.Speed==1.5f && state.RequestCount==before,"Replay switches logic directly without a request");
            speed.SetUpdateSpeedType(FightMainPanelSpeedUI.EUpdateSpeedType.None);click();Require(state.Speed==2,"None retains the previous update strategy");
            instance.SetActive(false);state.Playback=false;state.Team=null;state.Speed=1;instance.SetActive(true);yield return null;
            itemUI.StateSwitcher.SetState(false);yield return null;
            Require(animators.Single(v=>v.gameObject==instance).GetCurrentAnimatorStateInfo(0).IsName("GamePanel_SpeedIcon_Normal"),"Original normal trigger and animation survive");
            Capture(camera,button.transform as RectTransform,target,"current-native-speed-normal.png");
            Require(state.ResetCount>=2 && state.SpeedSubscribers==1,"Reactivation does not duplicate speed listeners");
            instance.SetActive(false);Require(state.SpeedSubscribers==0,"Final lifecycle cleanup succeeds");
            Debug.Log("Current native speed flow passed: full hierarchy, all scripts, current native sprites, controllers, source lifecycle, request callback order, guards, red dot, replay and raster.");
        }
        finally
        {
            if(instance!=null)instance.SetActive(false);Object.Destroy(instance);Object.Destroy(canvasObject);Object.Destroy(host);Object.Destroy(cameraObject);Object.Destroy(eventObject);Object.Destroy(target);Time.timeScale=oldScale;
        }
    }
    static void Capture(Camera camera,RectTransform rect,RenderTexture target,string name)
    {
        var previous=RenderTexture.active;var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
        try
        {
            camera.Render();RenderTexture.active=target;pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
            var corners=new Vector3[4];rect.GetWorldCorners(corners);var points=corners.Select(v=>camera.WorldToScreenPoint(v)).ToArray();
            Require(points.All(v=>v.x>=0 && v.x<=target.width && v.y>=0 && v.y<=target.height),"Whole native speed button is visible");
            int x=Mathf.Clamp(Mathf.FloorToInt(points.Min(v=>v.x))-20,0,target.width-1),y=Mathf.Clamp(Mathf.FloorToInt(points.Min(v=>v.y))-20,0,target.height-1);
            int w=Mathf.Clamp(Mathf.CeilToInt(points.Max(v=>v.x))-x+20,1,target.width-x),h=Mathf.Clamp(Mathf.CeilToInt(points.Max(v=>v.y))-y+20,1,target.height-y);
            var crop=new Texture2D(w,h,TextureFormat.RGBA32,false);
            try {crop.SetPixels(pixels.GetPixels(x,y,w,h));crop.Apply();Require(crop.GetPixels32().Count(p=>p.r>90 || p.g>90 || p.b>90)>15,"Native speed raster is not blank");File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),crop.EncodeToPNG());}
            finally{Object.Destroy(crop);}
        }
        finally{RenderTexture.active=previous;Object.Destroy(pixels);}
    }
    sealed class Root:IBattleHudFightRoot
    {
        readonly State state;public Root(State state){this.state=state;}
        public bool HasFightRoot=>true;public bool Initialized=>true;public BattleHudFight Fight=>state.Fight;public event Action OnInitialized;
    }
    sealed class Stage:IBattleHudStageInfo,IBattleSpeedStageInfo
    {
        public bool Join;public StageType Type=>StageType.None;public bool JoinInMiddle=>Join;int IBattleHudStageInfo.Type=>(int)Type;
    }
    sealed class Operation:IBattleSpeedChangeOperation
    {
        public BattleSpeedChangeRequest Request;public event Action<object> OnSuccess;
        public void Succeed(){OnSuccess?.Invoke(null);}
    }
    sealed class Condition:IBattleSpeedCondition {public bool IsMet(IBattleSpeedPlayer player)=>true;}
    sealed class State:IBattleSpeedServices,IBattleSpeedFightRoot,IBattleSpeedFightComponent,IBattleHudFightComponent,
        IBattleSpeedStages,IBattleSpeedModes,IBattleSpeedSettings,IBattleSpeedBattleSettings,IBattleSpeedPlayer,IBattleSpeedPlayers,
        IBattleSpeedPlayerGame,IBattleSpeedRoleCharacter,IBattleSpeedCharacter,IBattleSpeedConditions,IBattleSpeedLanguage,
        IBattleSpeedMessages,IBattleSpeedRequests,IBattleSpeedGamePlayManager,IBattleSpeedTipDotSystem,IBattleSpeedAudio
    {
        readonly Zjcs.Offline.BattleSpeedUI.OfflineBattleSpeedCatalog catalog;
        public State(Zjcs.Offline.BattleSpeedUI.OfflineBattleSpeedCatalog catalog)
        {
            this.catalog=catalog;
            var source=SourceCurrentSpeedData.Create();Speeds=source.Speeds;SpeedUIs=source.SpeedUIs;
            PlayModeSpeeds=source.PlayModeSpeeds.Select(m=>new BattleSpeedMode{Type=(GamePlayModeType)m.Type,Speeds=m.Speeds.Select(e=>new BattleSpeedEntry{SpeedIndex=e.SpeedIndex,Conditions=e.Conditions}).ToList()}).ToList();
        }
        public Stage Stage=new Stage();public BattleHudFight Fight{get;set;}public bool Limited,Member,Match,TeamChallenge,Clicked,Playback;public float MaxSeen;public object Team;
        float speed=1;Action speedChanged,blackboardIgnored;Action<IBattleSpeedBlackboardKey,object> blackboard;
        public int SpeedSubscribers=>speedChanged?.GetInvocationList().Length??0;public int BlackboardSubscribers=>blackboard?.GetInvocationList().Length??0;
        public float Speed{get=>speed;set{speed=value;speedChanged?.Invoke();}}public event Action OnSpeedUpdate{add=>speedChanged+=value;remove=>speedChanged-=value;}
        public long StageId=>1;public FightCreateModeType FightCreateMode=>Match?FightCreateModeType.Match:(FightCreateModeType)0;
        public IBattleSpeedStageInfo StageInfo=>Stage;IBattleHudStageInfo IBattleHudFightComponent.StageInfo=>Stage;
        public bool HasFightRoot=>true;public IBattleSpeedPlayer MainPlayer=>this;public object MainTeam=>Team;public IBattleSpeedPlayers Players=>this;
        public IBattleSpeedSettings Settings=>catalog;public IBattleSpeedStages Stages=>this;public IBattleSpeedModes Modes=>this;public IBattleSpeedLanguage Language=>catalog;
        public IBattleSpeedMessages Messages=>this;public IBattleSpeedRequests Requests=>this;public IBattleSpeedFightRoot FightRoot=>this;public IBattleSpeedGamePlayManager GamePlay=>this;
        public IBattleSpeedTipDotSystem TipDots=>this;public IBattleSpeedAudio Audio=>this;public float MaxSpeed=>50;
        public bool TryGet(long id,out IBattleSpeedStageInfo info){info=Stage;return true;}public bool IsTeamChallengeStage(StageType type)=>TeamChallenge;public bool IsDomainTeamChallengeStage(StageType type)=>false;
        public GamePlayModeType GetGamePlayModeByStageType(StageType type)=>GamePlayModeType.None;
        public IBattleSpeedBattleSettings Battle=>this;public float RealTeamGameSpeed=>throw new InvalidOperationException("The current None mode resolves before the unrelated real-team fallback");
        public List<float> Speeds{get;}public List<string> SpeedUIs{get;}public List<BattleSpeedMode> PlayModeSpeeds{get;}public int RecordPlaybackSpeedDefaultIndex=>0;
        public bool IsBattleAccelerateLimited()=>Limited;public PlayerFightState GameState=>(PlayerFightState)0;public IBattleSpeedConditions Conditions=>this;
        public T GetBlackboardDataValue<T>(BattleSpeedBlackboardKey key)=>(T)(key.Value==BattleSpeedBlackboardValue.GameSpeedClicked?(object)Clicked:(object)MaxSeen);
        public event Action<IBattleSpeedBlackboardKey,object> OnUpdateBlackboardData{add=>blackboard+=value;remove=>blackboard-=value;}
        public void EmitBlackboard(){blackboard?.Invoke(new BattleSpeedBlackboardKey(BattleSpeedBlackboardValue.GameSpeedClicked),null);}
        public IBattleSpeedPlayerGame GameData=>this;public UnityEvent OnTeamUpdate{get;}=new UnityEvent();public UnityEvent OnPlayerUpdate{get;}=new UnityEvent();
        public bool IsGamePlayback=>Playback;public IBattleSpeedRoleCharacter GameCharacter=>this;public IBattleSpeedCharacter Character=>this;public bool IsMember=>Member;
        public IBattleSpeedCondition GetCondition(int id)=>new Condition();public string GetText(string key)=>key;public string GetTextFormated(string key,params object[] args)=>key;
        public BattleSpeedTextArguments GetBattleAccelerateLimitText()=>new BattleSpeedTextArguments{Key="limit:accelerate"};
        public string Message;public int ErrorId;public void SystemMsg(string text){Message=text;}public void ShowErrText(int id,object[] args,bool showLog){ErrorId=id;}
        public void WarnSpeedOutOfRange(float value,float max){throw new InvalidOperationException("Unexpected invalid speed request");}
        public Operation Pending;public int RequestCount;public IBattleSpeedChangeOperation ChangeSpeed(BattleSpeedChangeRequest request){RequestCount++;return Pending=new Operation{Request=request};}
        public event Action OnPlayGameFinished;public int ResetCount;public void ResetTimeScale(){ResetCount++;}
        public Action OnTipDotShowChanged{get;set;}public bool ShowTips=true;public bool IsShowTipDot=>ShowTips;
        public int AudioPosts;public uint LastEvent;public void Post(uint id,GameObject owner){AudioPosts++;LastEvent=id;}
    }
    public sealed class CurrentSpeedNativeFight:BattleHudFight
    {
        public IBattleHudFightComponent Value;public override IBattleHudFightComponent Component=>Value;
    }
}
