using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using N = Zjcs.Official.NpcAdventureUI;
using P = Zjcs.Official.ProfessionUI;

public static class CurrentNpcSelectionRulesValidation
{
    sealed class Info : P.IProfessionItemInfo
    {
        public int ClassId { get; set; }
        public string Icon => "";
        public string IconEffect => "";
        public P.Quality Quality => default;
        public bool CanOverlap => false;
        public object GetFakeIcon() => throw new InvalidOperationException();
    }
    sealed class Item : P.IProfessionItemData
    {
        public int Id => Info.ClassId;
        public long Count => 1;
        public P.IProfessionItemInfo Info { get; set; }
        public P.Quality GetQuality() => Info.Quality;
        public bool CanExpire() => false;
    }
    sealed class Player : N.INpcSelectionSkillPlayer
    {
        public N.Profession Profession => N.Profession.Zhanshi;
        public event Action<N.Profession,N.Profession> OnProfessionChange;
        public event Action<int,N.ItemType,int,ulong,ulong> OnSkillUpdate;
        public event Action<N.Profession> OnProfessionPromote;
        public event Action<int,N.ItemType,int,int> OnSkillExchange;
        public event Action<N.EquipPos,ulong,ulong> OnEquipUpdate;
        public readonly Dictionary<int, Dictionary<N.ItemType,Dictionary<int,P.IProfessionItemData>>> Plans =
            new Dictionary<int, Dictionary<N.ItemType,Dictionary<int,P.IProfessionItemData>>>();
        public readonly HashSet<int> Allowed = new HashSet<int>();
        public int Checks, Reads;
        public int Subscribers => (OnProfessionChange?.GetInvocationList().Length??0)
            +(OnSkillUpdate?.GetInvocationList().Length??0)+(OnProfessionPromote?.GetInvocationList().Length??0)
            +(OnSkillExchange?.GetInvocationList().Length??0)+(OnEquipUpdate?.GetInvocationList().Length??0);
        public P.IProfessionItemData GetItem(ulong index) => Make((int)index);
        public Dictionary<N.ItemType,Dictionary<int,P.IProfessionItemData>> GetEquipSkills(int plan) => Plans[plan];
        public void GetSkillItems(int plan,List<P.IProfessionItemData> result)
        { Reads++; result.Clear(); result.AddRange(Plans[plan].Values.SelectMany(slots=>slots.Values).Where(item=>item!=null)); }
        public bool IsSkillAvailableForCurProfession(int id) { Checks++; return Allowed.Contains(id); }
        public void Skill(N.ItemType type,int slot,ulong to) => OnSkillUpdate?.Invoke(0,type,slot,0,to);
        public void Exchange(int plan,N.ItemType kind,int from,int to) => OnSkillExchange?.Invoke(plan,kind,from,to);
        public void ProfessionChanged() => OnProfessionChange?.Invoke(Profession,Profession);
        public void Promoted() => OnProfessionPromote?.Invoke(Profession);
        public void Equipment(N.EquipPos pos) => OnEquipUpdate?.Invoke(pos,0,1);
    }
    sealed class Tips : P.IProfessionTipDotSystem
    {
        public bool Visible=true;
        public bool IsShowTipDot => Visible;
        public bool TempLimitShowTip => false;
        public Action OnTipDotShowChanged { get; set; }
        public P.SafeAction OnTipDotSystemInited { get; set; } = new P.SafeAction();
        public P.SafeAction OnTipDotSystemPreClear { get; set; } = new P.SafeAction();
        public P.TipDotGraphType? GetGraphType(string name) => null;
    }
    sealed class Services : N.INpcSelectionSkillBindings
    {
        public readonly Player Local=new Player();
        public readonly Tips Tip=new Tips();
        public N.INpcSelectionSkillPlayer Player => Local;
        public bool ManagerAvailable => false;
        public P.SafeAction OnPlayerUpdate { get; } = new P.SafeAction();
        public P.IProfessionTipDotSystem TipDots => Tip;
        public int SkillPlanMaxCount => 3;
        public int ExplicitChecks;
        public bool IsSkillAvailableForProfession(int id,N.Profession profession)
        { ExplicitChecks++; return profession==N.Profession.Fashi && id==202; }
    }
    sealed class Brief : N.PlayerBriefInfo
    {
        public int NpcClassId { get; set; }
        public P.IProfessionItemData GetActiveSkillItem(int slot,int plan) => throw new InvalidOperationException();
        public P.IProfessionItemData GetPassiveSkillItem(int slot,int plan) => throw new InvalidOperationException();
    }
    sealed class Selection : N.INpcAdventureSelectionBindings
    {
        public int MaximumPlayers => 3;
        public int DefaultSkillPlanOfInfoPanel => 0;
        public bool CanPinNpc => false;
        public P.ItemIcon Unused;
        public N.IItemIconManager ItemIcons => throw new InvalidOperationException();
        public readonly List<string> Order=new List<string>();
        public bool Save=true;
        public int[] Saved;
        public int SlotsCount(N.ItemType kind) => throw new InvalidOperationException();
        public N.NpcInfo NpcInfo(int id) => throw new InvalidOperationException();
        public N.OwnedSelectionNpc OwnedNpc(int id) => throw new InvalidOperationException();
        public string ProfessionIconGuid(int profession) => throw new InvalidOperationException();
        public N.INpcSelectionSpriteLease LoadSprite(string path) => throw new InvalidOperationException();
        public N.INpcSelectionSpriteLease LoadSpriteByGuid(string guid) => throw new InvalidOperationException();
        public void BindWidgets(GameObject root)
        {
            foreach(var text in root.GetComponentsInChildren<Zjcs.Official.WorldUI.WorldMultiLanguageText>(true))
                text.Localizer=key=>key;
        }
        public void SystemMessage(string key) => throw new InvalidOperationException();
        public void CommitAssistSelection(IReadOnlyList<int> ids,Action success)
        { Order.Add("save");Saved=ids.ToArray();if(Save)success(); }
        public void Close(GameObject root) => Order.Add("close");
    }
    static Item Make(int id) => new Item { Info=new Info { ClassId=id } };
    static void Require(bool value,string reason)
    { if(!value) throw new InvalidOperationException("Current NPC selector rule: "+reason); }
    static object Call(object owner,string name,params object[] args)
        => owner.GetType().GetMethod(name,BindingFlags.Instance|BindingFlags.NonPublic).Invoke(owner,args);
    [Serializable] sealed class Result { public bool passed; public string error; }
    public static void Run()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        GameObject root=null;
        try
        {
            // Native fields are checked on the imported current prefab. This fixture
            // exercises controller services; it does not certify a production icon provider.
            var item=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/NpcAdventureSelectNpcItem.prefab");
            Require(item && item.GetComponent<N.NpcAdventureSelectNpcItem>() && item.GetComponent<N.SkillGrid>() && item.GetComponent<N.StoryTarget>(),"all native item controllers retained");
            Require(item.GetComponentsInChildren<N.SkillPanelMismatchRedDotItem>(true).Length==8,"eight current native slot mismatch controls retained");
            var dialog=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Game/Resources/Dungeons/UI/NpcAdventureSelectNpcDialog.prefab");
            Require(dialog && dialog.GetComponent<N.NpcAdventureSelectNpcDialog>(),"native selector root controller retained");
            var scroll=dialog.GetComponentInChildren<UnityEngine.UI.LoopVerticalScrollRect>(true);
            Require(scroll && scroll.DefaultPrefabSource.Prefab==item,"current scroll points to the current full item prefab");
            var inactive=new GameObject("Inactive native selector rule context");inactive.SetActive(false);
            var selector=UnityEngine.Object.Instantiate(dialog,inactive.transform,false).GetComponent<N.NpcAdventureSelectNpcDialog>();
            var selection=new Selection();selector.Bind(selection);
            var counter=(Zjcs.Official.WorldUI.WorldMultiLanguageText)typeof(N.NpcAdventureSelectNpcDialog)
                .GetField("mNpcCountText",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(selector);
            counter.SetKey("{0}/{1}",0,3);
            selector.Init(new List<int>{101,102,103},new List<N.PlayerBriefInfo>{new Brief{NpcClassId=101},new Brief{NpcClassId=102},new Brief{NpcClassId=103},new Brief{NpcClassId=104}},
                ids=>selection.Order.Add("confirmed"));
            var limit=((bool,int))Call(selector,"SelectNpcCallBack",104);
            Require(!limit.Item1 && limit.Item2==-1,"native selection refuses a fourth companion");
            var removed=((bool,int))Call(selector,"SelectNpcCallBack",102);
            Require(removed.Item1 && removed.Item2==-1 && counter.Text=="2/3","native deselection updates the count");
            var added=((bool,int))Call(selector,"SelectNpcCallBack",104);
            Require(added.Item1 && added.Item2==2 && counter.Text=="3/3","new selection appends at the retained order");
            selection.Save=false;Call(selector,"OnClickConfirmBtn");
            Require(selection.Order.SequenceEqual(new[]{"save"}),"failed local commit cannot confirm or close");
            selection.Order.Clear();selection.Save=true;Call(selector,"OnClickConfirmBtn");
            Require(selection.Saved.SequenceEqual(new[]{101,103,104}) && selection.Order.SequenceEqual(new[]{"save","confirmed","close"}),"successful commit preserves native selection order and callback-before-close");
            selection.Order.Clear();Call(selector,"OnClickCancelBtn");
            Require(selection.Order.SequenceEqual(new[]{"close"}),"cancel closes without a commit");
            UnityEngine.Object.DestroyImmediate(inactive);
            root=new GameObject("NPC mismatch rule fixture");root.SetActive(false);
            var dot=root.AddComponent<N.SkillPanelMismatchRedDotItem>();
            var services=new Services();dot.SkillBindings=services;
            var indicator=new GameObject("Native indicator target");indicator.transform.SetParent(root.transform,false);dot.myRedDotObj=indicator;
            for(int i=0;i<3;i++)services.Local.Plans[i]=new Dictionary<N.ItemType,Dictionary<int,P.IProfessionItemData>> {
                [N.ItemType.ActiveSkill]=new Dictionary<int,P.IProfessionItemData>{[0]=Make(101+i)},
                [N.ItemType.PassiveSkill]=new Dictionary<int,P.IProfessionItemData>{[0]=null}
            };
            dot.Refresh();Require(dot.IsMeet==false,"unset skill remains clear");
            dot.SetSkillId(101);Require(dot.IsMeet==true,"unavailable current profession skill sets mismatch");
            services.Local.Allowed.Add(101);dot.Refresh();Require(dot.IsMeet==false,"available current profession skill clears mismatch");
            dot.SetSkillId(202,N.Profession.Fashi);Require(dot.IsMeet==false && services.ExplicitChecks>0,"explicit target profession uses its own availability");
            dot.SetSkillId(101,N.Profession.Fashi);Require(dot.IsMeet==true,"explicit profession mismatch is retained");
            dot.ClearSkillId();Require(!dot.ShowRedDot(),"clear skill removes explicit target and mismatch");
            dot.AllEquippedSkills=true;dot.ConsiderPlan=false;
            services.Local.Allowed.UnionWith(new[]{101,102,103});services.Local.Reads=0;
            Require(!dot.ShowRedDot() && services.Local.Reads==3,"all configured plans are scanned");
            services.Local.Allowed.Remove(102);Require(dot.ShowRedDot(),"one unavailable equipped skill causes mismatch");
            dot.SetPlan(2);services.Local.Reads=0;Require(!dot.ShowRedDot() && services.Local.Reads==1,"plan filter excludes other plans");
            dot.AllEquippedSkills=false;dot.SetSkillSlot(1,N.ItemType.ActiveSkill,0);Require(dot.IsMeet==true,"slot resolves actual item id");
            Call(dot,"OnEnableAndInited");Require(services.Local.Subscribers==5 && services.Tip.OnTipDotShowChanged?.GetInvocationList().Length==1,"all five original events and visibility are subscribed");
            services.Local.Skill(N.ItemType.ActiveSkill,0,101);Require(dot.IsMeet==false,"matching skill update replaces the tracked item");
            services.Local.Skill(N.ItemType.ActiveSkill,0,0);Require(dot.IsMeet==false,"cleared equipped slot remains clear");
            services.Local.Plans[1][N.ItemType.ActiveSkill][0]=Make(102);
            services.Local.Exchange(1,N.ItemType.ActiveSkill,0,1);Require(dot.IsMeet==true,"exchange resolves the tracked slot in its configured plan");
            int checks=services.Local.Checks;services.Local.Equipment(N.EquipPos.Helmet);Require(services.Local.Checks==checks,"unrelated equipment does not refresh");
            services.Local.Equipment(N.EquipPos.Weapon);Require(services.Local.Checks>checks,"weapon change refreshes availability");
            checks=services.Local.Checks;services.Local.ProfessionChanged();services.Local.Promoted();Require(services.Local.Checks==checks+2,"profession change and promotion refresh");
            services.Tip.Visible=false;services.Tip.OnTipDotShowChanged();Require(!indicator.activeSelf,"global visibility hides the indicator");
            services.Tip.Visible=true;services.Tip.OnTipDotShowChanged();Require(indicator.activeSelf,"visibility restores a matching mismatch");
            Call(dot,"OnDisableAndInited");Require(services.Local.Subscribers==0 && services.Tip.OnTipDotShowChanged==null,"all event subscriptions released");
            checks=services.Local.Checks;services.Local.ProfessionChanged();services.Local.Skill(N.ItemType.ActiveSkill,0,101);Require(services.Local.Checks==checks,"disabled event handlers are detached");
            Call(dot,"OnEnableAndInited");Require(services.Local.Subscribers==5,"re-enable adds exactly one listener per event");
            Call(dot,"OnDisableAndInited");
            File.WriteAllText(Path.Combine(work,"current-npc-selection-rules-result.json"),JsonUtility.ToJson(new Result{passed=true},true));
            Debug.Log("CURRENT_NPC_SELECTION_RULES_PASSED original current mismatch branches, plans, slots, five events, visibility, release and full native selector serialization.");
            UnityEngine.Object.DestroyImmediate(root);EditorApplication.Exit(0);
        }
        catch(Exception error)
        {
            File.WriteAllText(Path.Combine(work,"current-npc-selection-rules-result.json"),JsonUtility.ToJson(new Result{passed=false,error=error.ToString()},true));
            Debug.LogException(error);EditorApplication.Exit(1);
        }
    }
}
