using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeGemMergeUI;
using Zjcs.Official.ProfessionUI;

public static partial class HomeGemMergeControlsValidation
{
    static int checks,errors;
    static void Log(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string detail) { checks++; if(!value)throw new InvalidOperationException(detail); }
    static object Call(object target,string name,params object[] args) => target.GetType().GetMethod(name,BindingFlags.Instance|BindingFlags.NonPublic).Invoke(target,args);
    static void Field(object target,string name,object value) => target.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).SetValue(target,value);
    sealed class Info:IHomeGemMergeItemInfo {
        public int ClassId{get;set;} public int Rank{get;set;} public int LimitRank{get;set;}
        public HomeGemMergePartInfo PartInfo{get;set;} = new HomeGemMergePartInfo();
        public string Icon=>"";public string IconEffect=>"";public Quality Quality=>default;public bool CanOverlap=>false;public object GetFakeIcon()=>null;
    }
    class Services:IHomeGemMergeViewServices {
        public HomeGemMergeItemData Main;public HomeGemMergeRule Rule=new HomeGemMergeRule();public bool Maximum;
        public UnityEngine.Events.UnityEvent OnRefreshGemList{get;}=new UnityEngine.Events.UnityEvent();
        public List<HomeGemMergeItemData> GetSortedGemListByRank(int rank)=>new List<HomeGemMergeItemData>();
        public virtual HomeGemMergeItemData GetGemDataByIndex(int index)=>Main;
        public HomeGemMergeRule GetMergeRule(int rank)=>Rule;
        public int GetItemId(int type,int playerRank,int rank)=>77;
        public int LowRankGemRankLimit=>8;public int GemLevelLimit=>10;
        public bool IsMaxGemRank(IHomeGemMergeItemInfo info)=>Maximum;
        public bool IsGemMergeMaterial(int rank,out int minimum,out int maximum){minimum=2;maximum=4;return rank>=2&&rank<=4;}
        public bool CanGemMerge(HomeGemMergeItemData gem)=>true;
        public ItemIcon GetIcon(IHomeGemMergeItemInfo info,Transform slot)=>throw new InvalidOperationException("No icon creation in decision checks.");
        public void RecycleIcon(ItemIcon icon)=>throw new InvalidOperationException("No recycling in decision checks.");
        public string Text(string key,params object[] args)=>key;public void Broadcast(string text){}public void Confirm(string text,Action yes)=>yes();public void ReportError(string text){}
    }
    public static void Run()
    {
        checks=errors=0;Application.logMessageReceived+=Log;
        GameObject root=null;
        try {
            root=new GameObject("Inactive gem controller checks");root.SetActive(false);
            var item=root.AddComponent<GemMergePanelListPanelItem>();var list=root.AddComponent<GemMergePanelListPanel>();
            var services=new Services();item.Configure(services);list.Configure(services);
            var original=new OriginalGemSelection(services);
            var random=new System.Random(8317);
            for(int i=0;i<2000;i++){
                int index=random.Next(7);bool select=random.Next(2)==0;
                int actual=(int)Call(list,select?"SelectGem":"UnSelectedGem",index);
                int expected=original.Slot(select,index);
                Require(actual==expected,"Original slot result "+i);
                Require(string.Join(",",list.SelectedItems)==string.Join(",",original.SelectedItems),"Original selection order "+i);
                Require(list.SelectedItemsDic.Count==original.SelectedItemsDic.Count,"Original slot count "+i);
                foreach(var pair in original.SelectedItemsDic)Require(list.SelectedItemsDic[pair.Key]==pair.Value,"Original slot holes "+i);
                if(i%19==0){Call(list,"ClearAllSelectedGem");original.Clear();}
            }
            var scrollObject=new GameObject("Inactive original scroll",typeof(RectTransform));scrollObject.transform.SetParent(root.transform,false);
            list.myScrollRect=scrollObject.AddComponent<UnityEngine.UI.LoopVerticalScrollRect>();
            int notifications=0,clears=0;var eventOrder=new List<int>();
            list.OnSelectItem.AddListener((row,selected,slot)=>{notifications++;eventOrder.Add(slot);});
            list.OnClearSelectItem.AddListener(()=>clears++);
            list.Init(-1,true);Call(list,"RefreshList");
            Require(clears==1&&list.SelectedItems.Count==0,"Original refresh clears selection and notifies once.");
            Require(list.TryAutoSelect(10)&&list.TryAutoSelect(11)&&list.TryAutoSelect(12),"Original public auto selection fills all three slots.");
            Require(!list.TryAutoSelect(10)&&!list.TryAutoSelect(13)&&notifications==3,"Duplicate and full auto selections do not notify.");
            item.myItemData=new HomeGemMergeItemData{Index=10};list.SelectItem(item,false);
            Require(list.SelectedItems.Count==0&&list.SelectedItemsDic.Count==0&&notifications==4&&clears==1,"Removing high-rank main gem clears materials before the selection notification.");
            Require(string.Join(",",eventOrder)=="0,1,2,0","Original public selection event slot order.");
            list.Init(-1,false);Call(list,"RefreshList");list.TryAutoSelect(10);list.TryAutoSelect(11);list.SelectItem(item,false);
            Require(list.SelectedItems.Count==1&&list.SelectedItems[0]==11&&list.SelectedItemsDic[1]==11,"Low-rank main removal retains the other original slot.");
            Require(list.TryAutoSelect(12)&&list.SelectedItemsDic[0]==12,"Public auto selection fills the first slot hole.");
            var candidate=new HomeGemMergeItemData{Index=11,ClassId=77,Info=new Info{ClassId=77,Rank=3,LimitRank=1}};
            services.Main=new HomeGemMergeItemData{Index=10,ClassId=77,Info=new Info{ClassId=77,Rank=3,LimitRank=1}};
            var statuses=new HashSet<string>();
            for(int mask=0;mask<2048;mask++){
                bool high=(mask&1)!=0;services.Maximum=(mask&2)!=0;services.Rule.IsHighRankMerge=(mask&4)!=0;
                services.Rule.AllRequireCount=(mask&8)!=0?2:3;services.Rule.NeedMaterialRank=3;
                candidate.IsEquiped=(mask&16)!=0;((Info)candidate.Info).LimitRank=(mask&32)!=0?2:1;
                ((Info)candidate.Info).Rank=(mask&64)!=0?4:3;((Info)candidate.Info).ClassId=(mask&128)!=0?78:77;
                var selected=new List<int>();if((mask&256)!=0)selected.Add(10);if((mask&512)!=0){selected.Add(12);selected.Add(13);}if((mask&1024)!=0)selected.Add(11);
                Field(item,"mSelectedItems",selected);Field(item,"mIsHighRankMergePanel",high);item.myItemData=candidate;
                original.Set(candidate,selected,high);
                string status=Call(item,"GetIconStatus").ToString();statuses.Add(status);
                Require(status==original.Status(),"Original lock priority "+mask);
                object[] actualArgs={item,0,0};bool actualTip=(bool)Call(item,"CheckTipCondition",actualArgs);
                var expectedTip=original.Tip(item);
                Require(actualTip==expectedTip.Item1&&(int)actualArgs[1]==expectedTip.Item2&&(int)actualArgs[2]==expectedTip.Item3,"Original confirmation boundary "+mask);
            }
            foreach(string status in new[]{"(Unselected, 0)","(Selected, 0)","(Locked, 1)","(Locked, 3)","(Locked, 5)","(Locked, 6)","(Locked, 7)","(Locked, 8)","(Full, 2)","(MaxRank, 4)"})
                Require(statuses.Contains(status),"Exercise original status "+status);
            PanelChecks(root);
            UnityEngine.Object.DestroyImmediate(root);Require(errors==0,"Original control checks and cleanup produce no Unity errors.");
            Application.logMessageReceived-=Log;Debug.Log("HOME_GEM_MERGE_CONTROLS_PASSED: "+checks);EditorApplication.Exit(0);
        }catch(Exception error){if(root)UnityEngine.Object.DestroyImmediate(root);Application.logMessageReceived-=Log;Debug.LogException(error);EditorApplication.Exit(1);}
    }
}
