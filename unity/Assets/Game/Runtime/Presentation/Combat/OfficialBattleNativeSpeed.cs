using System;
using System.Collections.Generic;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Offline.BattleSpeedUI;
using Zjcs.Offline.Progression;
using Zjcs.Official.BattleHudUI;
using Zjcs.Official.BattleSpeedUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.SystemMessages;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

namespace Zjcs.Presentation.Combat
{
    // Scene state and local operations for the unchanged current speed controls.
    public sealed class OfficialBattleNativeSpeed : IDisposable, IBattleSpeedServices,
        IBattleHudFightRoot, IBattleHudFightComponent, IBattleSpeedFightRoot, IBattleSpeedFightComponent,
        IBattleSpeedPlayer, IBattleSpeedPlayers, IBattleSpeedPlayerGame, IBattleSpeedRoleCharacter,
        IBattleSpeedCharacter, IBattleSpeedConditions, IBattleSpeedRequests, IBattleSpeedMessages,
        IBattleSpeedGamePlayManager, IBattleSpeedTipDotSystem, IBattleSpeedAudio, IFightMainPanelCommonContext
    {
        sealed class StageProjection : IBattleHudStageInfo, IBattleSpeedStageInfo
        {
            readonly IBattleSpeedStageInfo source;
            public StageProjection(IBattleSpeedStageInfo source){this.source=source;}
            public StageType Type=>source.Type;
            int IBattleHudStageInfo.Type=>(int)source.Type;
            public bool JoinInMiddle=>source.JoinInMiddle;
        }
        sealed class Condition : IBattleSpeedCondition
        {
            readonly int id;readonly Func<int,bool> met;
            public Condition(int id,Func<int,bool> met){this.id=id;this.met=met;}
            public bool IsMet(IBattleSpeedPlayer player)=>met!=null && met(id);
        }
        sealed class Operation : IBattleSpeedChangeOperation
        {
            public float Target;public event Action<object> OnSuccess;
            public void Succeed(){OnSuccess?.Invoke(null);}
        }
        readonly OfflineBattleSpeedCatalog catalog;
        readonly OfficialBattleNativeSpeedLayout layout;
        readonly Func<OfflinePlayerProgress> readPlayer;
        readonly OfflineMainlineProgressSession profile;
        readonly Func<int,bool> conditionMet;
        readonly Func<float> readSpeed;
        readonly Action<float> writeSpeed;
        readonly Action restoreClock;
        readonly Func<IProfessionSoundHost> sound;
        readonly StageProjection stage;
        readonly Queue<Operation> requests=new Queue<Operation>();
        readonly OfflineBattleSpeedProgress sessionHistory=new OfflineBattleSpeedProgress();
        readonly SystemMessageSource messageSource=new SystemMessageSource();
        readonly OfficialBattleSpeedFightHost fight;
        GameObject speedRoot,messageRoot;
        FightMainPanelSpeedModule module;
        FightMainPanelSyncRotateAnimation rotation;
        SystemMessageFontBinding speedFonts,messageFonts;
        bool disposed,initialized;
        int previousLevel;
        public long StageId{get;}
        public GamePlayModeType Mode=>catalog.GetGamePlayModeByStageType(stage.Type);
        public GameObject Root=>speedRoot;
        public GameObject MessageRoot=>messageRoot;
        public string SlotPath=>layout.SlotPath;

        public OfficialBattleNativeSpeed(Transform lifetimeRoot,long stageId,Func<OfflinePlayerProgress> player,
            OfflineMainlineProgressSession profile,Func<int,bool> conditionMet,Func<float> readSpeed,
            Action<float> writeSpeed,Action restoreClock,Func<IProfessionSoundHost> sound)
        {
            catalog=OfflineBattleSpeedCatalog.LoadDefault();layout=OfficialBattleNativeSpeedLayout.Load();
            if(!catalog.TryGet(stageId,out var info))throw new InvalidOperationException("The current speed stage is unavailable: "+stageId);
            StageId=stageId;stage=new StageProjection(info);this.readPlayer=player??throw new ArgumentNullException(nameof(player));
            this.profile=profile;this.conditionMet=conditionMet;this.readSpeed=readSpeed??throw new ArgumentNullException(nameof(readSpeed));
            this.writeSpeed=writeSpeed??throw new ArgumentNullException(nameof(writeSpeed));this.restoreClock=restoreClock??throw new ArgumentNullException(nameof(restoreClock));this.sound=sound;
            var history=readPlayer()?.BattleSpeed;
            if(history!=null){sessionHistory.Clicked=history.Clicked;sessionHistory.MaximumMultiplier=history.MaximumMultiplier;}
            var owner=new GameObject("Current native speed fight state");owner.transform.SetParent(lifetimeRoot,false);
            fight=owner.AddComponent<OfficialBattleSpeedFightHost>();fight.Value=this;previousLevel=BaseLevel;
        }
        public FightBattleSpeedSettings CreateSettings()
        {
            var result=new FightBattleSpeedSettings();result.Speeds.AddRange(catalog.Battle.Speeds.Select(v=>(double)v));result.Labels.AddRange(catalog.Battle.SpeedUIs);
            foreach(var mode in catalog.Battle.PlayModeSpeeds)
            {
                var row=new FightBattleSpeedMode{Type=(int)mode.Type};
                foreach(var entry in mode.Speeds){var item=new FightBattleSpeedEntry{Index=entry.SpeedIndex};item.Conditions.AddRange(entry.Conditions);row.Speeds.Add(item);}
                result.Modes.Add(row);
            }
            return result;
        }
        public IReadOnlyList<int> ResolveSpeedIndices()=>CreateSettings().Resolve((int)Mode,conditionMet);
        public GameObject Mount(Transform slot,Transform mainRoot)
        {
            if(disposed || speedRoot!=null)throw new InvalidOperationException("The native speed view already has an owner.");
            var speedPrefab=Resources.Load<GameObject>("Combat/Speed/FightMainPanelSpeedUI");
            var messagePrefab=Resources.Load<GameObject>("UI/SystemMessages/SystemMsgPanel");
            if(speedPrefab==null || messagePrefab==null)throw new InvalidOperationException("Current native speed resources are missing.");
            var grid=slot.GetComponent<GridLayoutGroup>()??slot.gameObject.AddComponent<GridLayoutGroup>();
            JsonUtility.FromJsonOverwrite(layout.SlotGridJson,grid);
            var staging=new GameObject("Native speed initialization",typeof(RectTransform));staging.SetActive(false);staging.transform.SetParent(slot,false);
            try
            {
                speedRoot=Object.Instantiate(speedPrefab,staging.transform,false);speedRoot.name="FightMainPanelSpeedUI";
                foreach(var ui in speedRoot.GetComponentsInChildren<GameUIBase>(true))ui.mFightRoot=this;
                BattleSpeedBindings.Bind(speedRoot,this);
                var font=messagePrefab.GetComponentInChildren<TMP_Text>(true).font;
                foreach(var text in speedRoot.GetComponentsInChildren<TMP_Text>(true)){text.font=font;text.fontSharedMaterial=font.material;}
                speedFonts=new SystemMessageFontBinding(speedRoot);
                foreach(var text in speedRoot.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=catalog.GetText;
                rotation=mainRoot.gameObject.AddComponent<FightMainPanelSyncRotateAnimation>();rotation.mFightRoot=this;
                JsonUtility.FromJsonOverwrite(JsonUtility.ToJson(new RotationData{mSpeed=layout.RotationSpeed}),rotation);
                module=speedRoot.GetComponent<FightMainPanelSpeedModule>();module.mFightRoot=this;module.Init(this);
                var canvas=mainRoot.GetComponentInParent<Canvas>().rootCanvas;
                messageRoot=Object.Instantiate(messagePrefab,staging.transform,false);
                messageRoot.GetComponent<SystemMsgPanel>().Messages=messageSource;
                messageFonts=new SystemMessageFontBinding(messageRoot);
                foreach(var text in messageRoot.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=catalog.GetText;
                messageRoot.transform.SetParent(canvas.transform,false);
                speedRoot.transform.SetParent(slot,false);module.OnActivate();
                return speedRoot;
            }
            catch{Dispose();throw;}
            finally{Release(staging);}
        }
        [Serializable] sealed class RotationData {public Vector3 mSpeed;public Transform[] mSyncRotateObjects=new Transform[0];}
        public void Initialize(){if(initialized)return;initialized=true;OnInitialized?.Invoke();}
        public void NotifySpeedChanged(){OnSpeedUpdate?.Invoke();}
        public void SetVisible(bool visible){if(messageRoot!=null)messageRoot.SetActive(visible);}
        public void Tick()
        {
            if(disposed)return;
            if(previousLevel!=BaseLevel){previousLevel=BaseLevel;OnPlayerUpdate.Invoke();}
            int count=requests.Count;
            while(count-->0)
            {
                var request=requests.Dequeue();float before=Speed;
                request.Succeed();
                if(Speed!=before)
                {
                    if(profile!=null)
                    {
                        var result=OfflineBattleSpeedHistory.RecordSuccessfulSwitch(profile,Speed);
                        if(result.Status!=ProgressionResultStatus.Applied && result.Status!=ProgressionResultStatus.Unchanged)
                            throw new InvalidOperationException(result.Message);
                    }
                    else{sessionHistory.Clicked=true;sessionHistory.MaximumMultiplier=Math.Max(sessionHistory.MaximumMultiplier,Speed);}
                    OnUpdateBlackboardData?.Invoke(new BattleSpeedBlackboardKey(BattleSpeedBlackboardValue.GameSpeedClicked),null);
                }
            }
        }
        int BaseLevel=>readPlayer()?.Level??0;
        OfflineBattleSpeedProgress History=>profile?.Save?.Player?.BattleSpeed??sessionHistory;
        public IBattleSpeedPlayer MainPlayer=>this;
        public object MainTeam=>null; // Local battles have one controlling player.
        public IBattleSpeedPlayers Players=>this;
        public IBattleSpeedSettings Settings=>catalog;
        public IBattleSpeedStages Stages=>catalog;
        public IBattleSpeedModes Modes=>catalog;
        public IBattleSpeedLanguage Language=>catalog;
        public IBattleSpeedMessages Messages=>this;
        public IBattleSpeedRequests Requests=>this;
        public IBattleSpeedFightRoot FightRoot=>this;
        public IBattleSpeedGamePlayManager GamePlay=>this;
        public IBattleSpeedTipDotSystem TipDots=>this;
        public IBattleSpeedAudio Audio=>this;
        public float MaxSpeed=>layout.MaxSpeed;
        public bool HasFightRoot=>!disposed;
        public bool Initialized=>initialized;
        public BattleHudFight Fight=>fight;
        public event Action OnInitialized;
        IBattleHudStageInfo IBattleHudFightComponent.StageInfo=>stage;
        public IBattleSpeedStageInfo StageInfo=>stage;
        public float Speed{get=>readSpeed();set{writeSpeed(value);}}
        public event Action OnSpeedUpdate;
        public FightCreateModeType FightCreateMode=>FightCreateModeType.Common;
        public bool IsBattleAccelerateLimited()=>catalog.IsAccelerateLimited(BaseLevel);
        public PlayerFightState GameState=>PlayerFightState.Fighting;
        public IBattleSpeedConditions Conditions=>this;
        public IBattleSpeedCondition GetCondition(int id)=>new Condition(id,conditionMet);
        public T GetBlackboardDataValue<T>(BattleSpeedBlackboardKey key)
            => (T)(key.Value==BattleSpeedBlackboardValue.GameSpeedClicked?(object)History.Clicked:(object)History.MaximumMultiplier);
        public event Action<IBattleSpeedBlackboardKey,object> OnUpdateBlackboardData;
        public IBattleSpeedPlayerGame GameData=>this;
        public UnityEvent OnTeamUpdate{get;}=new UnityEvent();
        public UnityEvent OnPlayerUpdate{get;}=new UnityEvent();
        public bool IsGamePlayback=>false;
        public IBattleSpeedRoleCharacter GameCharacter=>this;
        public IBattleSpeedCharacter Character=>this;
        public bool IsMember=>false;
        public IBattleSpeedChangeOperation ChangeSpeed(BattleSpeedChangeRequest request)
        {
            if(request.StageType!=stage.Type || request.Speed>MaxSpeed
                || !catalog.Battle.GetValidSpeedConfig(this,Mode).Contains(request.Speed))
                throw new InvalidOperationException("The requested speed does not match the current local battle.");
            var operation=new Operation{Target=request.Speed};requests.Enqueue(operation);return operation;
        }
        public void SystemMsg(string text)=>messageSource.SystemMsg(text);
        public void ShowErrText(int id,object[] args,bool showLog)
        {
            if(id!=6105)throw new InvalidOperationException("An unbound native speed error was requested: "+id);
            messageSource.SystemMsg(string.Format(layout.MemberErrorText,args??new object[0]));
        }
        public void WarnSpeedOutOfRange(float value,float maximum)=>Debug.LogWarning("Battle speed exceeds the original maximum: "+value+" / "+maximum);
        public event Action OnPlayGameFinished;
        public void Finish(){OnPlayGameFinished?.Invoke();}
        public void ResetTimeScale()=>restoreClock();
        public Action OnTipDotShowChanged{get;set;}
        public bool IsShowTipDot=>true;
        public void Post(uint id,GameObject owner){sound?.Invoke()?.PostEvent(id,owner);}
        public FightMainPanelExtBehaviour ExtBehaviour=>null;
        public void AddSyncRotateAnimationProvider(ISyncRotateAnimationProvider provider)=>rotation.AddSyncProvider(provider);
        public void RemoveSyncRotateAnimationProvider(ISyncRotateAnimationProvider provider){if(rotation!=null)rotation.RemoveSyncProvider(provider);}
        public void RequestFlushVisibility(){module?.OnActivate();}
        static void Release(Object value)
        {
            if(value==null)return;
            if(Application.isPlaying)Object.Destroy(value);else Object.DestroyImmediate(value);
        }
        public void Dispose()=>Dispose(true);
        internal void DisposeFromFight()=>Dispose(false);
        void Dispose(bool releaseFight)
        {
            if(disposed)return;
            if(module!=null)module.OnDispose();
            if(speedRoot!=null)speedRoot.SetActive(false);if(messageRoot!=null)messageRoot.SetActive(false);
            speedFonts?.Dispose();messageFonts?.Dispose();requests.Clear();
            Release(speedRoot);Release(messageRoot);Release(rotation);
            disposed=true;if(releaseFight && fight!=null)Release(fight.gameObject);
        }
    }
}
