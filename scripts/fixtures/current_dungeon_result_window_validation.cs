using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.Home;
using Zjcs.Official.DungeonSettlementUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.BattleResultUI;
using ItemAwardIcon=Zjcs.Official.HomeAwardUI.HomeAwardIcon;

// Import/lifetime check only. The full local claim, close and music-bank flow
// must be validated before this staged main window replaces the live resource.
public sealed class CurrentDungeonResultWindowRunner:MonoBehaviour
{
    public Action<string> Completed;
    sealed class AwardHost:IDailyDungeonAwardContentHost
    {
        public bool HasLocalPlayer=>true;
        public int Merges;public readonly List<int> Bound=new List<int>();
        public void MergeAwardData(List<AwardData> awards){Merges++;awards.RemoveAt(1);}
        public bool IsIgnoreShowAward(int itemId)=>itemId==999;
        public void InitAwardItem(AwardPanelItem item,AwardData award,Action<ItemAwardIcon,AwardData> initializeIcon,bool isSelf)
        {
            if(!item||initializeIcon!=null||isSelf)throw new InvalidOperationException("Original award initialization arguments differ");
            Bound.Add(award.AwardId);
        }
    }
    static T Field<T>(object owner,string name)=>(T)owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner);
    IEnumerator Start()
    {
        var routine=Check();while(true)
        {
            bool next;try{next=routine.MoveNext();}catch(Exception error){Completed?.Invoke(error.ToString());yield break;}
            if(!next)break;yield return routine.Current;
        }
        Completed?.Invoke(null);
    }
    IEnumerator Check()
    {
        GameObject staging=null;GameObject canvasRoot=null;
        try
        {
            staging=new GameObject("Inactive current result-window graph");staging.SetActive(false);
            var prefab=Resources.Load<GameObject>(DailyDungeonResultPanelAdapter.ResourcePath);
            var instance=Instantiate(prefab,staging.transform,false);
            var view=instance.GetComponent<DailyDungeonResultPanelAdapter>();
            if(!view||view.CostMoneyContent.transform.root!=staging.transform||view.PlayerSlot.transform.root!=staging.transform)
                throw new InvalidOperationException("Native cloned component references escaped their hierarchy");
            if(instance.GetComponentsInChildren<Transform>(true).Length!=prefab.GetComponentsInChildren<Transform>(true).Length)
                throw new InvalidOperationException("Native hierarchy changed during import/instantiation");
            var awards=Field<DailyDungeonAwardContent>(view,"mAwardContent");var host=new AwardHost();awards.Host=host;
            canvasRoot=new GameObject("Current award-content native layout host",typeof(RectTransform),typeof(Canvas));
            var canvas=canvasRoot.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceOverlay;
            awards.transform.SetParent(canvas.transform,false);
            var rect=(RectTransform)awards.transform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=Vector2.zero;rect.sizeDelta=new Vector2(900,450);
            awards.gameObject.SetActive(true);
            var states=new List<DailyDungeonAwardContent.ShowItemStateType>();awards.OnShowItemStateUpdate+=states.Add;
            awards.Init(new List<AwardData>{new AwardData{AwardId=100},new AwardData{AwardId=100},new AwardData{AwardId=101},new AwardData{AwardId=102,AgiotageId=999}},true,null,false);
            float deadline=Time.realtimeSinceStartup+8;
            while(awards.ShowItemState!=DailyDungeonAwardContent.ShowItemStateType.ShowFinished&&Time.realtimeSinceStartup<deadline)yield return null;
            if(host.Merges!=1||host.Bound.Count!=2||host.Bound[0]!=100||host.Bound[1]!=101||states.Count!=2||states[0]!=DailyDungeonAwardContent.ShowItemStateType.Showing||states[1]!=DailyDungeonAwardContent.ShowItemStateType.ShowFinished)
                throw new InvalidOperationException("Original award merge/filter/order/delay/state graph did not complete");
            if(Field<Queue<AwardPanelItem>>(awards,"mItemsWaitingShowQueue").Count!=0)throw new InvalidOperationException("Original award display queue did not drain");
            awards.Clear();
            awards.Init(new List<AwardData>{new AwardData{AwardId=103}},false,null,false);
            yield return null;awards.Clear();
            if(host.Merges!=1||Field<Queue<AwardPanelItem>>(awards,"mItemsWaitingShowQueue").Count!=0)
                throw new InvalidOperationException("Original no-merge and clear/reuse behavior differs");
        }
        finally{if(staging)Destroy(staging);if(canvasRoot)Destroy(canvasRoot);}
        yield return null;
    }
}
