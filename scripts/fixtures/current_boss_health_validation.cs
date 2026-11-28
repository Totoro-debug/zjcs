using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Official.BattleBossUI;
using Zjcs.Official.SystemMessages;
using Zjcs.Presentation.Combat;
using Zjcs.Offline.Progression;
using Object=UnityEngine.Object;
using NativeBar=Zjcs.Official.BattleBossUI.FightBossHpAndShieldBar;
using ReferenceBar=OriginalBossHealthReference.FightBossHpAndShieldBar;

namespace OriginalBossHealthReference
{
    public sealed class LevelComponent { public uint Level=50; }
    public sealed class FightRoleMonsterComponent { public int MonsterId=3803; }
    public sealed class StageInfo { public int MonsterGroupNo=1; }
    public sealed class IFightRootProxy { public StageInfo StageInfo=new StageInfo(); }
    public sealed class Group { public int HpPliesId=1; }
    public sealed class PliesInfo { public int Plies; }
    public sealed class Groups { public Group GetInfo(int monster,int group)=>new Group(); }
    public sealed class Layers
    {
        public int Value;
        public void TryGetInfo(int id,int level,out PliesInfo result) { result=new PliesInfo{Plies=Value}; }
    }
    public sealed class Parsers
    {
        public static Parsers Instance=new Parsers();
        public Groups MonsterGroupInfoParser=new Groups();
        public Layers MonsterHpPliesInfoParser=new Layers();
    }
    public sealed class FightRoleFightComponent:IBossHealthSource
    {
        readonly IBossHealthSource source;
        public FightRoleFightComponent(IBossHealthSource source){this.source=source;}
        public long Hp=>source.Hp;public long LastMaxHp=>source.LastMaxHp;public int MaxHpPlies=>source.MaxHpPlies;
        public IReadOnlyDictionary<long,BossShieldStatus> StatusCompDict=>source.StatusCompDict;
        public BossShieldValueEvent OnShieldValueUpdate=>source.OnShieldValueUpdate;
        public event Action<IBossHealthSource,long> OnHpUpdate {add{source.OnHpUpdate+=value;}remove{source.OnHpUpdate-=value;}}
        public event Action<IBossHealthSource,long> OnMaxHpUpdate {add{source.OnMaxHpUpdate+=value;}remove{source.OnMaxHpUpdate-=value;}}
        public T GetComponent<T>() where T:class
            =>(typeof(T)==typeof(LevelComponent)?(object)new LevelComponent():new FightRoleMonsterComponent()) as T;
    }
}

