using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonClaimRunner:MonoBehaviour
{
    public Action<string> Completed;int errors,expectedDiagnostics;ILocalizationTextService texts;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType kind){if(kind==LogType.Error&&text=="Official dungeon claim diagnostic"&&expectedDiagnostics>0){expectedDiagnostics--;return;}if(kind==LogType.Error||kind==LogType.Exception||kind==LogType.Assert)errors++;}
    static void Require(bool condition,string why){if(!condition)throw new InvalidOperationException("Current native claim: "+why);}
    sealed class Dialog:IDailyDungeonClaimConfirmDialog
    {
        public DailyDungeonClaimTextArgs Text,Hint;public Action Confirm;
        public void Init(DailyDungeonClaimTextArgs text,Action confirm){Text=text;Confirm=confirm;}
        public void SetHintTextKey(DailyDungeonClaimTextArgs text){Require(Text!=null,"original dialog initializes before its hint");Hint=text;}
    }
    sealed class Host:IDailyDungeonClaimHost,IDailyDungeonClaimPlayer
    {
        public event Action<object> BenefitsUpdated,NewDayEntered;
        public event Action<int> OnUpdateDailyDungeonRemainCount;
        public IDailyDungeonClaimPlayer Player=>this;
        public int Remain=3,Buy=2,Maximum=4,BuyDialogs,Claims,PrivateClaims,LastTimes,DayChecks;
        public bool Ended=true,CanClaim=true,SameDay=true;
        public Action<int> Complete;public Action PrivateSuccess;
        public List<Dialog> Dialogs=new List<Dialog>();public List<string> Messages=new List<string>();
        public int Subscribers=>(BenefitsUpdated?.GetInvocationList().Length??0)+(NewDayEntered?.GetInvocationList().Length??0)+(OnUpdateDailyDungeonRemainCount?.GetInvocationList().Length??0);
        public int DailyFreeCount=>5;public DateTime Now=>new DateTime(2026,1,2,5,0,0);
        public int GetDailyDungeonRemainCount()=>Remain;
        public int GetDailyDungeonRemainBuyCount()=>Buy;
        public int GetTodayDailyDungeonMaxTimes()=>Maximum;
        public bool IsResultEnded=>Ended;
        public bool DailyDungeonCanReceiveReward(int id){Require(id==17,"pass exact original battle ID");return CanClaim;}
        public bool IsSameDay(DateTime first,DateTime second){Require(first==new DateTime(2026,1,1,5,0,0)&&second==Now,"delegate exact result timestamp and current clock");DayChecks++;return SameDay;}
        public void SystemMessage(string key)=>Messages.Add(key);
        public void PopupBuyCountDialog()=>BuyDialogs++;
        public void PopupConfirmDialog(Action<IDailyDungeonClaimConfirmDialog> configure){var dialog=new Dialog();configure(dialog);Dialogs.Add(dialog);}
        public void ClaimPrivate(Action succeeded){PrivateClaims++;PrivateSuccess=succeeded;}
        public void Claim(int times,Action<int> completed){Claims++;LastTimes=times;Complete=completed;}
        public void Benefits(object value)=>BenefitsUpdated?.Invoke(value);
        public void NewDay()=>NewDayEntered?.Invoke(null);
        public void UpdateCount(int count){Remain=count;OnUpdateDailyDungeonRemainCount?.Invoke(count);}
    }
    sealed class Muted:IProfessionSoundHost{public uint PostEvent(uint id,GameObject emitter)=>0;}
    static T Field<T>(object owner,string name)=>(T)owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner);
    DailyDungeonCostMoneyContent Create(Transform parent,Host host,bool privateMap=false)
    {
        var staging=new GameObject("Inactive native claim services");staging.SetActive(false);
        var template=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonCostMoneyContent");Require(template,"current native claim subtree exists");
        var root=Object.Instantiate(template,staging.transform,false);root.SetActive(false);
        var controller=root.GetComponent<DailyDungeonCostMoneyContent>();Require(controller,"current typed controller retains source fields");controller.Host=host;
        foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)){var font=text.GetComponent<TMP_Text>().font;text.Localizer=key=>key.StartsWith("{")?key:texts.GetText(key,LanguageType.zh_CN);text.FontProvider=()=>font;}
        var muted=new Muted();foreach(var sound in root.GetComponentsInChildren<ButtonSound>(true))sound.ClickEvent.InstanceHost=muted;
        root.transform.SetParent(parent,false);((RectTransform)root.transform).anchoredPosition=new Vector2(-540,270);Object.Destroy(staging);
        controller.Init(new DailyDungeonClaimBattleInfo{DungeonBattleId=17},new DailyDungeonClaimResultInfo{Difficulty=privateMap?DailyDungeonDifficulty.PrivateMap:DailyDungeonDifficulty.Normal,CreateTime=new DateTime(2026,1,1,5,0,0)});
        root.SetActive(true);Require(host.Subscribers==3,"subscribe benefit/day/count services once");return controller;
    }
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Unity errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var font=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonCostMoneyContent").GetComponentInChildren<TMP_Text>(true).font;
        var languageType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        var language=(IDisposable)Activator.CreateInstance(languageType,new object[]{font});texts=(ILocalizationTextService)languageType.GetField("languageTexts",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(language);
        LanguageManager.Initialize(texts);
        var camera=new GameObject("Native claim camera").AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=270;camera.transform.position=new Vector3(0,0,-1000);camera.farClipPlane=2000;
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);var target=new RenderTexture(1080,540,24);camera.targetTexture=target;
        var canvas=new GameObject("Original claim context",typeof(RectTransform),typeof(Canvas));((RectTransform)canvas.transform).sizeDelta=new Vector2(1080,540);
        var nativeCanvas=canvas.GetComponent<Canvas>();nativeCanvas.renderMode=RenderMode.WorldSpace;nativeCanvas.worldCamera=camera;
        var host=new Host();var control=Create(canvas.transform,host);yield return null;
        Require(control.FreeStateSwitcher.State==DailyDungeonCostMoneyContent.RewardType.RemainCountReceive&&Field<WorldStateSwitcher<bool>>(control,"mAwardTimesSwitcher").State,"native remaining-count and multi-award states");
        Capture(camera,target,Path.Combine(work,"current-claim-remain.png"));
        control.ClickBtn.onClick.Invoke();var first=host.Dialogs.Single();Require(first.Text.Key.EndsWith("remain_count_tip")&&(int)first.Text.Args[0]==3&&(int)first.Text.Args[1]==3&&(int)first.Hint.Args[0]==4,"source confirmation arguments and capped buy hint");
        host.Remain=1;first.Confirm();first.Confirm();Require(host.Claims==1&&host.LastTimes==1,"recompute count at confirm and suppress concurrent duplicate request");
        host.Complete(9);Require(!control.IsAlreadyGetReward,"failed transaction does not mark received");first.Confirm();Require(host.Claims==2,"failure clears original pending guard");host.Complete(0);
        Require(control.IsAlreadyGetReward&&control.FreeStateSwitcher.State==DailyDungeonCostMoneyContent.RewardType.Received&&!Field<WorldStateSwitcher<bool>>(control,"mAwardTimesSwitcher").State,"success refreshes source received state");
        yield return null;Capture(camera,target,Path.Combine(work,"current-claim-received.png"));
        control.ClickBtn.onClick.Invoke();Require(host.Messages.Last()=="ui_daily_dungeon_end_panel_got_reward_tip"&&host.Dialogs.Count==1,"already-received click preserves original hint and blocks another dialog");
        Object.Destroy(control.gameObject);yield return null;Require(host.Subscribers==0,"destroy unsubscribes source services");
        host=new Host{Remain=0,Buy=1};control=Create(canvas.transform,host);yield return null;control.ClickBtn.onClick.Invoke();Field<Button>(control,"mAddCountBtn").onClick.Invoke();Require(host.BuyDialogs==2,"zero balance and add button open purchase");
        host.Buy=0;host.NewDay();Require(control.FreeStateSwitcher.State==DailyDungeonCostMoneyContent.RewardType.CountLimit,"new-day refresh updates exhausted state");yield return null;Capture(camera,target,Path.Combine(work,"current-claim-limit.png"));host.CanClaim=false;control.ClickBtn.onClick.Invoke();Require(host.Messages.Last()=="ui_daily_dungeon_end_panel_get_reward_count_limit_tip","source eligibility failure hint");
        host.CanClaim=true;host.SameDay=false;host.UpdateCount(3);Require(host.Dialogs.Count==1&&host.Dialogs[0].Text.Key.EndsWith("cost_current_count_tip")&&host.DayChecks==1,"count update auto-confirms using the host reset-day decision");
        host.Maximum=1;host.Benefits(new object());Require(!Field<WorldStateSwitcher<bool>>(control,"mAwardTimesSwitcher").State,"benefit update refreshes batch state");
        host.Ended=false;expectedDiagnostics++;control.ClickBtn.onClick.Invoke();Require(host.Claims==0&&expectedDiagnostics==0,"unfinished result logs and blocks request");
        expectedDiagnostics++;host.Benefits(null);Require(expectedDiagnostics==0,"null benefit payload retains original diagnostic branch");
        host.Ended=true;host.Dialogs[0].Confirm();Require(host.Claims==1,"original confirm callback starts request");
        control.gameObject.SetActive(false);Require(host.Subscribers==0,"disable unsubscribes all services");control.gameObject.SetActive(true);Require(host.Subscribers==3,"reuse resubscribes once");host.Dialogs[0].Confirm();Require(host.Claims==2,"disable resets the original pending flag");host.Complete(0);Object.Destroy(control.gameObject);yield return null;
        host=new Host{Remain=0,Buy=0,CanClaim=false};control=Create(canvas.transform,host,true);yield return null;
        Require(control.FreeStateSwitcher.State==DailyDungeonCostMoneyContent.RewardType.PrivateMap,"native private-map state");Capture(camera,target,Path.Combine(work,"current-claim-private.png"));control.ClickBtn.onClick.Invoke();Require(host.PrivateClaims==1&&!control.IsAlreadyGetReward,"private request bypasses public eligibility and waits for success");host.PrivateSuccess();Require(control.IsAlreadyGetReward&&control.FreeStateSwitcher.State==DailyDungeonCostMoneyContent.RewardType.Received,"private success refreshes received state");
        Object.Destroy(control.gameObject);yield return null;Require(host.Subscribers==0,"private lifecycle releases services");Object.Destroy(canvas);yield return null;
        Require(errors==0,"original native control lifecycle has no unexpected Unity errors");Debug.Log("Current claim control passed: original native fields/states, source service callbacks, confirm-time count, duplicate guard, failure/retry/success, purchase, reset-day delegation, benefit/day/count subscriptions and private route. Local inventory integration remains owned by the result host.");
        Object.Destroy(camera.gameObject);Object.Destroy(target);language.Dispose();
    }
    static void Capture(Camera camera,RenderTexture target,string path)
    {
        Canvas.ForceUpdateCanvases();camera.Render();var previous=RenderTexture.active;RenderTexture.active=target;
        var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
