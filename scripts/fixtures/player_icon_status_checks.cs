using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.TeamUI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativePlayerIconStatus;
using InfoFixture=Zjcs.Editor.ProfessionUI.ProfessionPlayerInfoValidation;
using Object=UnityEngine.Object;

public static class PlayerIconStatusChecks
{
    static void Need(bool value,string message){if(!value)throw new InvalidOperationException("Current status icon: "+message);}
    static object Get(object owner,string name)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).GetValue(owner);
    static void Field(object owner,string name,object value)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic).SetValue(owner,value);
    static void Set(object owner,string name,object value)=>NativeMap14SharedPrefabs.Set(owner,name,value);
    public static IEnumerator Verify(NativeMap14SharedAssemblies shared)
    {
        var type=shared.CommonType("CharacterLiteStatusInfo");var original=Activator.CreateInstance(type);
        var target=Activator.CreateInstance(shared.CommonType("PlayerTargetData"),new object[]{1L});Set(original,"TargetData",target);
        Set(original,"Online",true);Set(original,"HpPercentBase",1.5f);Set(original,"MapClassIdList",new List<int>{10});
        var info=new NativePlayerIconStatusInfo(shared,original);
        Need(ReferenceEquals(info.Original,original)&&info.Id==1&&info.Online&&!info.IsHpRecovering()&&info.HpPercent==1.5f,
            "actual original identity and unclamped HP while a map list is nonempty");
        var timeType=shared.CommonType("TimeManager");var clock=timeType.GetProperty("Instance").GetValue(null);
        DateTime Now()=>(DateTime)timeType.GetMethod("GetDateTime").Invoke(clock,new object[]{DateTimeKind.Utc});
        Set(original,"MapClassIdList",null);Set(original,"Time",Now().AddHours(1));Set(original,"HpPercentBase",.3f);Set(original,"HpRecoverSpd",100d);
        Need(info.IsHpRecovering()&&info.HpPercent==.3f,"original clock clamps future elapsed time before recovery");
        Set(original,"Time",Now().AddSeconds(-2));Set(original,"HpRecoverSpd",.1d);
        Need(info.HpPercent>=.5f&&info.HpPercent<.6f,"original elapsed-time recovery formula uses the actual local shared clock");
        Set(original,"HpPercentBase",2f);Need(info.HpPercent==1,"original recovery upper cap");
        Set(original,"HpPercentBase",.1f);Set(original,"HpRecoverSpd",-1d);Need(info.HpPercent<0,"original recovery does not add a lower clamp");
        bool rejected=false;try{new NativePlayerIconStatusInfo(shared,new object());}catch(ArgumentException){rejected=true;}
        Need(rejected,"a lookalike status cannot replace original shared data");
        Set(original,"MapClassIdList",new List<int>{10});Set(original,"HpPercentBase",.25f);Set(original,"HpRecoverSpd",0d);
        var root=new GameObject("Original status ownership");root.SetActive(false);
        var popup=root.AddComponent<WorldPopupWindow>();
        var status=root.AddComponent<PlayerIconStatus>();Need(status.PlayerId==0,"null target retains original failed-player-cast result");
        var ports=new Ports{Info=info};status.Configure(ports);
        var ui=root.AddComponent<PlayerInfoUI>();ui.mStateSwitcher=WorldStateSwitcher<ActorTargetType>.FromBindings(root,Array.Empty<IWorldStateConfig>());
        Field(ui,"mIsMyselfSwitcher",WorldStateSwitcher<bool>.FromBindings(root,Array.Empty<IWorldStateConfig>()));
        var me=root.AddComponent<PlayerIconMe>();me.InfoUI=ui;
        var selector=root.AddComponent<TeamPlayerIcon>();selector.myIconMe=me;
        Field(selector,"mIsSelfSwitcher",WorldStateSwitcher<bool>.FromBindings(root,Array.Empty<IWorldStateConfig>()));
        selector.Configure(ports);selector.Init(new InfoFixture.Target{Id=1});status.myIcon=selector;
        var contents=new GameObject("Original status content");contents.transform.SetParent(root.transform,false);status.myContents=new[]{contents};
        status.myOnlineGo=new GameObject("Online flag");status.myOnlineGo.transform.SetParent(contents.transform,false);
        status.myOfflineGo=new GameObject("Offline flag");status.myOfflineGo.transform.SetParent(contents.transform,false);
        var sliderObject=new GameObject("UGUI source HP",typeof(RectTransform),typeof(Slider));sliderObject.transform.SetParent(contents.transform,false);status.myHpSlider=sliderObject.GetComponent<Slider>();
        var bar=new GameObject("Sprite source HP");bar.transform.SetParent(contents.transform,false);bar.layer=31;
        var renderer=bar.AddComponent<SpriteRenderer>();renderer.drawMode=SpriteDrawMode.Sliced;renderer.color=Color.green;
        renderer.sprite=Sprite.Create(Texture2D.whiteTexture,new Rect(0,0,Texture2D.whiteTexture.width,Texture2D.whiteTexture.height),new Vector2(0,.5f),1,0,SpriteMeshType.FullRect);
        var sprite=renderer.sprite;renderer.size=new Vector2(4,.5f);
        var spriteSlider=bar.AddComponent<Zjcs.Official.TeamUI.SpriteSlider>();spriteSlider.myRenderer=renderer;spriteSlider.myMaxSizeX=4;
        status.myHpSpriteSlider=spriteSlider;
        status.Init(new Target{Id=1});Need(ports.Subscribes==0&&!status.myInitFinished,"inactive source initialization defers subscription");
        root.SetActive(true);yield return null;
        Need(popup.IsVisible&&((ITeamIconStatus)status).IsVisible&&ports.Subscribes==1&&ports.LastImmediately&&status.myInitFinished,
            "source popup activeSelf visibility and immediate status subscription");
        Need(status.myOnlineGo.activeSelf&&!status.myOfflineGo.activeSelf&&status.myHpSlider.value==.25f&&renderer.size==new Vector2(1,.5f),
            "original online flags and both real slider endpoints");
        Set(original,"HpPercentBase",0f);ports.Emit();Need((int)Get(me,"mStatus")==1,"source zero HP reaches the real selector/self death status");
        Set(original,"HpPercentBase",.25f);ports.Emit();Need((int)Get(me,"mStatus")==0,"positive HP restores the source normal icon status");
        Set(original,"TargetData",Activator.CreateInstance(shared.CommonType("PlayerTargetData"),new object[]{2L}));Set(original,"HpPercentBase",.8f);ports.Emit();
        Need(status.myHpSlider.value==.25f,"different original actor ID is ignored");Set(original,"TargetData",target);
        Set(original,"Online",false);Set(original,"HpPercentBase",1.5f);ports.Emit();
        Need(!status.myOnlineGo.activeSelf&&status.myOfflineGo.activeSelf&&status.myHpSlider.value==1&&renderer.size.x==6,
            "source UGUI clamp and unclamped sprite width remain distinct");
        Set(original,"MapClassIdList",new List<int>());Set(original,"Time",Now().AddHours(1));Set(original,"HpPercentBase",.4f);ports.Emit();
        Need(Get(status,"myHpSliderCoro")!=null&&Mathf.Approximately(renderer.size.x,1.6f),"source recovering coroutine starts with the same live data");
        status.enabled=false;Need(!status.myInitFinished&&!contents.activeSelf&&ports.Lease.Disposed,"source disable hides content and releases the status subscription");
        Set(original,"HpPercentBase",.75f);yield return null;yield return null;
        Need(Mathf.Approximately(renderer.size.x,3f),"source coroutine continues when only the behaviour is disabled");
        Set(original,"HpPercentBase",1f);yield return null;yield return null;Need(Get(status,"myHpSliderCoro")==null,"original coroutine clears its handle after full HP and the final yield");
        status.enabled=true;yield return null;Set(original,"HpPercentBase",.2f);ports.Emit();var oldCoroutine=Get(status,"myHpSliderCoro");
        Set(original,"MapClassIdList",new List<int>{10});Set(original,"HpPercentBase",.6f);ports.Emit();
        Need(oldCoroutine!=null&&ReferenceEquals(Get(status,"myHpSliderCoro"),oldCoroutine)&&status.myHpSlider.value==.6f,
            "source nonrecovering update stops its previous coroutine without clearing the stale handle");
        var parent=new GameObject("Inactive popup parent");parent.SetActive(false);root.transform.SetParent(parent.transform,false);
        Need(popup.IsVisible&&!root.activeInHierarchy,"original popup visibility uses activeSelf even under an inactive parent");
        root.transform.SetParent(null,false);Object.Destroy(parent);yield return null;
        Set(original,"HpPercentBase",.75f);ports.Emit();
        var cameraObject=new GameObject("Status renderer check");var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;
        camera.orthographic=true;camera.orthographicSize=1;camera.transform.position=new Vector3(2,0,-10);camera.cullingMask=1<<31;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;
        var rt=new RenderTexture(256,128,24);camera.targetTexture=rt;camera.Render();var previous=RenderTexture.active;RenderTexture.active=rt;
        var image=new Texture2D(256,128,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,256,128),0,0);image.Apply();RenderTexture.active=previous;
        Need(image.GetPixels32().Count(p=>p.g>100&&p.r<20&&p.b<20)>100,"actual original slider logic changes rendered sprite geometry");
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"player-icon-status-slider.png"),image.EncodeToPNG());
        status.enabled=false;status.Init(new Target{Id=55,Npc=true});int before=ports.Subscribes;status.enabled=true;yield return null;
        Need(status.PlayerId==0&&ports.Subscribes==before&&!status.myInitFinished,"source nonplayer target does not subscribe to player status");
        Object.Destroy(root);Object.Destroy(sprite);Object.Destroy(cameraObject);Object.Destroy(image);Object.Destroy(rt);yield return null;
        ports.PlayerInfoFixture.Cleanup();
        Need(ports.Disposals==ports.Subscribes,"every source subscription owner releases");
        Debug.Log("PLAYER_ICON_STATUS_CHECKS_PASSED");
    }
    sealed class Target:IProfessionInfoTarget
    {
        public long Id;public bool Npc;public ActorTargetType TargetType=>Npc?ActorTargetType.Npc:ActorTargetType.Player;
        public long TargetId=>Id;public long ServerId=>-1;public bool IsNpc=>Npc;public string GetFigurePath(Sex sex)=>null;public bool CheckActorCanAssist(int type)=>true;
    }
    sealed class Lease:IDisposable
    {
        public bool Disposed;readonly Action release;public Lease(Action release){this.release=release;}
        public void Dispose(){if(Disposed)return;Disposed=true;release();}
    }
    sealed class Ports:IPlayerIconStatusServices,ITeamIconServices
    {
        public readonly InfoFixture.Bindings PlayerInfoFixture=new InfoFixture.Bindings();
        public IProfessionPlayerInfoBindings PlayerInfo=>PlayerInfoFixture;
        public long MainPlayerId=>1;public bool ManagerAvailable=>true;public bool MainPlayerAvailable=>true;public bool RelationshipAvailable=>true;
        public bool? TeamPlayerOnline(long id)=>true;
        public event Action<long> TeamPlayerOffline,TeamPlayerOnlineChanged,RelationAdded,RelationRemoved;
        public System.Threading.Tasks.Task<object> GetLiteInfo(IProfessionInfoTarget target,System.Threading.CancellationToken token,bool latest=false)=>throw new NotSupportedException();
        public long LiteInfoId(object value)=>throw new NotSupportedException();
        public System.Threading.Tasks.Task WaitForSeconds(float seconds,System.Threading.CancellationToken token)=>throw new NotSupportedException();
        public System.Threading.Tasks.Task<object> GetPlayerBriefInfo(long id)=>throw new NotSupportedException();
        public void PopupNpc(Component owner,IProfessionInfoNpcTarget target)=>throw new NotSupportedException();
        public void PopupPlayer(Component owner,object brief,int scene,int group)=>throw new NotSupportedException();
        public IPlayerIconLiteStatusInfo Info;public int Subscribes,Disposals;public bool LastImmediately;public Lease Lease;Action<IPlayerIconLiteStatusInfo> callback;
        public IDisposable Subscribe(long id,Action<IPlayerIconLiteStatusInfo> receive,bool immediatelyCall=true)
        {
            Need(id==1,"original exact subscription identity");Subscribes++;LastImmediately=immediatelyCall;callback=receive;
            Lease=new Lease(()=>{Disposals++;callback=null;});if(immediatelyCall)receive(Info);return Lease;
        }
        public bool IsFriend(long id)=>false;public ITeamInviteFriendshipData GetFriendshipData(IProfessionInfoTarget target)=>throw new NotSupportedException();
        public void Emit()=>callback?.Invoke(Info);
    }
}
