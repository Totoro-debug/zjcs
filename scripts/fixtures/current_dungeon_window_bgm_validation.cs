using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.BattleBgm;
using Zjcs.Official.WorldUI;
using Zjcs.Official.WorldWindowBgm;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonWindowBgmRunner:MonoBehaviour
{
    sealed class Playback:IBgmPlayback
    {
        public readonly List<string> Events=new List<string>();
        public uint PostEvent(string name,GameObject emitter){Events.Add(name);return(uint)Events.Count;}
        public void SetSwitch(string group,string value,GameObject emitter){}
    }
    sealed class Provider:IBgmGameObjectProvider{public GameObject GameObject{get;set;}}
    public Action<string> Completed;int errors;
    readonly List<ScriptableObject> references=new List<ScriptableObject>();
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool ok,string why){if(!ok)throw new InvalidOperationException("Original window BGM: "+why);}
    AK.Wwise.Event Event(string key)
    {
        var reference=ScriptableObject.CreateInstance<WwiseEventReference>();references.Add(reference);
        typeof(WwiseObjectReference).GetField("objectName",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(reference,key);
        return new AK.Wwise.Event{WwiseObjectReference=reference};
    }
    BgmEventConfig Config(string prefix)=>new BgmEventConfig{PlayEvent=Event(prefix+".play"),PauseEvent=Event(prefix+".pause"),ResumeEvent=Event(prefix+".resume"),StopEvent=Event(prefix+".stop")};
    WorldPopupWindow Window(string name,BgmManager manager,BgmEventConfig config)
    {
        var root=new GameObject(name,typeof(RectTransform),typeof(Canvas));root.SetActive(false);
        var window=root.AddComponent<WorldPopupWindow>();window.WindowName=name;
        var node=new GameObject("Original nested music controller");node.transform.SetParent(root.transform,false);
        var controller=node.AddComponent<PopupWindowBgmController>();controller.BgmManager=manager;
        typeof(PopupWindowBgmController).GetField("mBgmConfig",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(controller,config);
        root.SetActive(true);Require(controller.WorldPopupWindow==window,"resolve original parent window");return window;
    }
    IEnumerator Start()
    {
        var checks=Check();while(true){bool next;try{next=checks.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return checks.Current;}
        Completed?.Invoke(errors==0?null:"Unity errors: "+errors);
    }
    IEnumerator Check()
    {
        var playback=new Playback();var manager=new BgmManager(new Provider{GameObject=gameObject},playback);
        var home=manager.Play("local-background",Config("background"));
        var window=Window("GameEndPanelDailyDungeon",manager,Config("result"));
        window.Show();yield return null;
        Require(playback.Events.SequenceEqual(new[]{"background.play","background.pause","result.play"}),"show pauses previous music and plays source config");
        window.Hide(null);yield return null;
        Require(playback.Events.SequenceEqual(new[]{"background.play","background.pause","result.play","result.stop","background.resume"}),"hide stops window music and resumes previous stack entry");
        int before=playback.Events.Count;Object.Destroy(window.gameObject);yield return null;
        Require(playback.Events.Count==before,"destroy after hide does not stop twice");
        var first=Window("first-popup",manager,Config("first"));var second=Window("second-popup",manager,Config("second"));
        first.Show();second.Show();yield return null;
        Require(playback.Events.Skip(before).SequenceEqual(new[]{"background.pause","first.play","first.pause","second.play"}),"multiple original windows share the actual music stack");
        Object.Destroy(second.gameObject);yield return null;
        Require(playback.Events.Skip(before+4).SequenceEqual(new[]{"second.stop","first.resume"}),"destroy visible window disposes its source handle");
        first.Hide(null);yield return null;Object.Destroy(first.gameObject);yield return null;
        Require(playback.Events.Skip(before+6).SequenceEqual(new[]{"first.stop","background.resume"}),"remaining window restores original background");
        home.Dispose();Require(playback.Events.Last()=="background.stop","release background stack handle");
        foreach(var reference in references)Object.Destroy(reference);yield return null;Require(errors==0,"actual popup and original BGM manager lifecycle has no Unity errors");
        Debug.Log("Current window BGM controller passed: full source controller, actual popup events and original manager; event-name conversion, pause/play/stop/resume, nested stack and disposal. Native music-bank playback and full result-window integration remain separate.");
    }
}
