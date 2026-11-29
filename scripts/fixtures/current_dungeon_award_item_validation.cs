using System;
using System.Collections;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.BattleResultUI;
using Zjcs.Official.HomeAwardUI;
using Zjcs.Official.ProfessionUI;

public sealed class CurrentDungeonAwardItemRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    sealed class Manager:ICurrentBattleAwardIconHost
    {
        public int Calls;public HomeAwardIcon Icon;public GameObject Prefab;
        public HomeAwardIcon InstantiateAward(Transform parent,AwardData data,Action<HomeAwardIcon,AwardData> initializeIcon,bool autoTransition,bool isSelf)
        {
            Calls++;if(!autoTransition)throw new InvalidOperationException("Original award transition flag differs");
            Icon=UnityEngine.Object.Instantiate(Prefab,parent,false).GetComponent<HomeAwardIcon>();
            Icon.Init(data,initializeIcon,autoTransition,isSelf);return Icon;
        }
    }
    static T Field<T>(object owner,string name)=>(T)owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner);
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current award-row initialization: "+reason);}
    IEnumerator Start()
    {
        var checks=Check();while(true){bool next;try{next=checks.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return checks.Current;}
        Completed?.Invoke(errors==0?null:"Unity errors: "+errors);
    }
    IEnumerator Check()
    {
        var staging=new GameObject("Inactive current award row");staging.SetActive(false);
        var root=Instantiate(Resources.Load<GameObject>("Dungeons/UI/AwardPanelItem"),staging.transform,false);
        var row=root.GetComponent<AwardPanelItem>();row.Hide();
        var manager=new Manager{Prefab=Resources.Load<GameObject>("Dungeons/UI/ItemAwardIcon")};row.ItemIconManager=manager;
        root.transform.SetParent(transform,false);root.SetActive(true);
        var first=new AwardData{AwardId=50,Amount=7};Action<HomeAwardIcon,AwardData> firstInit=(_,__)=>{};
        row.Init(first,firstInit,false);
        Require(manager.Calls==1&&manager.Icon&&!manager.Icon.gameObject.activeInHierarchy,"native hidden anchor initializes without activating its icon");
        Require(ReferenceEquals(Field<AwardData>(manager.Icon,"mAwardData"),first)&&ReferenceEquals(Field<Action<HomeAwardIcon,AwardData>>(manager.Icon,"mInitItemIcon"),firstInit)&&!Field<bool>(manager.Icon,"mIsSelf"),"first item retains actual data, callback and preview ownership");
        var second=new AwardData{AwardId=50,Amount=9};Action<HomeAwardIcon,AwardData> secondInit=(_,__)=>{};
        var icon=manager.Icon;row.Init(second,secondInit);
        Require(manager.Calls==1&&manager.Icon==icon&&ReferenceEquals(Field<AwardData>(icon,"mAwardData"),second)&&ReferenceEquals(Field<Action<HomeAwardIcon,AwardData>>(icon,"mInitItemIcon"),secondInit)&&Field<bool>(icon,"mIsSelf"),"reuse reinitializes the same actual icon with the default local ownership");
        root.SetActive(false);yield return null;
        Require(!(bool)typeof(UIBase).GetField("_Inited",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(icon),"original row disable clears its actual item initializer");
        root.SetActive(true);row.Init(first,null,false);Require(manager.Calls==1&&ReferenceEquals(Field<AwardData>(icon,"mAwardData"),first),"disabled row reuses its managed icon");
        root.SetActive(false);Destroy(root);Destroy(staging);yield return null;
        Debug.Log("CURRENT_AWARD_ROW_INITIALIZATION_PASSED full current row, native hidden anchor, first creation, data/callback/ownership arguments, actual HomeAwardIcon reinitialization, disable cleanup and reuse. Complete item services and full live settlement rendering remain separate.");
    }
}