public sealed class CurrentBossHealthValidationRunner:MonoBehaviour
{
    public Action<string> Completed;
    string errors;
    void Log(string message,string stack,LogType kind)
    {if(kind==LogType.Error || kind==LogType.Exception || kind==LogType.Assert)errors=message+"\n"+stack;}
    IEnumerator Start()
    {
        Application.logMessageReceived+=Log;var steps=Check();string failure=null;
        while(true)
        {
            bool more=false;object next=null;
            try{more=steps.MoveNext();if(more)next=steps.Current;}catch(Exception error){failure=error.ToString();}
            if(!more || failure!=null)break;
            yield return next;
        }
        (steps as IDisposable)?.Dispose();Application.logMessageReceived-=Log;Completed(failure??errors);
    }
    static void Require(bool value,string detail){if(!value)throw new InvalidOperationException(detail);}
    static void Same(NativeBar actual,ReferenceBar expected,string detail)
    {
        Image[] a={actual.TopImg,actual.CenterImg,actual.BottomImg};Image[] b={expected.TopImg,expected.CenterImg,expected.BottomImg};
        for(int i=0;i<a.Length;i++)
            Require(a[i].gameObject.activeSelf==b[i].gameObject.activeSelf && a[i].sprite==b[i].sprite
                && a[i].color==b[i].color && Math.Abs(a[i].fillAmount-b[i].fillAmount)<.000001f,
                "Original Boss bar differs: "+detail+" / image "+i);
        Require(actual.CurrentCountText.gameObject.activeSelf==expected.CurrentCountText.gameObject.activeSelf
            && actual.CurrentCountText.GetComponent<TMP_Text>().text==expected.CurrentCountText.GetComponent<TMP_Text>().text,
            "Original remaining-layer label differs: "+detail);
    }
    static FightBattleStatusState Shield(int id,long value,FightBattleShieldKind kind=FightBattleShieldKind.Persistent)
        =>new FightBattleStatusState{InstanceId=id,ShieldKind=kind,ShieldValue=value,ShieldRemainValue=value,ShieldInitialized=true};
    IEnumerator Check()
    {
        var canvas=new GameObject("Native Boss health differential canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler));
        var cameraObject=new GameObject("Native Boss health raster camera",typeof(Camera));
        var target=new RenderTexture(720,1280,24);GameObject original=null;SystemMessageFontBinding originalFonts=null;
        try
        {
            var sourceFont=Resources.Load<GameObject>("Combat/Boss/HpAndShieldBar").GetComponentInChildren<TMP_Text>(true).font;
            var sourceAtlas=sourceFont.atlasTexture;var sourcePixels=sourceAtlas.GetRawTextureData<byte>().ToArray();
            var camera=cameraObject.GetComponent<Camera>();camera.enabled=false;camera.orthographic=true;camera.targetTexture=target;
            camera.transform.position=new Vector3(0,0,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.05f,.07f,.09f);
            var surface=canvas.GetComponent<Canvas>();surface.renderMode=RenderMode.ScreenSpaceCamera;surface.worldCamera=camera;surface.planeDistance=1;
            var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,1920);
            var actual=OfficialBattleNativeBossHealth.Mount(canvas.transform);var bar=actual.Bar;
            Require(sourceAtlas.GetRawTextureData<byte>().SequenceEqual(sourcePixels),"Source atlas remains unchanged during native mount");
            Require(bar.CurrentCountText.GetComponent<TMP_Text>().font.atlasTexture!=sourceAtlas,
                "Dynamic Boss glyphs use an owned primary atlas cache");
            Require(bar!=null && actual.GetComponentsInChildren<Transform>(true).Length==5 && bar.HpSprites.Length==5
                && bar.ShieldColors.Length==2 && bar.MoveSpeed==.1f,"Complete current native Boss subtree and bindings");
            var referenceStaging=new GameObject("Original Boss reference injection");referenceStaging.SetActive(false);referenceStaging.transform.SetParent(canvas.transform,false);
            original=Object.Instantiate(Resources.Load<GameObject>("Combat/Boss/HpAndShieldBar"),referenceStaging.transform,false);
            var template=original.GetComponent<NativeBar>();var reference=original.AddComponent<ReferenceBar>();
            reference.TopImg=template.TopImg;reference.CenterImg=template.CenterImg;reference.BottomImg=template.BottomImg;
            reference.CurrentCountText=template.CurrentCountText;reference.HpSprites=template.HpSprites;reference.ShieldSprite=template.ShieldSprite;
            reference.ShieldColors=template.ShieldColors;reference.EmptyBarSprite=template.EmptyBarSprite;reference.MoveSpeed=template.MoveSpeed;
            Object.Destroy(template);originalFonts=new SystemMessageFontBinding(original);
            OfficialBattleNativeBossHealth.BindLanguage(original);
            typeof(ReferenceBar).GetProperty("mFightRoot",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(reference,new OriginalBossHealthReference.IFightRootProxy());
            original.SetActive(false);
            original.transform.SetParent(canvas.transform,false);Object.Destroy(referenceStaging);
            Require(sourceAtlas.GetRawTextureData<byte>().SequenceEqual(sourcePixels),"Source atlas remains unchanged during original-reference injection");
            int cases=0;
            foreach(int plies in new[]{1,2,4,7})
            {
                var unit=new FightBattleUnitState{Id=200+plies,Hp=1000,MaxHp=1000,LastMaxHp=1000,MaxHpPlies=plies};
                actual.Bind(unit);OriginalBossHealthReference.Parsers.Instance.MonsterHpPliesInfoParser.Value=plies;
                reference.Init(new OriginalBossHealthReference.FightRoleFightComponent(actual));original.SetActive(true);
                yield return null;Same(bar,reference,"initial / "+plies);
                foreach(var sample in new[]{(hp:630L,shield:0L),(hp:400L,shield:100L),(hp:400L,shield:350L),
                    (hp:250L,shield:750L),(hp:100L,shield:1300L),(hp:0L,shield:0L),(hp:1000L,shield:0L)})
                {
                    unit.Hp=sample.hp;unit.Statuses.Clear();unit.Statuses.Add(Shield(1,sample.shield));
                    unit.Statuses.Add(Shield(2,9000,FightBattleShieldKind.Disposable));
                    actual.Bind(unit);
                    for(int frame=0;frame<18;frame++){yield return null;Same(bar,reference,plies+" / "+sample+" / frame "+frame);cases++;}
                }
                actual.gameObject.SetActive(false);original.SetActive(false);unit.Hp=730;
                actual.gameObject.SetActive(true);original.SetActive(true);yield return null;
                Same(bar,reference,"reactivation / "+plies);
                original.SetActive(false);
            }
            original.SetActive(false);
            var portrait=(RectTransform)actual.transform;portrait.anchorMin=portrait.anchorMax=portrait.pivot=new Vector2(.5f,.5f);
            portrait.anchoredPosition=Vector2.zero;portrait.localScale=Vector3.one;
            var rasterUnit=new FightBattleUnitState{Id=999,Hp=630,MaxHp=1000,LastMaxHp=1000,MaxHpPlies=4};
            rasterUnit.Statuses.Add(Shield(3,220));actual.Bind(rasterUnit);yield return null;
            Canvas.ForceUpdateCanvases();camera.Render();var previous=RenderTexture.active;RenderTexture.active=target;
            var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
            try
            {
                pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
                Require(pixels.GetPixels32().Count(p=>p.r>100 || p.g>100 || p.b>100)>300,"Actual native Boss bar raster");
                File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"current-boss-health.png"),pixels.EncodeToPNG());
            }
            finally{RenderTexture.active=previous;Object.Destroy(pixels);}
            Debug.Log("Current native Boss health passed: "+cases+" original-source frame comparisons; all five health/shield states, four layer counts, shield add/remove/filter, reactivation and actual raster.");
            actual.gameObject.SetActive(false);
            var mainCheck=CheckMain(canvas.transform,camera,target);
            try{while(mainCheck.MoveNext())yield return mainCheck.Current;}
            finally{(mainCheck as IDisposable)?.Dispose();}
            Require(sourceAtlas.GetRawTextureData<byte>().SequenceEqual(sourcePixels),
                "Adding native Boss layer glyphs must leave the source atlas bytes unchanged");
        }
        finally
        {
            originalFonts?.Dispose();Object.Destroy(original);Object.Destroy(canvas);Object.Destroy(cameraObject);Object.Destroy(target);
        }
    }

    static IEnumerator CheckMain(Transform parent,Camera camera,RenderTexture target)
    {
        var owner=new GameObject("Actual main HUD Boss health services");
        var player=new OfflinePlayerProgress{Level=5};float multiplier=1;
        OfficialBattleNativeSpeed speed=null;GameObject root=null;
        try
        {
            speed=new OfficialBattleNativeSpeed(owner.transform,1,()=>player,null,id=>id==3005,
                ()=>multiplier,value=>{multiplier=value;speed.NotifySpeedChanged();},()=>{},()=>null);
            var catalog=OfficialBattleHudCatalog.LoadDefault();var view=new OfficialBattleHudView(catalog);
            view.BindNativeSpeed(speed);root=view.Mount(parent,camera);speed.Initialize();
            var state=new FightBattleCheckpoint{StageId=1,MaxRound=14};
            var front=new FightBattleUnitState{Id=2,MonsterId=3803,MonsterType=3,Side=2,Hp=1000,MaxHp=1000,LastMaxHp=1000,MaxHpPlies=4};
            var behind=new FightBattleUnitState{Id=3,MonsterId=3613,MonsterType=3,Side=2,Hp=700,MaxHp=1000,LastMaxHp=1000,MaxHpPlies=7};
            state.Units.Add(front);state.Units.Add(behind);view.RefreshPhase(FightBattlePhase.Play,new OfficialBattleSessionOptions());view.Refresh(state);
            view.RefreshBoss(state,unit=>"Native Boss "+unit.Id,unit=>catalog.FindMonsterPortrait(unit.MonsterId));
            yield return new WaitForSeconds(.8f);
            var bars=root.GetComponentsInChildren<OfficialBattleNativeBossHealth>(true);
            Require(bars.Length==2 && bars.All(b=>b.Bar!=null && b.Bar.HpSprites.Length==5),"Both actual main HUD Boss slots mount the full native bars");
            var selected=bars.Single(b=>b.transform.parent.name=="FrontItem");
            Require(selected.Hp==front.Hp && selected.LastMaxHp==front.LastMaxHp && selected.MaxHpPlies==4,"The live front Boss bar reads the actual battle unit");
            front.Hp=315;front.Statuses.Add(Shield(500,210));view.RefreshBoss(state,unit=>"Native Boss "+unit.Id,unit=>catalog.FindMonsterPortrait(unit.MonsterId));
            for(int i=0;i<24;i++){view.Tick(1/60f);yield return null;}
            Require((long)typeof(NativeBar).GetField("mHp",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(selected.Bar)==315
                && (long)typeof(NativeBar).GetField("mShield",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(selected.Bar)==210,
                "Actual main HUD HP and persistent shield changes reach the original client driver");
            var viewport=new Vector3[4];((RectTransform)selected.transform).GetWorldCorners(viewport);
            Require(viewport.Select(camera.WorldToViewportPoint).All(p=>p.x>=0 && p.x<=1 && p.y>=0 && p.y<=1),"The complete original front Boss bar stays inside the main viewport");
            Canvas.ForceUpdateCanvases();camera.Render();var prior=RenderTexture.active;RenderTexture.active=target;
            var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
            try{pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"current-native-boss-main-hud.png"),pixels.EncodeToPNG());}
            finally{RenderTexture.active=prior;Object.Destroy(pixels);}
            view.RefreshBoss(new FightBattleCheckpoint());yield return null;
            front.Hp=830;front.Statuses.Clear();view.RefreshBoss(state);yield return null;
            Require(selected.Hp==830 && (long)typeof(NativeBar).GetField("mShield",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(selected.Bar)==0,
                "Native Boss bar reactivation reads the latest real health and clears ended shields");
            behind.Hp=0;view.RefreshBoss(state);yield return null;
            Require(bars.Count(b=>b.gameObject.activeInHierarchy)==1,"The removed second Boss leaves exactly one native bar active");
            Debug.Log("Production native Boss health passed: both actual main HUD slots, real unit/shield updates, native viewport/raster, hide/reactivate and removal.");
        }
        finally{speed?.Dispose();Object.Destroy(root);Object.Destroy(owner);}
    }
}
