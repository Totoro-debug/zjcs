using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.Cooking;
using Zjcs.Official.CookingUI;
using Zjcs.Official.CookingDetailUI;
using Zjcs.Official.ItemDetailUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.CookingUI;
using Zjcs.Offline.Cooking;
using Object = UnityEngine.Object;

public static class CookingDetailControlsValidation
{
    static int checks;
    static void Require(bool value, string message) { checks++; if (!value) throw new InvalidOperationException(message); }
    static FieldInfo Field(Type type, string name) => type.GetField(name, BindingFlags.Instance | BindingFlags.NonPublic);
    static T Get<T>(object value, string name) => (T)Field(value.GetType(), name).GetValue(value);
    static void Call(object value, string method) => value.GetType().GetMethod(method, BindingFlags.Instance | BindingFlags.NonPublic).Invoke(value, null);
    sealed class Recipe : ICookingViewRecipe
    {
        public bool Limited;
        public int Id => 1; public long Count => 1; public int Type => 0;
        public IReadOnlyDictionary<int,long> Materials => throw new NotSupportedException();
        public bool IsLimit(ICookingViewPlayer player) => Limited;
        public long CalcCanMakeCount(ICookingViewPlayer player) => throw new NotSupportedException();
        public bool CanMake(ICookingViewPlayer player) => throw new NotSupportedException();
        public float RecoveryPercent(ICookingViewPlayer player) => throw new NotSupportedException();
    }
    sealed class Catalog : ICookingViewCatalog
    {
        public readonly Recipe Recipe = new Recipe();
        public IReadOnlyDictionary<int,int> Formula2CookingLookup => throw new NotSupportedException();
        public ICookingViewRecipe Get(int id) => Recipe;
        public bool TryGet(int id,out ICookingViewRecipe value) { value=Recipe; return true; }
        public void GetUnlockedCooking(ICookingViewPlayer p,ref List<ICookingViewRecipe> r) => throw new NotSupportedException();
        public int GetBestUnlockedRecoveryCookingId(ICookingViewPlayer p) => throw new NotSupportedException();
    }
    // Explicit probes for controller branches only; no production transaction is replaced.
    sealed class Services : ICookingDetailServices
    {
        public readonly Catalog Data = new Catalog();
        public bool Auction, Split, TradeLimit, InteractionLimit;
        public readonly List<string> Calls = new List<string>();
        public ICookingViewPlayer Player => null;
        public bool PlayerAvailable => true;
        public event Action<CookingDetailPlayerData> CookingDataUpdated { add { throw new NotSupportedException(); } remove { throw new NotSupportedException(); } }
        public ICookingViewCatalog Catalog => Data;
        public ICookingDescriptionServices Descriptions => throw new NotSupportedException();
        public IProfessionMaterialServices Icons => throw new NotSupportedException();
        public IProfessionRuleTipData RuleTips => throw new NotSupportedException();
        public CookingDetailRecipe GetRecipe(int id) => throw new NotSupportedException();
        public bool TryGetCookingData(int id,out CookingDetailPlayerData data) => throw new NotSupportedException();
        public bool TryGetTierInRange(int id,long count,out CookingEffectTier tier) => throw new NotSupportedException();
        public bool TryGetTiers(int id,out IReadOnlyList<CookingEffectTier> tiers) => throw new NotSupportedException();
        public void CalculateCookingPropValue(int id,long count,ref Dictionary<ProfessionPropertyType,long> v) => throw new NotSupportedException();
        public int DisplayRemainTimes(int id) => throw new NotSupportedException();
        public string VisibleScopesName(int id) => throw new NotSupportedException();
        public void SetFunctionDescription(WorldMultiLanguageText t,int id,string s) => throw new NotSupportedException();
        public string Text(string key) => throw new NotSupportedException();
        public string Format(string key,params object[] args) => throw new NotSupportedException();
        public object Compact(long v) => throw new NotSupportedException();
        public string PercentText(float v) => throw new NotSupportedException();
        public string PercentText(int v) => v + "-percent-probe";
        public string PropertyNameKey(int p) => throw new NotSupportedException();
        public string PropertyValue(int p,long v,Color? c) => throw new NotSupportedException();
        public string EffectTitleKey(CookingEffectType t) => throw new NotSupportedException();
        public string ScopeNameKey(int s) => throw new NotSupportedException();
        public int CookingBuffCommonEntryId => throw new NotSupportedException();
        public int ScopeEntryId(int s) => throw new NotSupportedException();
        public Color Red => throw new NotSupportedException();
        public void ValidateEntry(int id) => throw new NotSupportedException();
        public void PopupEntry(int id) => throw new NotSupportedException();
        public void PopupFullEffect(IWindowOperator owner,int id) => throw new NotSupportedException();
        public bool CanSplit(int id) { Calls.Add("split-query:"+id); return Split; }
        public bool IsAuctionable(int id) { Calls.Add("auction-query:"+id); return Auction; }
        public bool TradeLimited { get { Calls.Add("trade-limit"); return TradeLimit; } }
        public bool TradingInteractionLimited { get { Calls.Add("interaction-limit"); return InteractionLimit; } }
        public string TradeLimitText => "official-limit-probe";
        public void Broadcast(string text) => Calls.Add("broadcast:"+text);
        public void PopupAuctionSell() => Calls.Add("sell");
        public void PopupSplit(IProfessionItemData item,Action done) { Calls.Add("split"); done(); }
        public void Close(GameObject root) => Calls.Add("close");
    }
    public static void Run()
    {
        try {
            var work=Environment.GetEnvironmentVariable("ZJCS_COOKING_DETAIL_OUTPUT");
            var project=Environment.GetEnvironmentVariable("ZJCS_COOKING_DETAIL_PROJECT");
            Require(!string.IsNullOrEmpty(work) && Path.GetFullPath(Application.dataPath)==Path.Combine(Path.GetFullPath(project),"Assets"),"Use the isolated cooking detail project.");
            const string folder="Assets/Game/Resources/Cooking/NativeDetail";
            var assets=OfflineCookingDetailAssets.LoadDefault();
            Require(assets.Words.Count>20,"Original detail Chinese language closure imports.");
            foreach(var path in AssetDatabase.FindAssets("t:Prefab",new[]{folder}).Select(AssetDatabase.GUIDToAssetPath)) {
                var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(path);
                foreach(var node in prefab.GetComponentsInChildren<Transform>(true))
                    Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(node.gameObject)==0,"Missing original detail component: "+path+"/"+node.name);
                foreach(var component in prefab.GetComponentsInChildren<MonoBehaviour>(true)) {
                    var property=new SerializedObject(component).GetIterator();
                    while(property.Next(true)) {
                        if(property.propertyType==SerializedPropertyType.ManagedReference && !string.IsNullOrEmpty(property.managedReferenceFullTypename))
                            Require(property.managedReferenceValue!=null,"Original managed state config imports: "+path+"/"+property.propertyPath);
                        if(property.propertyType==SerializedPropertyType.ObjectReference)
                            Require(property.objectReferenceValue || property.objectReferenceInstanceIDValue==0,"Broken original detail reference: "+path+"/"+property.propertyPath);
                    }
                }
            }
            Require(assets.Cooking.GetComponent<CookingUseDetailDialog>(),"Original cooking-use window imports.");
            var staging=new GameObject("Inactive detail validation"); staging.SetActive(false);
            var root=Object.Instantiate(assets.Formula,staging.transform,false);
            var formula=root.GetComponent<CookingFormulaUseDetailDialog>();
            Require(formula && formula.ItemDetailDialog && formula.UseItemContent,"Original formula-use controller dependencies bind.");
            Require(Get<UnityEngine.UI.Button>(formula,"mTradingPostBtn") && Get<UnityEngine.UI.Button>(formula,"mDecomposeBtn"),"Both original formula action buttons bind.");
            var service=new Services(); formula.Configure(service);
            var info=OfflineCookingAssets.LoadDefault().Item(OfficialCookingCatalog.LoadDefault().Data.recipes.First(r=>r.formulaItemId>0).formulaItemId);
            Field(typeof(ItemDetailDialog),"definition").SetValue(formula.ItemDetailDialog,new ItemDetailDefinition{Info=info});
            var states=new HashSet<CookingFormulaUseDetailDialog.CookingFormulaUseStateType>();
            for(int mask=0;mask<8;mask++) {
                service.Data.Recipe.Limited=(mask&1)==0; service.Auction=(mask&2)!=0; service.Split=(mask&4)!=0; service.Calls.Clear();
                Call(formula,"RefreshState");
                var state=Get<WorldStateSwitcher<CookingFormulaUseDetailDialog.CookingFormulaUseStateType>>(formula,"mUseStateSwitcher").State;
                int expected=service.Data.Recipe.Limited?(service.Auction?1:0):service.Split?(service.Auction?5:4):(service.Auction?3:2);
                Require((int)state==expected,"Original formula unlock/auction/split state: "+mask);
                Require(service.Calls.SequenceEqual(new[]{"auction-query:"+info.ClassId,"split-query:"+info.ClassId}),"Original formula eligibility query order.");
                states.Add(state);
            }
            Require(states.Count==6,"Every original formula state is covered.");
            for(int mask=0;mask<4;mask++) {
                service.TradeLimit=(mask&1)!=0;service.InteractionLimit=(mask&2)!=0;service.Calls.Clear();Call(formula,"OnTradingPostClick");
                var expected=new List<string>{"trade-limit"};if(!service.TradeLimit)expected.Add("interaction-limit");
                expected.Add(mask!=0?"broadcast:official-limit-probe":"sell");
                Require(service.Calls.SequenceEqual(expected),"Original trade gate short circuit and feedback: "+mask);
            }
            service.Calls.Clear();Call(formula,"OnDecomposeClick");
            Require(service.Calls.SequenceEqual(new[]{"split","close"}),"Split callback closes the originating detail in order.");
            foreach(var content in root.GetComponentsInChildren<CookingEffectInfoContentUI>(true)) {
                var config=Get<MonoDictionary<CookingEffectType,CookingEffectInfoUIBase>>(content,"mEffectItemConfig");
                foreach(CookingEffectType kind in Enum.GetValues(typeof(CookingEffectType)))
                    Require(config.TryGetValue(kind,out var effect) && effect && effect.EffectType==kind,"Original effect pool points to its actual typed external prefab: "+kind);
            }
            var full=Object.Instantiate(assets.Efficiency,staging.transform,false).GetComponent<CookingPropEffectFullDialog>();
            var template=Get<CookingPropEffectFullItem>(full,"mFullInfoItem");
            Require(template && Get<RuleDialog>(full,"mRuleDialog"),"Original efficiency list and shared rule dialog bind.");
            foreach(var text in template.GetComponentsInChildren<WorldMultiLanguageText>(true)) text.Localizer=key=>assets.Words[key];
            template.Configure(service);
            foreach(var tier in new[]{new CookingEffectTier{StartCount=1,EndCount=10,Efficiency=10000},new CookingEffectTier{StartCount=11,EndCount=0,Efficiency=5000}}) {
                template.Init(tier); Call(template,"Refresh");
                var range=Get<WorldMultiLanguageText>(template,"mRangeTxt");
                string key=tier.HasEnd?"ui_cooking_prop_effect_range1":"ui_cooking_prop_effect_range2";
                string expected=tier.HasEnd?string.Format(assets.Words[key],tier.StartCount,tier.EndCount):string.Format(assets.Words[key],tier.StartCount);
                Require(range.Text==expected,"Original finite/open efficiency range Chinese formatting.");
                Require(Get<WorldMultiLanguageText>(template,"mEfficiencyTxt").Text==service.PercentText(tier.Efficiency),"Efficiency forwards the unchanged configured value to its shared formatter.");
                foreach(CookingPropEffectFullItem.DisplayType state in Enum.GetValues(typeof(CookingPropEffectFullItem.DisplayType))) {
                    template.SetDisplayType(state);
                    Require(Get<WorldStateSwitcher<CookingPropEffectFullItem.DisplayType>>(template,"mStateSwitcher").State==state,"Original efficiency highlight/stripe state applies.");
                }
            }
            Object.DestroyImmediate(staging);
            File.WriteAllText(Path.Combine(work,"result.json"),"{\"success\":true,\"checks\":"+checks+"}");
            Debug.Log("COOKING_DETAIL_CONTROLS_PASSED: "+checks);EditorApplication.Exit(0);
        } catch(Exception error) { Debug.LogException(error);EditorApplication.Exit(1); }
    }
}
