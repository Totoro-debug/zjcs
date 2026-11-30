using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using D=Zjcs.Official.ItemDetailUI;
using P=Zjcs.Official.ProfessionUI;
using Pos2d=Zjcs.Official.World.NativeTerrain.Common.Pos2d;
using Object=UnityEngine.Object;

public sealed class CurrentSkillDetailWidgetsRunner:MonoBehaviour
{
    public Action<string> Completed;
    [Serializable] public sealed class Fixture {public Skill[] skills;public Range[] ranges;public Profession[] professions;}
    [Serializable] public sealed class Skill {public int id;public int[] tags;}
    [Serializable] public sealed class Range {public int id,diameter;public Pos2d center;public Pos2d[] positions;public int[] types;}
    [Serializable] public sealed class Profession {public int id,previous;public string icon;}
    sealed class Operation:P.IProfessionAssetOperation<Sprite>
    {
        public Services Owner;public bool IsValid{get;private set;}=true;public int Status=>1;public Sprite Result{get;set;}
        public event Action<P.IProfessionAssetOperation<Sprite>> Completed {add{}remove{}}
        public void Dispose(){Require(IsValid,"sprite lease released exactly once");IsValid=false;Owner.Leases--;}
    }
    sealed class Services:D.ISkillDetailWidgetBindings
    {
        public Fixture Data;public Transform Staging;public Zjcs.Presentation.Home.DailyDungeonUiBindingModule Ui;
        public Sprite LeaseProbe;public int Leases;
        public D.SkillDetailWidgetInfo Skill(int id)
        {var row=Data.skills.Single(v=>v.id==id);return new D.SkillDetailWidgetInfo {ClassId=id,Tags=row.tags.Select(v=>(D.ESkillTag)v).ToList()};}
        public bool TryGetRangeData(int id,out D.SkillDetailRangeData result)
        {
            var row=Data.ranges.SingleOrDefault(v=>v.id==id);result=row==null?null:new D.SkillDetailRangeData{
                ShowDiameterSize=row.diameter,ShowRangeCenterOffset=row.center,RangeArray=row.positions,TypeArray=row.types};return row!=null;
        }
        public string SkillTagKey(D.ESkillTag tag)=>"ui_skill_tag_"+tag;
        public void DestroyActiveChildren(Transform slot)
        {for(int i=slot.childCount-1;i>=0;i--){var child=slot.GetChild(i);if(child.gameObject.activeSelf)Object.Destroy(child.gameObject);}}
        public D.SkillTagItem InstantiateTag(GameObject prefab,Transform parent)
        {var root=Instantiate(prefab,parent);root.SetActive(true);return root.GetComponent<D.SkillTagItem>();}
        public bool IsPreProfession(int profession,int ancestor)
        {
            var row=Data.professions.SingleOrDefault(v=>v.id==profession);
            if(row==null || !Data.professions.Any(v=>v.id==ancestor))return false;
            if(row.previous==ancestor)return true;
            while(row.previous!=0){row=Data.professions.Single(v=>v.id==row.previous);if(row.previous==ancestor)return true;}
            return false;
        }
        public string FirstProfessionIconPath(int profession)=>Data.professions.Single(v=>v.id==profession).icon;
        // The profession mark's parser/path/lease boundary is a scoped probe;
        // this fixture does not certify production profession-art resolution.
        public P.IProfessionAssetOperation<Sprite> LoadSprite(string path)
        {Require(Data.professions.Any(v=>v.icon==path),"actual current profession Icon1 path");Leases++;return new Operation{Owner=this,Result=LeaseProbe};}
        public GameObject Instantiate(GameObject prefab,Transform parent)
        {
            var root=Object.Instantiate(prefab,Staging,false);root.SetActive(false);root.transform.SetParent(parent,false);Ui.BindNativeServices(root);
            foreach(var view in root.GetComponentsInChildren<MonoBehaviour>(true))
            {var property=view.GetType().GetProperty("WidgetBindings");if(property!=null)property.SetValue(view,this);}
            return root;
        }
    }
    int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current skill-detail widgets: "+message);}
    static T Field<T>(object owner,string name)=>(T)owner.GetType().GetField(name,BindingFlags.NonPublic|BindingFlags.Instance).GetValue(owner);
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Unity errors: "+errors);
    }
    static void Capture(string name)
    {var pixels=ScreenCapture.CaptureScreenshotAsTexture();File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),pixels.EncodeToPNG());Object.Destroy(pixels);}
    IEnumerator Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"current-skill-detail-widgets-fixture.json")));
        var camera=new GameObject("Current skill-detail widget camera").AddComponent<Camera>();camera.orthographic=true;camera.transform.position=new Vector3(0,0,-10);
        var canvas=new GameObject("Current skill-detail widget canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceOverlay;var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,2340);
        var staging=new GameObject("Inactive shared detail injection",typeof(RectTransform));staging.SetActive(false);staging.transform.SetParent(canvas.transform,false);
        var ui=new Zjcs.Presentation.Home.DailyDungeonUiBindingModule(Resources.Load<TMPro.TMP_FontAsset>("Combat/FZY4K-Dynamic"));
        var services=new Services {Data=fixture,Staging=staging.transform,Ui=ui,LeaseProbe=Zjcs.Official.NpcAdventureUI.NpcSelectionAssets.LoadDefault().ProfessionImages[0].Sprite};
        var previousPool=P.ProfessionGameObjectPoolBridge.Provider;
        P.ProfessionGameObjectPoolBridge.Provider=(scope,prefab,parent,world)=>services.Instantiate(prefab,parent);
        var rangeRoot=services.Instantiate(Resources.Load<GameObject>("SkillDetail/UI/SkillDetailDialogRangeUI"),canvas.transform);
        var range=rangeRoot.GetComponent<D.SkillDetailDialogRangeUI>();
        // The detached original subtree normally receives its minimum size
        // from its parent's layout. Apply that native LayoutElement constraint
        // only in this isolated viewport, leaving the installed prefab intact.
        var rangeRect=rangeRoot.GetComponent<RectTransform>();
        var nativeMinimum=rangeRoot.GetComponent<LayoutElement>();
        rangeRect.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal,nativeMinimum.minWidth);
        rangeRect.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical,nativeMinimum.minHeight);
        rangeRect.localPosition=Vector3.zero;
        var grid=Field<LoopScrollGridLayoutGroup>(range,"mGridLayoutGroup");
        var palette=(IEnumerable)Field<object>(range,"mRangeUIInfos");var colors=new Dictionary<int,(Color background,Color foreground)>();
        foreach(var row in palette){var type=row.GetType();colors.Add(Convert.ToInt32(type.GetField("RangeType").GetValue(row)),((Color)type.GetField("BgColor").GetValue(row),(Color)type.GetField("Color").GetValue(row)));}
        rangeRoot.SetActive(true);yield return null;Canvas.ForceUpdateCanvases();int cells=0;
        foreach(var row in fixture.ranges)
        {
            range.Init(row.id);yield return null;yield return null;Canvas.ForceUpdateCanvases();
            var items=rangeRoot.GetComponentsInChildren<D.SkillDetailDialogRangeUIItem>().ToArray();
            Require(items.Length==row.diameter*row.diameter,"native range cell count "+row.id);
            float expected=grid.GetComponent<RectTransform>().rect.width/(row.diameter+(row.diameter-1)*Field<float>(range,"mSpacingScale"));
            Require(expected>0 && grid.constraintCount==row.diameter && Mathf.Abs(grid.cellSize.x-expected)<.001f,"native nonzero range geometry "+row.id+" width="+grid.GetComponent<RectTransform>().rect.width+" columns="+grid.constraintCount+" expectedColumns="+row.diameter+" cell="+grid.cellSize.x+" expectedCell="+expected);
            int index=0,half=row.diameter/2;
            for(int y=half+row.center.Y;y>half-row.diameter+row.center.Y;y--)
                for(int x=-half+row.center.X;x<row.diameter-half+row.center.X;x++)
                {
                    int position=Array.FindIndex(row.positions,p=>p.X==x && p.Y==y),kind=position<0?0:row.types[position];
                    var item=items[index++];Require(Field<Image>(item,"mBgImage").color==colors[kind].background && Field<Image>(item,"mImage").color==colors[kind].foreground,
                        "native descending-Y/ascending-X range type/color "+row.id);cells++;
                }
        }
        yield return new WaitForEndOfFrame();Capture("current-skill-detail-widget-range.png");
        rangeRoot.SetActive(false);Require(!rangeRoot.GetComponentsInChildren<D.SkillDetailDialogRangeUIItem>().Any(),"range disable returns all borrowed cells");
        rangeRoot.SetActive(true);yield return null;yield return null;
        Require(rangeRoot.GetComponentsInChildren<D.SkillDetailDialogRangeUIItem>().Length==fixture.ranges.Last().diameter*fixture.ranges.Last().diameter,"range reopens using original pool");
        rangeRoot.SetActive(false);
        var tagsRoot=services.Instantiate(Resources.Load<GameObject>("SkillDetail/UI/SkillDetailDialogSkillTagGridLayout"),canvas.transform);
        var tags=tagsRoot.GetComponent<D.SkillDetailDialogSkillTagGridLayout>();tagsRoot.SetActive(true);
        foreach(var row in fixture.skills)
        {
            tags.Init(row.id);yield return null;
            Require(tagsRoot.activeSelf==(row.tags.Length!=0),"native tag-root visibility "+row.id);
            var items=tagsRoot.GetComponentsInChildren<D.SkillTagItem>().Where(item=>item.gameObject.activeInHierarchy).ToArray();Require(items.Length==row.tags.Length,"native visible ordered tag count "+row.id);
            for(int index=0;index<items.Length;index++)
            {
                var item=items[index];var tag=(D.ESkillTag)row.tags[index];var config=item.TagCfgs.First(v=>v.Tags.Contains(tag));
                Require(item.Bg.color==config.BgColor && item.Text.Color==config.TextColor,"native tag palette "+row.id);
                Require(!string.IsNullOrEmpty(item.Text.Text) && !item.Text.Text.StartsWith("ui_skill_tag_"),"actual current localized tag text "+row.id);
            }
        }
        var sample=fixture.skills.OrderByDescending(v=>v.tags.Length).First();tags.Init(sample.id);yield return null;yield return new WaitForEndOfFrame();Capture("current-skill-detail-widget-tags.png");tagsRoot.SetActive(false);
        var professionRoot=services.Instantiate(Resources.Load<GameObject>("SkillDetail/UI/ItemDetailDialogProfessionIcon"),canvas.transform);
        var profession=professionRoot.GetComponent<D.ItemDetailDialogProfessionIcon>();professionRoot.SetActive(true);
        foreach(var row in fixture.professions)
        {
            profession.Init(row.id);yield return null;
            int count=0;foreach(var config in profession.ProfessionIconCfgs)
            {bool show=row.id==config.Profession || services.IsPreProfession(row.id,config.Profession);Require(config.Obj.activeSelf==show,"native profession/ancestor visibility "+row.id);if(show){count++;Require(config.Icon.sprite==services.LeaseProbe,"leased profession sprite applied");}}
            Require(services.Leases==count,"native current profession sprite lease count");
        }
        professionRoot.SetActive(false);Require(services.Leases==0,"profession disable releases sprite operations");
        Object.Destroy(rangeRoot);Object.Destroy(tagsRoot);Object.Destroy(professionRoot);yield return null;
        P.ProfessionGameObjectPoolBridge.Provider=previousPool;ui.Dispose();Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);yield return null;
        Require(errors==0,"actual current native widgets have no Unity errors");
        Debug.Log("CURRENT_SKILL_DETAIL_WIDGETS_PASSED "+fixture.skills.Length+" current skill tag sets, "+fixture.ranges.Length+" current ranges, "+cells+" ordered cells and "+fixture.professions.Length+" profession chains. Profession resource/path leases are scoped probes; full popup and production profession-art resolution remain separate.");
    }
}
