using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Offline.DungeonSettlementUI;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonClaimSessionRunner:MonoBehaviour,IDailyDungeonClaimWindows
{
    public Action<string> Completed;
    int errors,buys,completions;DailyDungeonSettlementResult last;WorldConfirmDialog dialog;
    Canvas canvas;TMP_FontAsset font;ILocalizationTextService texts;DateTime clock;
    DailyDungeonModule module;OfflineDailyDungeonSettlementModule settlement;
    ProfileSlotCatalog slots;string slot;OfflineMainlineProgressSession profile;OfflineCharacterProgressionService progression;
    readonly List<string> messages=new List<string>();
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType kind){if(kind==LogType.Error||kind==LogType.Exception||kind==LogType.Assert)errors++;}
    static void Require(bool value,string why){if(!value)throw new InvalidOperationException("Current local dungeon claim: "+why);}
    public void SystemMessage(string key)=>messages.Add(key);
    public void BuyCount()=>buys++;
    public void ClaimCompleted(DailyDungeonSettlementResult result){completions++;last=result;}
    sealed class ConfirmView:IDailyDungeonClaimConfirmDialog
    {
        readonly WorldConfirmDialog view;public ConfirmView(WorldConfirmDialog value){view=value;}
        public void Init(DailyDungeonClaimTextArgs args,Action confirmed)=>view.Init(new WorldConfirmTextArgs(args.Key,args.Args),confirmed);
        public void SetHintTextKey(DailyDungeonClaimTextArgs args)=>view.SetHintTextKey(new WorldConfirmTextArgs(args.Key,args.Args));
    }
    sealed class Benefits:IDailyDungeonAwardTimesAdapter
    {
        public int Maximum=3;
        public int GetMaxAwardTimesPerClaim()=>Maximum;
    }
    sealed class Muted:Zjcs.Official.ProfessionUI.IProfessionSoundHost{public uint PostEvent(uint id,GameObject owner)=>0;}
    void BindNative(GameObject root)
    {
        foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)){text.Localizer=key=>key.StartsWith("{")?key:texts.GetText(key,LanguageType.zh_CN);text.FontProvider=()=>font;}
        var nodes=new Zjcs.Official.StoryNodes.StoryNodeRegisterMgr();
        foreach(var registry in root.GetComponentsInChildren<Zjcs.Official.ProfessionUI.StoryNodeRegister>(true))registry.Init(nodes);
        foreach(var sound in root.GetComponentsInChildren<Zjcs.Official.ProfessionUI.ButtonSound>(true))sound.ClickEvent.InstanceHost=new Muted();
        foreach(var sound in root.GetComponentsInChildren<WorldButtonSound>(true))sound.Post=(_,__)=>{};
        foreach(var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true))sound.Post=(_,__)=>{};
    }
    public void Confirm(Action<IDailyDungeonClaimConfirmDialog> configure)
    {
        if(dialog)Object.Destroy(dialog.gameObject);
        var staging=new GameObject("Inactive real confirmation");staging.SetActive(false);
        var root=Instantiate(OfficialPartnerConfirmAssetCatalog.LoadDefault().Prefab,staging.transform,false);root.SetActive(false);BindNative(root);
        dialog=root.GetComponent<WorldConfirmDialog>();configure(new ConfirmView(dialog));dialog.CloseWindow=()=>dialog.PopupWindow.Hide(null);
        root.transform.SetParent(canvas.transform,false);root.SetActive(true);dialog.PopupWindow.Show();Object.Destroy(staging);
    }
    DailyDungeonCostMoneyContent Create(DailyDungeonPendingClaimSave pending,out OfflineDailyDungeonPublicClaimSession session)
    {
        session=new OfflineDailyDungeonPublicClaimSession(()=>module,(id,times)=>settlement.Claim(id,times),pending.id,this,()=>clock);
        var staging=new GameObject("Inactive actual claim session");staging.SetActive(false);
        var root=Instantiate(Resources.Load<GameObject>("Dungeons/UI/DailyDungeonCostMoneyContent"),staging.transform,false);root.SetActive(false);BindNative(root);
        var control=root.GetComponent<DailyDungeonCostMoneyContent>();
        root.AddComponent<OfflineDailyDungeonClaimBinding>().Bind(control,session,new DailyDungeonClaimBattleInfo{DungeonBattleId=pending.run.dungeonId},new DailyDungeonClaimResultInfo{Difficulty=(DailyDungeonDifficulty)pending.run.difficulty,CreateTime=clock});
        root.transform.SetParent(canvas.transform,false);((RectTransform)root.transform).anchoredPosition=new Vector2(-500,200);root.SetActive(true);Object.Destroy(staging);return control;
    }
    void OpenProfile()
    {
        profile=OfflineMainlineProgressSession.OpenCharacter(slots,slot);
        var assets=OfficialCharacterAssetCatalog.LoadDefault();progression=new OfflineCharacterProgressionService(profile,assets.Load());
        progression.AttachEquipmentCatalog(OfficialEquipmentAssetCatalog.LoadDefault().Load());progression.AttachSkillRules(assets.LoadSkillRules());
        module=DailyDungeonModule.Open(slots,slot);settlement=new OfflineDailyDungeonSettlementModule(module,profile,progression,()=>new DateTimeOffset(clock).ToUnixTimeSeconds());
    }
    DailyDungeonPendingClaimSave FinishRoute()
    {
        Require(module.TryBegin(21,0,_=>true,(_,__)=>true,(_,__,___)=>true,module.Catalog.settings.DailyDungeonBuyCostItemId,new DateTimeOffset(clock).ToUnixTimeSeconds(),out string error),"begin actual public route: "+error);
        var visited=new HashSet<int>();
        while(true)
        {
            int id=module.ActiveRun.currentRoomId;Require(visited.Add(id),"official route is acyclic");var room=module.FindRoom(id);
            Require(module.RecordRoomCleared(id,string.Empty),"record actual configured room");
            int next=(room.nextRoomIds??Array.Empty<int>()).FirstOrDefault(value=>value>0&&module.FindRoom(value)!=null);
            if(next==0)break;Require(module.ChooseNextRoom(next),"select configured successor");
        }
        Require(module.CurrentGrade()>0&&module.Finish(module.CurrentGrade()),"finish actual configured route");return module.PendingClaims.Last();
    }
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Unity errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");slots=new ProfileSlotCatalog(Path.Combine(work,"claim-session-profiles-"+Guid.NewGuid().ToString("N")));slot=slots.CreateSlot();clock=DateTime.Now;
        OpenProfile();Require(profile.ApplyCharacterMutation(player=>player.Level=40,"claim-session:setup").IsApplied,"prepare isolated actual profile");
        var pending=FinishRoute();var benefits=new Benefits();module.Options.AwardTimesAdapter=benefits;
        font=Resources.Load<GameObject>("Dungeons/UI/DailyDungeonCostMoneyContent").GetComponentInChildren<TMP_Text>(true).font;
        var type=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);var language=(IDisposable)Activator.CreateInstance(type,new object[]{font});
        texts=(ILocalizationTextService)type.GetField("languageTexts",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(language);LanguageManager.Initialize(texts);
        canvas=new GameObject("Actual local claim canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceOverlay;
        var control=Create(pending,out var host);yield return null;int initial=module.RemainEntries;
        control.ClickBtn.onClick.Invoke();yield return new WaitForSeconds(.7f);Require(dialog&&dialog.ContentText.mTmp.text.Contains(Math.Min(benefits.Maximum,initial).ToString()),"native public confirm uses live benefit cap and actual available pool: "+(dialog?dialog.ContentText.mTmp.text:"no dialog"));
        benefits.Maximum=1;host.Refresh();dialog.ConfirmBtn.onClick.Invoke();yield return new WaitForSeconds(.7f);
        Require(last!=null&&last.Committed&&last.InventoryCommitted&&control.IsAlreadyGetReward&&module.RemainEntries==initial-1,"real native confirm recalculates cap and commits inventory/count once");
        string player=JsonUtility.ToJson(profile.Save.Player);host.Claim(1,_=>{});Require(JsonUtility.ToJson(profile.Save.Player)==player&&module.RemainEntries==initial-1,"duplicate native-host request reads the persisted receipt");
        control.ClickBtn.onClick.Invoke();Require(messages.Last()=="ui_daily_dungeon_end_panel_got_reward_tip","source received guard survives actual commit");Object.Destroy(control.gameObject);yield return null;
        OpenProfile();Require(module.PendingClaims.All(value=>value.id!=pending.id)&&profile.Save.Player.DailyDungeonSettlements.Count==1,"cold reopen preserves inventory receipt and completed claim");
        pending=FinishRoute();module.Options.AwardTimesAdapter=new Benefits();control=Create(pending,out host);yield return null;
        string blocked=slots.GetProgressPath(slot)+".tmp";Directory.CreateDirectory(blocked);
        try{control.ClickBtn.onClick.Invoke();yield return new WaitForSeconds(.7f);dialog.ConfirmBtn.onClick.Invoke();yield return new WaitForSeconds(.7f);Require(!last.Committed&&!control.IsAlreadyGetReward&&module.PendingClaims.Single(value=>value.id==pending.id).awardTimes>0,"real persistence failure retains pending reservation and does not mark received");}
        finally{Directory.Delete(blocked);}
        Object.Destroy(control.gameObject);yield return null;OpenProfile();control=Create(pending,out host);yield return null;
        int reserved=module.PendingClaims.Single(value=>value.id==pending.id).awardTimes;Require(host.GetTodayDailyDungeonMaxTimes()==reserved,"cold retry displays its durable reserved quantity");
        control.ClickBtn.onClick.Invoke();yield return new WaitForSeconds(.7f);dialog.ConfirmBtn.onClick.Invoke();yield return new WaitForSeconds(.7f);Require(last.Committed&&control.IsAlreadyGetReward&&profile.Save.Player.DailyDungeonSettlements.Count==2,"actual cold retry commits the reserved transaction");Object.Destroy(control.gameObject);yield return null;
        pending=FinishRoute();control=Create(pending,out host);yield return null;
        DateTime boundary=OfflineRefreshClock.DayStart(clock).AddDays(1);clock=boundary.AddMinutes(-1);host.Refresh();string before=module.Save.localDate;
        clock=boundary;host.Refresh();Require(module.Save.localDate!=before&&module.Save.usedEntries==0&&module.RemainEntries>=module.Catalog.settings.DailyDungeonDailyFreeCount,"six o'clock refresh updates the real claim pool");
        string state=JsonUtility.ToJson(module.Save);clock=boundary.AddDays(-1);host.Refresh();Require(JsonUtility.ToJson(module.Save)==state,"clock rollback cannot grant another reset");
        Require(!host.IsSameDay(boundary.AddMinutes(-1),boundary)&&host.IsSameDay(boundary,boundary.AddHours(1)),"confirmation day test shares the real six o'clock boundary");
        Object.Destroy(control.gameObject);if(dialog)Object.Destroy(dialog.gameObject);Object.Destroy(canvas.gameObject);yield return null;language.Dispose();Require(errors==0,"actual local claim lifecycle has no Unity errors");
        Debug.Log("Current local claim passed: native control and confirmation, actual saved route and inventory, confirm-time benefits, durable duplicate receipts, failed write/cold retry, reserved quantity, six-hour reset boundary and rollback protection.");
    }
}
