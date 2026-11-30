using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using D=Zjcs.Official.ItemDetailUI;
using P=Zjcs.Official.ProfessionUI;
using W=Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

public sealed class CurrentSkillPropertyPanelRunner:MonoBehaviour
{
    public Action<string> Completed;
    sealed class Services:D.ISkillDetailPropertyBindings,P.IProfessionPropertyBindings
    {
        public Zjcs.Presentation.Home.DailyDungeonUiBindingModule Ui;
        public readonly List<(int skill,int rank,int level,int subRank,int digits)> Calls=new List<(int,int,int,int,int)>();
        public int Count=3,BaseLimitCalls,PetCalls,BlessPopups;public object ExpectedPet;
        public int MainPlayerSubRank=>6;public int PlanesRank=>2;
        public int MaxSkillSlotBaseLevel(int rank){Require(rank==6,"explicit owner rank is passed to the base-level service");BaseLimitCalls++;return 5;}
        public int SkillPanelShowOrder(P.ProfessionPropertyType type)=>type==P.ProfessionPropertyType.Defence?5:10;
        public List<D.SkillDetailViewPropItem> CalcSkillViewProps(int skill,int rank,int level,int subRank,int decimalPlaces=-1)
        {Calls.Add((skill,rank,level,subRank,decimalPlaces));return Values(rank,level,Count);}
        public List<D.SkillDetailViewPropItem> CalcPetSkillViewProps(object pet,int skill,int owner)
        {Require(ReferenceEquals(pet,ExpectedPet) && skill==10000 && owner==6,"pet context is preserved without creating a replacement pet");PetCalls++;return Values(2,3,1);}
        public static List<D.SkillDetailViewPropItem> Values(int rank,int level,int count)
        {
            var result=new List<D.SkillDetailViewPropItem>();var types=new[]{P.ProfessionPropertyType.Attack,P.ProfessionPropertyType.Defence,P.ProfessionPropertyType.Speed};
            for(int i=0;i<count;i++){var type=types[i%types.Length];result.Add(new D.SkillDetailViewPropItem {PropSkillEcentityId=24000+i,PropName="PropType."+type,
                PropValue=new P.ProfessionPropertyConfig.PropItemValue {PropValue=new P.ProfessionPropertyLanguage.PropValue(type,rank*100+level*10+(int)type)}});}
            return result;
        }
        public Zjcs.Official.World.NativeLabelUI.Framework.LanguageType Language=>Zjcs.Official.World.NativeLabelUI.Framework.LanguageType.zh_CN;
        public P.IProfessionImageResourceLoader Resources=>throw new InvalidOperationException("The original selected native property rows have no icon resource request.");
        public P.ProfessionPropertyDefinition GetProperty(P.ProfessionPropertyType type)=>new P.ProfessionPropertyDefinition {Unit=string.Empty,SmallIcon=string.Empty};
        public string GetEntryIcon(int id)=>throw new InvalidOperationException("No entry-button substitution is part of this native row fixture.");
        public string Text(string key,params object[] args)
        {var method=Ui.GetType().GetMethod("LocalizedText",BindingFlags.Instance|BindingFlags.NonPublic);var text=key.StartsWith("{")?key:(string)method.Invoke(Ui,new object[]{key,Array.Empty<object>()});return args.Length==0?text:string.Format(CultureInfo.CurrentCulture,text,args);}
        public string TextFormatted(string key,params object[] args)=>Text(key,args);
        public object DecimalNumber(long value,int places)=>value.ToString(CultureInfo.InvariantCulture);
        public void PopupEntryDetail(P.IWindowOperator owner,string sprite,P.ProfessionItemText name,P.ProfessionItemText description,bool controlXPos)
            =>throw new InvalidOperationException("The selected native property rows have no entry button.");
        public void PopupBless(P.IWindowOperator owner,int rank,string description,bool effect,string unEffect,string unSeason)
        {Require(rank==2 && effect && !string.IsNullOrEmpty(description),"native blessing popup parameters");BlessPopups++;}
    }
    int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current native property panel: "+reason);}
    static T Field<T>(object owner,string name)=>(T)owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner);
    IEnumerator Start(){var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}Completed?.Invoke(errors==0?null:"Unity errors: "+errors);}
    IEnumerator Check()
    {
        var camera=new GameObject("Current native property camera").AddComponent<Camera>();camera.orthographic=true;camera.transform.position=new Vector3(0,0,-10);
        var canvas=new GameObject("Current native property canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceOverlay;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,2340);
        var staging=new GameObject("Inactive property service injection",typeof(RectTransform));staging.SetActive(false);staging.transform.SetParent(canvas.transform,false);
        var ui=new Zjcs.Presentation.Home.DailyDungeonUiBindingModule(Resources.Load<TMPro.TMP_FontAsset>("Combat/FZY4K-Dynamic"));var services=new Services{Ui=ui};
        var previous=P.ProfessionPropertyBindings.Current;P.ProfessionPropertyBindings.Current=services;
        var root=Object.Instantiate(Resources.Load<GameObject>("SkillDetail/UI/SkillPanelPropPanel"),staging.transform,false);root.SetActive(false);ui.BindNativeServices(root);
        foreach(var row in root.GetComponentsInChildren<P.ProfessionPlayerPropItem>(true))row.Configure(services);
        foreach(var button in root.GetComponentsInChildren<P.ProfessionBlessPropBtn>(true))button.Configure(services);
        var view=root.GetComponent<D.SkillPanelPropPanel>();view.PropertyBindings=services;root.transform.SetParent(canvas.transform,false);root.SetActive(true);
        Require(view.mSkillPropItems.Count==5 && view.mUpgradeEffectAgent.GetPropItemCount()==5,"all five original property rows belong to the shared effect agent");
        view.Init(10000,2,3,true,0);yield return null;
        Require(services.Calls.Count==2 && services.Calls.All(call=>call.subRank==1 && call.digits==-1) && services.BaseLimitCalls==0,"None owner falls back to Norank only for calculation");
        var rows=view.mSkillPropItems.Where(row=>row.gameObject.activeSelf).ToArray();Require(rows.Length==3,"unused native rows are hidden");
        var order=new[]{P.ProfessionPropertyType.Speed,P.ProfessionPropertyType.Attack,P.ProfessionPropertyType.Defence};
        for(int i=0;i<rows.Length;i++)
        {var value=(P.ProfessionPropertyConfig.PropItemValue)Field<P.ProfessionPropertyLanguage.IColorfulPropStr>(rows[i],"mPropFromValue");Require(value.PropValue.PropType==order[i],"source sort uses show order then descending property id");Require(rows[i].myPropValueText.Text==(230+(int)order[i]).ToString(),"actual native current value text");}
        // Size only the detached validation viewport from its original active
        // layout's preferred dimensions. The serialized production subtree stays intact.
        var rect=root.GetComponent<RectTransform>();LayoutRebuilder.ForceRebuildLayoutImmediate(rect);
        rect.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal,Mathf.Max(LayoutUtility.GetMinWidth(rect),LayoutUtility.GetPreferredWidth(rect)));
        rect.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical,LayoutUtility.GetPreferredHeight(rect));rect.localPosition=Vector3.zero;Canvas.ForceUpdateCanvases();
        Require(rect.rect.width>0 && rect.rect.height>0,"native property text has nonzero intrinsic layout bounds");
        yield return new WaitForEndOfFrame();var pixels=ScreenCapture.CaptureScreenshotAsTexture();File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"current-skill-property-panel.png"),pixels.EncodeToPNG());Object.Destroy(pixels);
        services.Calls.Clear();view.InitByRankUp(10000,2,3,3,true);yield return null;
        Require(services.Calls.Count==2 && services.Calls[0].rank==2 && services.Calls[1].rank==3 && services.Calls.All(call=>call.digits==4 && call.subRank==6),"rank preview preserves both ranks, current owner and native decimal precision");
        var preview=(P.ProfessionPropertyConfig.PropItemValue)Field<P.ProfessionPropertyLanguage.IColorfulPropStr>(view.mSkillPropItems[0],"mPropToValue");Require(preview.PropValue.PropVal==334,"shared native property row receives the preview value");
        services.Calls.Clear();view.InitByLevelUp(10000,2,3,4,true);yield return null;
        Require(services.Calls.Count==2 && services.Calls[0].level==3 && services.Calls[1].level==4 && services.Calls.All(call=>call.digits==4),"level preview preserves current/next levels");
        int customCalls=0;view.SetCalcFunc((id,rank,level,subRank)=>{customCalls++;Require(id==10000 && rank==2 && subRank==6,"custom blessing calculation context");return Services.Values(rank,level,3);});
        view.Init(10000,2,8,true,6);yield return null;Require(customCalls==2,"custom calculator is used for base/blessing comparison");
        var blessing=Field<P.ProfessionBlessPropBtn>(view.mSkillPropItems[0],"mBlessPropBtn");Field<Button>(blessing,"mOpenBtn").onClick.Invoke();Require(services.BlessPopups==1,"actual native blessing button dispatches once");
        int callbacks=0;view.PlayEffect(()=>callbacks++);yield return new WaitForSeconds(1);Require(callbacks==1,"shared original effect sequence completes once");
        services.Count=1;view.Init(10000,2,3,true,0);yield return null;Require(view.mSkillPropItems.Count(row=>row.gameObject.activeSelf)==1,"reinitialization hides previously used property rows");
        services.ExpectedPet=new object();view.InitFromPetSkill(10000,services.ExpectedPet,6,true);Require(services.PetCalls==2,"pet property boundary receives both original calculation calls");
        root.SetActive(false);root.SetActive(true);yield return null;Require(view.mSkillPropItems.Count(row=>row.gameObject.activeSelf)==1,"reopen retains current native row visibility");
        root.SetActive(false);Object.Destroy(root);yield return null;P.ProfessionPropertyBindings.Current=previous;ui.Dispose();Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);yield return null;
        Require(errors==0,"current native property panel activation, preview, effects and disposal have no Unity errors");
        Debug.Log("CURRENT_SKILL_PROPERTY_PANEL_PASSED complete native property subtree, shared rows/blessing/effects, source sort and hide order, current/rank/level preview parameters, owner fallback, custom blessing comparison and popup dispatch. Calculations and pet data are scoped probes; actual current numeric data/formulas and the full popup remain unverified.");
    }
}
