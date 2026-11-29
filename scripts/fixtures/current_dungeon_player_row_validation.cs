using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.DungeonImages;
using Zjcs.Official.ProfessionUI;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonPlayerRowRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    sealed class SoundBoundary:IProfessionSoundHost,IProfessionSoundObjectHost
    {
        public readonly List<uint> Posts=new List<uint>();public readonly HashSet<int> Objects=new HashSet<int>();
        public bool IsInitialized=>true;public float DefaultScalingFactor=>1;
        public uint PostEvent(uint id,GameObject emitter){Posts.Add(id);return(uint)Posts.Count;}
        public int RegisterGameObject(GameObject emitter,string name){Objects.Add(emitter.GetInstanceID());return 1;}
        public void SetObjectPosition(GameObject emitter,Vector3 position,Vector3 forward,Vector3 up){}
        public void InitializeEmptyEnvironment(GameObject emitter,Collider source){Require(!source,"native UI has no environment collider");}
        public void UpdateEmptyEnvironment(GameObject emitter,Vector3 position){}
        public void SetDefaultListeners(GameObject emitter){}
        public void SetScalingFactor(GameObject emitter,float factor){}
        public void UnregisterGameObject(GameObject emitter){Objects.Remove(emitter.GetInstanceID());}
    }
    sealed class HpBoundary:Zjcs.Official.TeamUI.ITeamPlayerHpServices
    {
        public bool MainPlayerAvailable=>true;public bool ManagerAvailable=>true;public int MapCount=>0;
        public float HpPercent{get;private set;}=.75f;public SafeAction OnPlayerUpdate{get;}=new SafeAction();
        public event Action<float> HpUpdated;
        public void Set(float value){HpPercent=value;HpUpdated?.Invoke(value);}
    }
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string reason){if(!value)throw new InvalidOperationException("Current player row: "+reason);}
    static T Field<T>(object owner,string field)=>(T)owner.GetType().GetField(field,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner);
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");var previousSound=OfficialWwiseEvent.Host;var sound=new SoundBoundary();OfficialWwiseEvent.Host=sound;
        var camera=new GameObject("Current player-row camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var target=new RenderTexture(720,1280,24);camera.targetTexture=target;
        var canvas=new GameObject("Current native player row canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var staging=new GameObject("Inactive current player-row staging");staging.SetActive(false);
        var root=Object.Instantiate(Resources.Load<GameObject>(DailyDungeonResultPlayerRowAdapter.ResourcePath),staging.transform,false);var view=root.GetComponent<DailyDungeonResultPlayerRowAdapter>();
        var hpService=new HpBoundary();foreach(var hp in root.GetComponentsInChildren<Zjcs.Official.TeamUI.TeamPlayerUIBase>(true))hp.Configure(hpService);
        using(var binder=new DailyDungeonUiBindingModule(Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic")))
        {
            binder.Apply(root,"DailyDungeonEndPanelItem");view.SetNativePlayerName("本地玩家");
            view.PlayerNameStateSwitcher.SetState(false);Require(Vector4.Distance(view.NameText.Color,new Color(.8862745f,.8862745f,.8862745f,1))<.0001f,"original other-name color");
            view.SetNativePlayerName("本地玩家");Require(Vector4.Distance(view.NameText.Color,new Color(.7960785f,.8117648f,.3803922f,1))<.0001f,"original self-name color");
            // Profile portrait generation and playable/audio payloads stay at explicit host boundaries.
            // The complete native hierarchy remains enabled; the local host hides online thumbs-up controls.
            Field<Zjcs.Official.BattleResultUI.FightThumbsUpUI>(view,"mFightThumbsUpUI").gameObject.SetActive(false);
            int openEffects=0,gradeEffects=0,opened=0;var starts=new List<string>();
            view.ConfigureNativeChest(DailyDungeonChestCatalog.Load(),2,go=>openEffects++,go=>gradeEffects++,()=>opened++);
            var originalStart=view.ChestUI.AnimSequence.OnAnimStart;view.ChestUI.AnimSequence.OnAnimStart=name=>{starts.Add(name);originalStart(name);};
            root.transform.SetParent(canvas.transform,false);var rect=(RectTransform)root.transform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=(rect.pivot-new Vector2(.5f,.5f))*rect.rect.size;root.SetActive(true);yield return null;yield return null;
            view.NameText.Refresh();Require(view.NameText.Text=="本地玩家","actual name survives activation and language refresh");
            var hpWidget=root.GetComponentInChildren<Zjcs.Official.TeamUI.TeamPlayerIconMeHpSliderNormal>(true);
            Require(Mathf.Abs(hpWidget.HpSlider.value-.75f)<.0001f,"actual original HP widget reads its bound player state");
            hpService.Set(.5f);Require(Mathf.Abs(hpWidget.HpSlider.value-.5f)<.0001f,"actual native HP widget handles health updates");
            Require(starts.Count==0,"original chest sequence waits for opening request");Capture(camera,target,Path.Combine(work,"current-dungeon-player-row-closed.png"));
            view.ChestUI.OpenChest();Require(openEffects==1,"local source opening effect fires immediately after sequence request");
            float deadline=Time.realtimeSinceStartup+8;while(!starts.Contains("open_loop")&&Time.realtimeSinceStartup<deadline)yield return null;
            Require(starts.SequenceEqual(new[]{"close_loop","open_01","open_loop"})&&gradeEffects==1&&opened==1,"original chest order and one completion callback");
            var rootAwards=Field<RectTransform>(view,"mAwardSlotRoot");var scroll=Field<DailyDungeonAwardAutoScroll>(view,"mAwardAutoScroll");
            foreach(int count in new[]{2,5})
            {
                var slots=new List<DailyDungeonResultAwardSlotAdapter>();
                for(int i=0;i<count;i++)
                {
                    var slot=view.CreateNativeAwardSlot();slots.Add(slot);binder.Apply(slot.gameObject,"DailyDungeonEndPaneAwardlItem");
                    var icon=Object.Instantiate(Resources.Load<GameObject>(DailyDungeonResultItemIconAdapter.ResourcePath),slot.IconSlot,false);binder.Apply(icon,"ItemIcon");
                    icon.AddComponent<DailyDungeonResultItemIconAdapter>().ConfigureVisuals(OfficialDungeonResultGradeCatalog.Find(5),null,1,42+i,true);slot.AwardGo.SetActive(false);
                }
                int effects=0;foreach(var slot in slots)slot.PlayOpenEffect=()=>effects++;
                yield return view.ShowNativeAwardSlots(slots);
                float revealDeadline=Time.realtimeSinceStartup+3;while(effects<count&&Time.realtimeSinceStartup<revealDeadline)yield return null;
                Require(slots.All(slot=>slot.AwardGo.activeSelf)&&effects==count,"actual staggered native slots and original animation events "+count);
                if(count==2)Require(!Field<ScrollRect>(scroll,"mScrollRect").vertical,"source small count locks drag");
                Capture(camera,target,Path.Combine(work,"current-dungeon-player-row-awards-"+count+".png"));
                foreach(var slot in slots){slot.OnGameObjectPoolReset();Object.Destroy(slot.gameObject);}yield return null;
            }
            foreach(var player in root.GetComponentsInChildren<Zjcs.Official.ProfessionUI.AnimationSoundPlayer>(true))
            {
                var events=Field<List<OfficialWwiseEvent>>(player,"mEvents");int before=sound.Posts.Count;player.PostEvent(0);Require(sound.Posts.Count==before+1&&sound.Posts.Last()==events[0].Id,"original animation sound posts its exact current event ID");
            }
            root.SetActive(false);Object.Destroy(root);yield return null;
        }
        OfficialWwiseEvent.Host=previousSound;Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(target);yield return null;
        Require(errors==0,"runtime errors");Debug.Log("Current native result player row passed: complete hierarchy and typed original fields, native name/color states, current chest actor and original sequence callbacks, actual generic slot creation, staggered 2/5 award displays, drag threshold, animation sound event IDs and three renders. Item/profile/effect/audio payload services remain explicit external inputs.");
    }
    static void Capture(Camera camera,RenderTexture target,string path)
    {
        Canvas.ForceUpdateCanvases();var previous=RenderTexture.active;camera.Render();RenderTexture.active=target;var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
        var colors=pixels.GetPixels32();var bg=colors[0];File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
        Require(colors.Count(c=>Math.Abs(c.r-bg.r)+Math.Abs(c.g-bg.g)+Math.Abs(c.b-bg.b)>60)>1000,"current native row renders");
    }
}
