using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.BattleBgm;
using Zjcs.Official.WorldUI;
using Zjcs.Official.WorldWindowBgm;
using Zjcs.Offline.BattleNativePlayables;

public sealed class CurrentDungeonNativeMusicRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current native settlement music: "+reason);}
    static uint[] Playing(GameObject emitter)
    {
        var ids=new uint[64];uint count=(uint)ids.Length;
        Require(AkSoundEngine.GetPlayingIDsFromGameObject(AkSoundEngine.GetAkGameObjectID(emitter),ref count,ids)==AKRESULT.AK_Success,"query native emitter");
        return ids.Take((int)count).ToArray();
    }
    static bool HasEvent(GameObject emitter,uint id)=>Playing(emitter).Any(playing=>AkSoundEngine.GetEventIDFromPlayingID(playing)==id);
    static BgmEventConfig Config(PopupWindowBgmController controller)=>(BgmEventConfig)typeof(PopupWindowBgmController).GetField("mBgmConfig",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(controller);
    IEnumerator Start()
    {
        var checks=Check();while(true){bool next;try{next=checks.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return checks.Current;}
        Completed?.Invoke(errors==0?null:"Unity errors: "+errors);
    }
    IEnumerator Check()
    {
        var staging=new GameObject("Inactive current native settlement graph");staging.SetActive(false);
        var root=Instantiate(Resources.Load<GameObject>("Dungeons/UI/GameEndPanelDailyDungeon"),staging.transform,false);
        var source=root.GetComponentInChildren<PopupWindowBgmController>(true);
        Require(source!=null,"current prefab contains the original music controller");var config=Config(source);
        Require(config.PlayEvent.Id==414602257u&&config.ResumeEvent.Id==414602257u&&config.StopEvent.Id==1666017479u&&config.PauseEvent.Id==1666017479u,"exact current native config");
        var camera=new GameObject("Local music camera");
        using(var battle=OfflineBattleWwiseRuntime.Acquire(camera.transform,1000))
        {
            battle.PlayMusic();yield return new WaitForSecondsRealtime(.25f);
            var manager=OfflineBattleWwiseRuntime.WindowMusicManager();
            Require(ReferenceEquals(manager,OfflineBattleWwiseRuntime.WindowMusicManager()),"one shared battle/window manager");
            var provider=FindObjectOfType<BgmGameObject>().gameObject;
            var listener=provider.GetComponent<global::AkAudioListener>();
            Require(provider.GetComponent<global::AkGameObj>()&&listener&&listener.isActiveAndEnabled&&!listener.isDefaultListener,"original dedicated emitter and listener lifecycle");
            var background=Resources.Load<GameBgmConfig>("Combat/Wwise/Bgm/Configs/GameBgmConfig").BgmEventConfig.PlayEvent.Id;
            Require(HasEvent(provider,background),"actual underlying battle event plays");
            // Isolate this controller's actual source config; the other main-window
            // services are validated by their own complete native flow checks.
            var windowRoot=new GameObject("Current settlement popup music",typeof(RectTransform),typeof(Canvas));windowRoot.SetActive(false);
            var window=windowRoot.AddComponent<WorldPopupWindow>();window.WindowName="GameEndPanelDailyDungeon";
            var controller=windowRoot.AddComponent<PopupWindowBgmController>();controller.BgmManager=manager;
            typeof(PopupWindowBgmController).GetField("mBgmConfig",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(controller,config);
            windowRoot.SetActive(true);window.Show();yield return new WaitForSecondsRealtime(.2f);
            Require(FindObjectsOfType<BgmGameObject>().Length==1,"popup reuses the existing dedicated emitter");
            Require(HasEvent(provider,414602257u),"current Battle_Success_2_Play reaches native bank");
            window.Hide(null);yield return new WaitForSecondsRealtime(.5f);
            Require(!HasEvent(provider,414602257u)&&HasEvent(provider,background),"hide stops result and resumes battle");
            windowRoot.SetActive(true);window.Show();yield return new WaitForSecondsRealtime(.2f);Require(HasEvent(provider,414602257u),"reuse plays native event");
            Destroy(windowRoot);yield return new WaitForSecondsRealtime(.5f);
            Require(!HasEvent(provider,414602257u)&&HasEvent(provider,background),"visible destroy disposes native handle and restores battle");
            Require(errors==0,"no native or Unity errors");
        }
        Destroy(camera);Destroy(root);Destroy(staging);yield return null;
        var runtime=FindObjectOfType<OfflineBattleWwiseRuntime>();if(runtime)Destroy(runtime.gameObject);yield return null;
        Require(!AkSoundEngine.IsInitialized(),"owned native engine disposed");
        Debug.Log("CURRENT_NATIVE_SETTLEMENT_MUSIC_PASSED current bank payload, exact source event IDs, original popup controller, one shared engine/emitter/stack, battle restoration, reuse and hide/destroy disposal.");
    }
}
