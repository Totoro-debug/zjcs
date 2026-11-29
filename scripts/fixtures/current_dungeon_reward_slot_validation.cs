using System;
using System.Collections;
using System.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonRewardSlotRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current reward slot: "+message);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        var staging=new GameObject("Inactive native award-slot staging");staging.SetActive(false);
        var root=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/DailyDungeonEndPaneAwardlItem"),staging.transform,false);
        var view=root.GetComponent<DailyDungeonResultAwardSlotAdapter>();
        Type languageType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        using(var binding=(IDisposable)Activator.CreateInstance(languageType,new object[]{Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic")}))
            languageType.GetMethod("Apply").Invoke(binding,new object[]{root,"DailyDungeonEndPaneAwardlItem"});
        Require(view.IconSlot.name=="ItemGo"&&view.IconSlot.parent==view.AwardGo.transform,"current shared view fields preserve the native slot binding");
        root.transform.SetParent(null,false);root.SetActive(true);view.AwardGo.SetActive(false);
        int opened=0;float started=Time.time;
        view.PlayOpenEffect=()=>{Require(view.AwardGo.activeSelf,"original show precedes open effect");Require(Time.time>=started+.08f,"original opening event is delayed");opened++;};
        view.ShowAward();Require(view.AwardGo.activeSelf&&view.Animation.isPlaying,"show activates the original award content before playing its clip");
        float deadline=Time.time+2;while(opened==0&&Time.time<deadline)yield return null;
        Require(opened==1,"actual legacy animation sends one opening event to the serialized adapter");
        yield return new WaitForSeconds(.3f);Require(opened==1&&view.LoopEffectGo.activeSelf,"original quality loop follows the opening event without duplication");
        view.Animation.Stop();var clip=view.Animation.clip;var alpha=view.IconSlot.GetComponent<CanvasGroup>();Require(alpha,"native item alpha binding");
        foreach(var sample in new[]{(time:0f,scale:2.667186f,alpha:0f,loop:false),(time:.1f,scale:.6866171f,alpha:1f,loop:false),(time:.2f,scale:1f,alpha:1f,loop:true)})
        {
            clip.SampleAnimation(root,sample.time);Require(Vector3.Distance(view.IconSlot.localScale,Vector3.one*sample.scale)<.0001f,"actual imported original scale key at "+sample.time);
            Require(Mathf.Abs(alpha.alpha-sample.alpha)<.0001f&&view.LoopEffectGo.activeSelf==sample.loop,"actual original alpha/loop key at "+sample.time);
        }
        view.OnGameObjectPoolReset();view.OpenAward();Require(opened==1&&view.PlayOpenEffect==null,"pool reset releases external item-icon context");
        view.PlayOpenEffect=()=>opened++;view.OnGameObjectPoolClear();view.OpenAward();Require(opened==1&&view.PlayOpenEffect==null,"pool clear releases external item-icon context");
        Object.Destroy(root);Object.Destroy(staging);yield return null;
        Require(errors==0,"runtime errors");Debug.Log("Current native reward slot passed: complete serialized fields, current shared view bindings, actual show/open event order, original animation scale/alpha/loop keys and pool-context release. This graphics-free container leaves item-icon and complete settlement rendering to their host validation.");
    }
}
