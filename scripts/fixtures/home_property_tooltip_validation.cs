using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.PropertyTooltipUI;
using Zjcs.Offline.State;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.HomeMainUiControls;
using Zjcs.Official.HomePlayerPanelUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.PropertyTooltipUI;
using Zjcs.Official.TreasureDetailUI;
using Zjcs.Official.TreasureProperties;
using Zjcs.Official.WorldUI;

public static partial class TreasureDetailNativeValidation
{
    sealed class TooltipPointer : IHomePointerSnapshot {
        public bool Down;public Vector2 Point;
        public bool LeftDown=>Down;public Vector2 Position=>Point;
        public int Width=>Screen.width;public int Height=>Screen.height;
    }
    static EntryDetailDialog[] EntryTips()=>UnityEngine.Object.FindObjectsOfType<EntryDetailDialog>();
    static PopTipBlessProp[] BlessTips()=>UnityEngine.Object.FindObjectsOfType<PopTipBlessProp>();
    static IEnumerator CheckPropertyTooltips(ProfileSlotCatalog profiles,string slot,int ordinary)
    {
        if(Environment.GetEnvironmentVariable("ZJCS_PROPERTY_TOOLTIPS_FOCUSED")=="1") {
            home.Hud.ShowTreasure();yield return new WaitForSeconds(1.5f);
            Require(home.GetComponent<OfflineTreasureWindowView>().Window.State==WorldPopupWindow.EState.Show,"Focused verification still uses the actual scene collection owner.");
        } else yield return CheckWorkbench(profiles,slot,ordinary,false);
        int savedStar=home.Profile.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==ordinary).Star;
        var saveFile=System.IO.Path.Combine(profiles.GetSlotDirectory(slot),"city-save.json");
        var saved=System.IO.File.ReadAllBytes(saveFile);
        System.IO.File.WriteAllBytes(System.IO.Path.Combine(Work,"property-before-save.json"),saved);
        var collection=home.GetComponent<OfflineTreasureWindowView>();
        var owner=Field<object>(home.Hud,"nativeTreasure");
        var family=Field<OfflineTreasureWindowGroup>(owner,"family");
        var snapshot=new SnapshotTreasure{ItemId=ordinary,BaseLevel=4,BlessLevel=2,SubRank=(int)Newtonsoft.Json.Linq.JObject.Parse(UnityEngine.Resources.Load<TextAsset>("Treasure/treasure-properties").text)["SubRanks"].First(row=>(int)row["TreasurePropBless"]>0)["SubRank"],InSlot=true,
            TreasureParam=new Zjcs.Official.TreasureCultivation.TreasureState{Active=true,Star=2,HitCount=9},ActivedInSuit=new Dictionary<int,int>()};
        var view=family.OpenDetail(snapshot);yield return Ready(view);yield return new WaitForSeconds(.5f);
        var rows=view.Content.GetComponentsInChildren<ProfessionPlayerPropItem>(true).Where(row=>row.gameObject.activeInHierarchy).ToArray();
        var prop=rows.FirstOrDefault(row=>ProfessionPropertyBindings.Required.GetProperty(Field<ProfessionPropertyType>(row,"mPropType")).EntryId>0);
        Require(prop,"Actual native treasure properties retain original explanation metadata.");
        Require(!prop.PropDetailBtn,"Keep the original treasure row's absent explanation button.");
        var properties=ProfessionPropertyBindings.Required;
        int entry=properties.GetProperty(Field<ProfessionPropertyType>(prop,"mPropType")).EntryId;
        Action openEntry=()=>properties.PopupEntryDetail(prop,properties.GetEntryIcon(entry),
            new ProfessionItemText{Key=ProfessionPropertyLanguage.GetEntryNameKey(entry)},
            new ProfessionItemText{Key=ProfessionPropertyLanguage.GetEntryDescKey(entry),Args=new object[]{null}},false);
        // Exercise the real scene binding. The original treasure prefab does
        // not configure PropDetailBtn; never add or force an artificial button.
        openEntry();yield return new WaitForSeconds(.8f);
        var service=Field<OfflinePropertyTooltipWindows>(home.Hud,"propertyTooltips");
        var pointer=new TooltipPointer{Point=new Vector2(Screen.width*.5f,Screen.height*.5f)};service.PointerSource=pointer;
        var tip=EntryTips().Single();var popup=tip.GetComponent<WorldPopupWindow>();
        Require(popup.State==WorldPopupWindow.EState.Show&&popup.MaskType==0&&popup.WindowType==2,"The original entry explanation opens as a dialog without a mask.");
        var item=tip.GetComponentsInChildren<EntryDetailDialogItem>().Single();
        Require(item.Icon.sprite&&!string.IsNullOrEmpty(item.NameTxt.Text)&&!string.IsNullOrEmpty(item.DescTxt.Text),"Original recycled entry row resolves its icon, name and description.");
        var canvas=tip.GetComponent<Canvas>();
        Require(canvas.sortingOrder>view.Content.GetComponent<Canvas>().sortingOrder,"The actual property explanation sorts above its owning treasure detail.");
        yield return Capture("23-property-entry");
        var original=Field<List<EntryDetailDialog.EntryDetailData>>(tip,"mItemDatas")[0];
        var withTimer=original;withTimer.StackCount=3;
        withTimer.AdditionInfoDic=new Dictionary<EntryDetailAdditionInfoType,EntryDetailAdditionBaseInfo>{
            {EntryDetailAdditionInfoType.EndTime,new EntryDetailAdditionEndTimeInfo{EndTime=DateTime.UtcNow.AddMinutes(5)}}};
        tip.RefreshByData(new List<EntryDetailDialog.EntryDetailData>{withTimer,original});yield return new WaitForSeconds(.5f);
        var timed=tip.GetComponentsInChildren<EntryDetailAdditionEndTimeItem>().Single();
        var timer=timed.GetComponentInChildren<ShowRemainTimeInfo>();
        Require(timer&&!string.IsNullOrEmpty(timer.mRemainTimeText.Text),"Original addition GUID resolves its native timer prefab and bound clock.");
        Require(tip.GetComponentsInChildren<EntryDetailDialogItem>().Any(row=>row.CountTxt.gameObject.activeInHierarchy&&row.CountTxt.Text.Contains("3")),"Original list reuse shows the source stack count.");
        yield return Capture("25-property-entry-timer");
        pointer.Point=RectTransformUtility.WorldToScreenPoint(canvas.worldCamera,tip.Rect.TransformPoint(tip.Rect.rect.center));
        pointer.Down=true;service.Tick();pointer.Down=false;yield return new WaitForSeconds(.3f);
        Require(popup.State==WorldPopupWindow.EState.Show,"A process-local pointer inside the explanation preserves the original dialog.");
        pointer.Point=new Vector2(Screen.width-2,Screen.height-2);pointer.Down=true;service.Tick();pointer.Down=false;yield return new WaitForSeconds(.8f);
        Require(EntryTips().Length==0&&service.Count==0,"Outside pointer closes the original entry and releases its row resources.");
        foreach(var point in new[]{new Vector2(1,1),new Vector2(Screen.width-1,1),new Vector2(1,Screen.height-1),new Vector2(Screen.width-1,Screen.height-1)}) {
            pointer.Point=point;openEntry();yield return new WaitForSeconds(.5f);
            tip=EntryTips().Single();canvas=tip.GetComponent<Canvas>();var corners=new Vector3[4];tip.Rect.GetWorldCorners(corners);
            var screen=corners.Select(corner=>RectTransformUtility.WorldToScreenPoint(canvas.worldCamera,corner)).ToArray();
            Require(screen.All(p=>p.x>=-2&&p.y>=-2&&p.x<=Screen.width+2&&p.y<=Screen.height+2),"Original explanation geometry stays inside the screen at "+point+": "+string.Join(",",screen));
            service.CloseAll();yield return new WaitForSeconds(.5f);
        }
        var bless=view.Content.GetComponentsInChildren<ProfessionBlessPropBtn>(true).FirstOrDefault(button=>button.gameObject.activeInHierarchy&&Field<bool>(button,"mHasBlessLevel")&&Field<Button>(button,"mOpenBtn").gameObject.activeInHierarchy);
        Require(bless,"Snapshot treasure presents its original interactive blessing property button.");
        pointer.Point=new Vector2(Screen.width*.5f,Screen.height*.55f);Click(Field<Button>(bless,"mOpenBtn"));yield return new WaitForSeconds(.6f);
        var blessing=BlessTips().Single();
        float shownDeadline=Time.realtimeSinceStartup+15;
        while(blessing&&blessing.GetComponent<WorldPopupWindow>().State!=WorldPopupWindow.EState.Show&&Time.realtimeSinceStartup<shownDeadline)yield return null;
        yield return Capture("24-property-blessing");
        string displayed=Field<WorldMultiLanguageText>(blessing,"mDescText").Text;
        string expected=Field<string>(bless,"mDesc");
        Require(blessing.GetComponent<WorldPopupWindow>().State==WorldPopupWindow.EState.Show&&displayed==expected,
            "The actual blessing button opens the original description with its snapshot bonus. State="+blessing.GetComponent<WorldPopupWindow>().State+", actual="+displayed+", expected="+expected);
        var rendered=Field<WorldMultiLanguageText>(blessing,"mDescText").GetComponent<TMPro.TMP_Text>();
        rendered.ForceMeshUpdate();
        Require(!rendered.GetParsedText().Contains("<gradient"),"TMP resolves the exact original named gradient rather than rendering its markup.");
        var blessRect=Field<RectTransform>(blessing.GetComponent<PopTipNormal>(),"mTransform");
        var blessCanvas=blessing.GetComponent<Canvas>();var blessCorners=new Vector3[4];blessRect.GetWorldCorners(blessCorners);
        Require(blessCorners.Select(corner=>RectTransformUtility.WorldToScreenPoint(blessCanvas.worldCamera,corner)).All(point=>point.x>=-2&&point.y>=-2&&point.x<=Screen.width+2&&point.y<=Screen.height+2),"The final original blessing layout stays inside the portrait surface.");
        service.CloseAll();yield return new WaitForSeconds(.6f);
        pointer.Point=new Vector2(Screen.width*.5f,Screen.height*.5f);
        openEntry();yield return new WaitForSeconds(.8f);
        var firstRoot=EntryTips().Single().gameObject;
        openEntry();yield return new WaitForSeconds(.8f);
        Require(service.Count==2&&EntryTips().Length==2,"Original duplicate-dialog configuration allows two independent explanation windows.");
        var secondRoot=EntryTips().Single(candidate=>candidate.gameObject!=firstRoot).gameObject;
        var closed=new List<GameObject>();
        Action<GameObject> onClosed=root=>{if(ReferenceEquals(root,firstRoot)||ReferenceEquals(root,secondRoot))closed.Add(root);};
        var windows=Field<OfflineHomeCurrencyWindows>(home.Hud,"nativeCurrencyWindows");
        windows.WindowClosed+=onClosed;
        collection.Close();yield return new WaitForSeconds(1.0f);
        windows.WindowClosed-=onClosed;
        Require(service.Count==0&&EntryTips().Length==0,"Closing the original parent panel also closes its dependent explanation dialogs.");
        Require(closed.SequenceEqual(new[]{secondRoot,firstRoot}),"Original panel dependency closes children in reverse opening order.");
        family.CloseAll();yield return new WaitForSeconds(.8f);
        System.IO.File.WriteAllBytes(System.IO.Path.Combine(Work,"property-after-save.json"),System.IO.File.ReadAllBytes(saveFile));
        Require(System.IO.File.ReadAllBytes(saveFile).SequenceEqual(saved),"Property explanations, timers and blessing snapshots do not write the isolated character files.");
        home.Close();home=null;yield return new WaitForSeconds(.5f);
        Require(!collection,"Scene disposal releases native treasure and tooltip lifetimes.");
        var cold=OfflineMainlineProgressSession.OpenCharacter(profiles,slot);
        Require(cold.Save.Player.CharacterProperties.Treasures.Single(row=>row.ClassId==ordinary).Star==savedStar,"Read-only explanation and blessing snapshots preserve the saved cultivation state.");
    }
}
