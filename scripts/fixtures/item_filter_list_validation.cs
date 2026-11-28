using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEditor;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.ItemFilterListUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;
using Info=Zjcs.Official.ProfessionUI.IProfessionItemInfo;
using Key=Zjcs.Official.ItemFilterListUI.ItemFilterListLanguage.TextKeyArgWrap;

public sealed partial class ItemFilterListRunner
{
    private static int layeredChecks;
    private int expectedExceptions;
    private sealed class Metadata:Info
    {
        public int Id;
        public int ClassId=>Id;public string Icon=>null;public string IconEffect=>null;
        public Zjcs.Official.ProfessionUI.Quality Quality=>Zjcs.Official.ProfessionUI.Quality.White;
        public bool CanOverlap=>false;public object GetFakeIcon()=>throw new NotSupportedException();
    }
    private sealed class Cell:MonoBehaviour {public int Id;}
    private sealed class Row:BaseMultiLayerItemSet
    {
        public readonly List<int> ClearOrder=new List<int>();
        public int Count,Index;
        public override void OnClearItem(Transform child){var cell=child.GetComponent<Cell>();if(cell)ClearOrder.Add(cell.Id);}
        public override void OnRefreshItemSet(int count,int index){Count=count;Index=index;}
        public override GameObject OnRefreshItem(Transform child,ShowMultiLayerItemInfo info)
        {
            var cell=child.GetComponent<Cell>()??child.gameObject.AddComponent<Cell>();cell.Id=info.ItemInfo.ClassId;
            child.GetComponentInChildren<WorldMultiLanguageText>(true).SetKey("{0}",cell.Id);return child.gameObject;
        }
    }
    private sealed class Source:IShowMultiLayerSourceOperation
    {
        public readonly List<ShowMultiLayerItemInfo> Items=Enumerable.Range(1,13).Select(id=>new ShowMultiLayerItemInfo{ItemInfo=new Metadata{Id=id}}).ToList();
        public readonly List<string> Calls=new List<string>();
        public ShowMultiLayerContentMode Mode;
        public List<ShowMultiLayerItemInfo> GetSources(){Calls.Add("get");return Items;}
        public void OnResetFilterSort(){Calls.Add("reset");}
        public List<ShowMultiLayerItemInfo> SelectResult(List<ShowMultiLayerItemInfo> items,Dictionary<CommonFilterType,HashSet<object>> filters)
        {Calls.Add("select");return filters.Count==0?items:items.Where(info=>info.ItemInfo.ClassId%2==0).ToList();}
        public List<ShowMultiLayerItemInfo> SortResult(List<ShowMultiLayerItemInfo> items){Calls.Add("sort");items.Sort((a,b)=>b.ItemInfo.ClassId-a.ItemInfo.ClassId);return items;}
        public ShowMultiLayerItemInfoResultInfo OnRefreshContent(List<ShowMultiLayerItemInfo> items)
        {
            Calls.Add("layout");
            if(Mode==ShowMultiLayerContentMode.NoneLayer)return ShowMultiLayerItemInfoResultInfo.CreateNoneLayerMode(items);
            var groups=new List<ShowMultiLayerItemInfoForOneLayer>{new ShowMultiLayerItemInfoForOneLayer{TypeText=new Key("treasure_common_unactivate"),InfoList=items.Take(7).ToList()},
                new ShowMultiLayerItemInfoForOneLayer{TypeText=new Key("ui_ItemIcon_not_got"),InfoList=items.Skip(7).ToList()}};
            if(Mode==ShowMultiLayerContentMode.OneLayer)return ShowMultiLayerItemInfoResultInfo.CreateOneLayerMode(groups);
            return ShowMultiLayerItemInfoResultInfo.CreateTowLayerMode(new List<ShowMultiLayerItemInfoForTwoLayer>{new ShowMultiLayerItemInfoForTwoLayer{
                MainTypeText=new Key("treasure_common_unactivate"),SubLayerInfos=groups}});
        }
    }
    private static RectTransform ListNode(string name,Transform parent,Vector2 size)
    {var node=new GameObject(name,typeof(RectTransform));node.transform.SetParent(parent,false);var rect=(RectTransform)node.transform;rect.sizeDelta=size;return rect;}
    private IEnumerator CheckLayeredLists()
    {
        root.SetActive(false);
        var font=AssetDatabase.LoadAssetAtPath<TMP_FontAsset>("Assets/Official/ProfessionUI/Native/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic.asset");
        var face=AssetDatabase.LoadAssetAtPath<Font>("Assets/Official/ProfessionUI/Fonts/FZY4K.TTF");
        var language=Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativePanelRows/OfflineTreasurePanelAssets");
        Require(font&&face&&language,"Actual original native font and selected language catalog.");
        typeof(TMP_FontAsset).GetField("m_SourceFontFile",BindingFlags.NonPublic|BindingFlags.Instance).SetValue(font,face);
        void Bind(GameObject value){foreach(var label in value.GetComponentsInChildren<WorldMultiLanguageText>(true)){label.Localizer=language.Text;label.FontProvider=()=>font;}}
        var itemPrefab=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Official/ProfessionUI/Native/Prefabs/UI/Item/Attachments/NotGotTip.prefab");
        var titlePrefab=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Official/ProfessionUI/Native/Prefabs/UI/Item/Attachments/CenterHintContent.prefab");
        Require(itemPrefab&&titlePrefab,"Existing original native control hierarchies.");
        CheckTextKeys(language);CheckSafeCallbacks();
        foreach(bool dynamic in new[]{false,true})foreach(var mode in new[]{ShowMultiLayerContentMode.NoneLayer,ShowMultiLayerContentMode.OneLayer,ShowMultiLayerContentMode.TwoLayer})
        {
            var scope=ListNode("Original layered list",canvas,new Vector2(900,650));scope.gameObject.SetActive(false);
            var viewport=ListNode("Viewport",scope,new Vector2(900,650));viewport.gameObject.AddComponent<RectMask2D>();
            var content=ListNode("Content",viewport,new Vector2(900,0));content.anchorMin=content.anchorMax=content.pivot=new Vector2(0,1);
            var layout=content.gameObject.AddComponent<VerticalLayoutGroup>();layout.childControlHeight=layout.childControlWidth=true;layout.childForceExpandHeight=false;layout.childForceExpandWidth=true;layout.spacing=8;
            content.gameObject.AddComponent<ContentSizeFitter>().verticalFit=ContentSizeFitter.FitMode.PreferredSize;
            var scroll=scope.gameObject.AddComponent<LoopVerticalScrollRectMulti>();scroll.content=content;scroll.viewport=viewport;
            var filterNode=ListNode("Shared source filter",scope,new Vector2(1,1));filterNode.gameObject.SetActive(false);
            var filter=filterNode.gameObject.AddComponent<FilterSortPanel>();filter.SortGroups=new List<BaseSortGroup>();filter.FilterGroups=new List<BaseFilterGroup>();filter.SwitchGroups=new List<BaseSwitchGroup>();
            filter.SwitchBtn=Button("Switch",filterNode,0,0);filter.CloseBtn=Button("Close",filterNode,0,0);filter.FilterSortDialog=ListNode("Dialog",filterNode,Vector2.one).gameObject;
            filter.StateSwitcher=State<int>(filterNode.gameObject,filter.FilterSortDialog);Set(filter,"mIsFiltingSwitcher",WorldStateSwitcher<bool>.FromBindings(filterNode.gameObject,new IWorldStateConfig[0]));
            var header=Object.Instantiate(titlePrefab,scope,false);Bind(header);header.AddComponent<LayoutElement>().preferredHeight=60;
            header.AddComponent<ItemListTypeMultiText>().TypeText=header.GetComponentInChildren<WorldMultiLanguageText>(true);header.GetComponent<Zjcs.Official.ProfessionUI.ItemIconAttachmentHint>().SetCenterHintObjActive(true);
            var rowObject=ListNode("Native row validation slots",scope,new Vector2(900,160)).gameObject;rowObject.SetActive(false);rowObject.AddComponent<LayoutElement>().preferredHeight=160;
            var row=rowObject.AddComponent<Row>();row.TypeTitleGo=ListNode("Subcategory title",rowObject.transform,new Vector2(900,40)).gameObject;
            ((RectTransform)row.TypeTitleGo.transform).anchoredPosition=new Vector2(0,60);
            var title=Object.Instantiate(titlePrefab,row.TypeTitleGo.transform,false);Bind(title);title.SetActive(true);title.GetComponent<Zjcs.Official.ProfessionUI.ItemIconAttachmentHint>().SetCenterHintObjActive(true);row.TypeTitle=title.GetComponentInChildren<WorldMultiLanguageText>(true);
            row.ItemSlot=ListNode("Item slots",rowObject.transform,new Vector2(900,110));var grid=row.ItemSlot.gameObject.AddComponent<GridLayoutGroup>();grid.cellSize=new Vector2(130,100);grid.spacing=new Vector2(12,0);grid.constraint=GridLayoutGroup.Constraint.FixedColumnCount;grid.constraintCount=6;
            ((RectTransform)row.ItemSlot).anchoredPosition=new Vector2(0,-20);
            row.ItemPrefab=itemPrefab;
            if(!dynamic)for(int i=0;i<5;i++){var cell=Object.Instantiate(itemPrefab,row.ItemSlot,false);Bind(cell);cell.AddComponent<Cell>();}
            var poolRoot=ListNode("Inactive row templates",scope,Vector2.one);poolRoot.gameObject.SetActive(false);header.transform.SetParent(poolRoot,false);rowObject.transform.SetParent(poolRoot,false);
            scroll.DefaultPrefabSource=new LoopScrollMultiPrefabSource{Prefabs=new List<GameObject>{header,rowObject}};
            int creates=0;
            GameObject Factory(GameObject prefab,Transform parent,bool world){var value=Object.Instantiate(prefab,parent,world);Bind(value);creates++;return value;}
            scroll.InstantiatePrefab=Factory;
            MultiLayerItemPanel panel=dynamic?(MultiLayerItemPanel)scope.gameObject.AddComponent<MultiLayerItemPanelDynamic>():scope.gameObject.AddComponent<MultiLayerItemPanel>();
            panel.InstantiateItem=Factory;panel.FilterSortPanel=filter;panel.DefaultItemSet=row;panel.LoopScroll=scroll;
            panel.SearchFailedPanel=ListNode("Search status",scope,new Vector2(900,60)).gameObject;
            var search=Object.Instantiate(titlePrefab,panel.SearchFailedPanel.transform,false);Bind(search);search.SetActive(true);
            SetInherited(panel,"mSearchFailedText",search.GetComponentInChildren<WorldMultiLanguageText>(true));SetInherited(panel,"mNoDataTextKey","ui_ItemIcon_not_got");SetInherited(panel,"mNoDataAfterFilterTextKey","treasure_common_unactivate");
            var source=new Source{Mode=mode};int refreshed=0,filled=0;panel.OnItemRefresh.AddListener((value,info)=>refreshed++);panel.OnFillItemCompleted=()=>{source.Calls.Add("fill");filled++;};
            scope.gameObject.SetActive(true);panel.Show(source);for(int i=0;i<4;i++)yield return null;
            int expected=mode==ShowMultiLayerContentMode.NoneLayer?(dynamic?1:3):mode==ShowMultiLayerContentMode.OneLayer?(dynamic?4:6):(dynamic?3:5);
            Require(scroll.totalCount==expected&&filled==1,"Original flattened row count and completion for "+dynamic+"/"+mode);
            Require(source.Calls.SequenceEqual(new[]{"get","reset","select","sort","layout","fill"}),"Original show callback order.");
            Require(!ReferenceEquals(source.Items,panel.DataSourceList)&&ReferenceEquals(source.Items[0],panel.DataSourceList.Last()),"Own source list container preserves original item object references.");
            Require(!panel.SearchFailedPanel.activeSelf&&refreshed==(dynamic?0:content.GetComponentsInChildren<Cell>().Length),"Original dynamic mode omits the fixed-row refresh event.");
            var firstRow=content.GetComponentsInChildren<Row>().First();
            if(!dynamic){Require(firstRow.Index==(mode==ShowMultiLayerContentMode.NoneLayer?0:1),"Original row refresh receives the absolute flattened index, including the title row.");
                Require(firstRow.ItemSlot.Cast<Transform>().Select(child=>child.GetComponent<Cell>().Id).SequenceEqual(new[]{13,12,11,10,9}),"Original row closure keeps its own five source items.");}
            var list=panel.DataSourceList;panel.RefreshContent(new Dictionary<CommonFilterType,HashSet<object>>{{CommonFilterType.Quality,new HashSet<object>{Zjcs.Official.PartnersUI.Quality.White}}});
            for(int i=0;i<3;i++)yield return null;Require(ReferenceEquals(list,panel.DataSourceList)&&panel.DataSourceList.Count==13,"Filtering retains the unfiltered source list.");
            var visible=content.GetComponentsInChildren<Cell>().Select(cell=>cell.Id).ToArray();Require(visible.Length>0&&visible.All(id=>id%2==0),"Filtered native rows display the selected source projection.");
            if(!dynamic)Require(firstRow.ClearOrder.Take(5).SequenceEqual(new[]{9,10,11,12,13}),"Returning an original row clears its slot children in reverse order before reuse.");
            panel.Refresh();for(int i=0;i<3;i++)yield return null;
            if(!dynamic&&mode==ShowMultiLayerContentMode.TwoLayer)CaptureLayers("01-native-two-layer-list");
            if(!dynamic&&mode==ShowMultiLayerContentMode.NoneLayer){source.Items.RemoveRange(1,source.Items.Count-1);panel.Refresh();
                panel.RefreshContent(new Dictionary<CommonFilterType,HashSet<object>>{{CommonFilterType.Quality,new HashSet<object>()}});for(int i=0;i<3;i++)yield return null;
                Require(panel.SearchFailedPanel.activeSelf&&search.GetComponentInChildren<WorldMultiLanguageText>(true).Text=="点击激活","Original filtered-empty message is used when the unfiltered source still has an item.");}
            source.Items.Clear();panel.Refresh();for(int i=0;i<3;i++)yield return null;
            int emptyCount=mode==ShowMultiLayerContentMode.NoneLayer?(dynamic?1:0):mode==ShowMultiLayerContentMode.OneLayer?(dynamic?4:2):(dynamic?3:1);
            Require(panel.SearchFailedPanel.activeSelf&&scroll.totalCount==emptyCount,"Original empty mode retains its own header/dynamic-row behavior.");
            Require(search.GetComponentInChildren<WorldMultiLanguageText>(true).Text=="未获得","Original no-source message takes priority over filter-empty text.");
            scope.gameObject.SetActive(false);Require(content.childCount==0&&scroll.totalCount==0,"Disable returns every source cell and removes list subscriptions.");
            Object.Destroy(scope.gameObject);yield return null;
        }
        ItemFilterListText.Formatter=null;
    }
    private void CheckTextKeys(OfflineTreasureSlotsAssets language)
    {
        var empty=Key.sEmpty;Require(empty.IsEmpty&&!new Key("x").IsEmpty,"Original empty text key semantics.");
        var a=new Key("{0}",37,"value");var b=new Key("{0}",37,"value");Require(a.Equals(b)&&a.GetHashCode()==b.GetHashCode(),"Original argument-aware grouping equality and hash.");
        Require(!a.Equals(new Key("{0}",38,"value"))&&!a.Equals("{0}"),"Grouping does not merge distinct arguments or raw strings.");
        var args=a.Args;int calls=0;ItemFilterListText.Formatter=(key,values)=>{calls++;Require(key==a.Key&&ReferenceEquals(values,args),"Formatted text owner receives original key and argument reference.");return "37";};
        Require(a.ToString()=="37"&&calls==1,"Original text wrapper forwards ToString to the formatted language owner.");
        ItemFilterListText.Formatter=(key,values)=>values==null||values.Length==0?language.Text(key):string.Format(language.Text(key),values);
    }
    private static void SetInherited(object target,string name,object value)
    {
        for(var type=target.GetType();type!=null;type=type.BaseType){var field=type.GetField(name,BindingFlags.NonPublic|BindingFlags.Instance);if(field!=null){field.SetValue(target,value);return;}}
        throw new MissingFieldException(target.GetType().FullName,name);
    }
    private void CheckSafeCallbacks()
    {
        var signal=new Zjcs.Official.ProfessionUI.SafeAction<int,int>();int a=0,b=0,c=0;bool nested=false;
        Action<int,int> second=(_,__)=>b++,third=(_,__)=>c++;
        signal.AddListener((x,y)=>{Require(x==3&&y==7,"Original two-argument callback values.");a++;if(nested)return;nested=true;signal.RemoveListener(second);signal.AddListener(third);signal.Invoke(x,y);});
        signal.AddListener(second);signal.AddListener(second);signal.Invoke(3,7);
        Require(a==2&&b==1&&c==1,"Original snapshot semantics handle duplicate listeners and nested mutation.");
        signal.ClearListener();signal.AddListener((_,__)=>throw new Exception("item-list-probe"));signal.AddListener((_,__)=>c++);expectedExceptions++;
        signal.Invoke(3,7);Require(expectedExceptions==0&&c==2,"A failing callback logs once and does not block remaining listeners.");
    }
    private void CaptureLayers(string name)
    {
        Canvas.ForceUpdateCanvases();uiCamera.Render();var old=RenderTexture.active;RenderTexture.active=renderTarget;
        var texture=new Texture2D(renderTarget.width,renderTarget.height,TextureFormat.RGB24,false);texture.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);texture.Apply();
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name+".png"),texture.EncodeToPNG());RenderTexture.active=old;
        int sourcePixels=texture.GetPixels32().Count(pixel=>pixel.g>pixel.r+2&&pixel.r>pixel.b+40);Object.Destroy(texture);
        Require(sourcePixels>100,"Actual original native list headers render in the source viewport.");
    }
}
