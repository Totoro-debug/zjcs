using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Official.CharacterAppearPlayables;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityViews;
using Zjcs.Official.StoryAttachment;
using Zjcs.Official.StoryPlayables;
using Zjcs.Official.StorySourceFade;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.World.Map13EntityFadeHandlers;
using Zjcs.Offline.World.MainlineStoryPlayables;
using Zjcs.Offline.World.NativeCharacterAppearPlayables;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Zjcs.Offline.World.NativeMap14SharedViews;
using Object=UnityEngine.Object;

public class CharacterAppearBlockerProbe:DispatchProxy
{
    public bool Blocked=true;
    protected override object Invoke(MethodInfo targetMethod,object[] args)
    {if(targetMethod.Name=="IsBlock")return Blocked;throw new NotSupportedException(targetMethod.Name);}
}
public static class CharacterAppearHandlerChecks
{
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Original character appearance: "+reason);}
    static object Get(object owner,string name)=>NativeMap14SharedPrefabs.Get(owner,name);
    static void Field(object owner,string name,object value)
    {
        for(var type=owner.GetType();type!=null;type=type.BaseType){var field=type.GetField(name,BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance|BindingFlags.DeclaredOnly);if(field!=null){field.SetValue(owner,value);return;}}
        throw new MissingFieldException(name);
    }
    sealed class Support:IECPlayableSupporter,IServiceProvider,IProfessionSoundHost
    {
        public NativeMap14SharedViewEntity View;
        public NativeCharacterAppearBindings Scene;
        public MainlineStoryPlayableScope Scope;
        public int Plays,Sounds;public MyPlayable Last;
        public IClientVisibilitySupporter ClientVisibilitySupporter=>null;
        public IEntityFadeAnimationSupporter EntityFadeAnimationSupporter{get;set;}
        public ECViewEntityData EcEntity=>View;
        public GameObject Source{get;set;}
        public bool IsNewEntity=>true;
        public T GetComponent<T>()=>View.GetComponent<T>();
        public T GetECView<T>() where T:ECViewBase=>throw new NotSupportedException();
        public MyPlayable PlayPlayable(GameObject prefab,GameObject source,GameObject target)
        {Need(source==Source&&target==Source,"exact original source and target");Plays++;return Last=Scope.Play(prefab,source,target);}
        public object GetService(Type type)=>type==typeof(ICharacterAppearScene)?Scene:null;
        public uint PostEvent(uint id,GameObject emitter){Need(id!=0&&emitter,"original sound event and emitter");Sounds++;return (uint)Sounds;}
    }
    public static IEnumerator Verify(MainlineSharedWorld world)
    {
        using var view=new NativeMap14SharedViewEntity(world.Assemblies,world.ClientCharacter);
        var panel=new Map13LoadingPanelState{SplashStatus=SplashStatus.Showing};var binding=new NativeCharacterAppearBindings(world.Assemblies,()=>panel);binding.Bind(view);binding.Bind(view);
        var state=view.GetComponent<ICharacterAppearState>();Need(state!=null&&state.IsWorldCharacter&&state.PlayerId==binding.MainPlayerId&&binding.MainPlayerId==731,"same original shared character and main player");Need(!state.IsAppearPlayableBlocked(),"original world blocker query begins clear");
        var original=world.ClientCharacter.GetType().GetMethod("GetComponent",new[]{typeof(Type)}).Invoke(world.ClientCharacter,new[]{world.Assemblies.CommonType("WorldMapCharacterComponent")});
        var source=new GameObject("Original character appearance source");source.SetActive(false);var fades=source.AddComponent<SpriteRendererList>();fades.mySpriteList=new List<SpriteRenderer>();fades.FadeInCompleteActiveGO=new List<GameObject>();Field(fades,"mFordingSpriteList",new List<FordingSpriteRenderer>());
        var attachment=source.AddComponent<AttachAgent>();attachment.myBoneNameList.Add("");attachment.myBoneList.Add(source.transform);attachment.Init();
        var scope=MainlineStoryPlayableScope.AttachTo(source);var support=new Support{View=view,Scene=binding,Scope=scope,Source=source,EntityFadeAnimationSupporter=new EntityFadeAnimationSupporter(fades)};
        var prefab=Resources.Load<GameObject>("Map10/Native/PlayerPlayables/player_enter_playable");Need(prefab&&prefab.GetComponentsInChildren<Transform>(true).All(t=>t.GetComponents<Component>().All(c=>c)),"complete original entry prefab with all source components");
        var handler=new ECCharacterAppearPlayableHandler();Field(handler,"mAppearPlayable",prefab);handler.Init(support,support);source.SetActive(true);int events=0;fades.OnFadeOutStart+=()=>events++;fades.OnFadeOutCompleted+=()=>events++;fades.OnFadeInStart+=()=>events++;fades.OnFadeInCompleted+=()=>events++;
        // The source blocker query runs on the actual shared list and method.
        var create=typeof(DispatchProxy).GetMethods().Single(m=>m.Name=="Create"&&m.IsGenericMethodDefinition&&m.GetGenericArguments().Length==2);var blocker=create.MakeGenericMethod(world.Assemblies.CommonType("IECCharacterAppearPlayableBlocker"),typeof(CharacterAppearBlockerProbe)).Invoke(null,null);var probe=(CharacterAppearBlockerProbe)blocker;
        var registration=(IDisposable)original.GetType().GetMethod("RegisterAppearPlayableBlocker").Invoke(original,new[]{blocker});handler.Visible();Need(state.IsAppearPlayableBlocked()&&fades.IsIn&&support.Plays==0,"actual shared blocker prevents consuming the once-only appearance flag");probe.Blocked=false;
        var oldSound=OfficialWwiseEvent.Host;OfficialWwiseEvent.Host=support;
        handler.Visible();Need(!fades.IsIn&&fades.Alpha==0&&support.Plays==0&&events==0,"original synchronous immediate fade-out suppresses fade callbacks while loading");handler.Visible();Need(support.Plays==0,"repeated Visible does not start another wait");
        foreach(var status in new[]{SplashStatus.Showing,SplashStatus.Show,SplashStatus.Hiding}){panel.SplashStatus=status;yield return null;yield return null;Need(support.Plays==0&&!fades.IsIn,"source wait retains hidden appearance before Hide: "+status);}
        panel.SplashStatus=SplashStatus.Hide;float until=Time.realtimeSinceStartup+3;while(support.Plays==0&&Time.realtimeSinceStartup<until)yield return null;Need(support.Plays==1&&FieldValue(handler,"mCancellationTokenSource")==null&&events==0,"original PreLateUpdate continuation plays once and disposes the wait token without fade events");
        var cameraObject=new GameObject("Original character entry effect camera");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=3;camera.transform.position=new Vector3(0,1,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(256,256,24);camera.targetTexture=rt;
        bool captured=false;int bestPixels=10;until=Time.realtimeSinceStartup+3;while(support.Last&&support.Last.myStatus!=MyPlayable.PlayableStatus.Stop&&Time.realtimeSinceStartup<until)
        {
            yield return null;
            foreach(var renderer in support.Last.GetComponentsInChildren<Renderer>(true))if(renderer.enabled)foreach(var material in renderer.sharedMaterials)
                Need(material&&material.shader&&material.shader.isSupported&&material.shader.name!="Hidden/InternalErrorShader","native entry material support: "+material+" / "+material?.shader+" / "+material?.shader?.isSupported);
            camera.Render();var previous=RenderTexture.active;RenderTexture.active=rt;var image=new Texture2D(256,256,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,256,256),0,0);image.Apply();RenderTexture.active=previous;
            int pixels=image.GetPixels32().Count(p=>p.r>10||p.g>10||p.b>10);if(pixels>bestPixels){bestPixels=pixels;File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"character-appear-native.png"),image.EncodeToPNG());captured=true;}Object.Destroy(image);
        }
        Need(captured&&support.Last.myStatus==MyPlayable.PlayableStatus.Stop&&support.Sounds>0,"actual native entry effect renders, sounds and completes through the original manager");handler.Invisible();handler.Visible();yield return null;Need(support.Plays==1,"source once-only state survives Invisible/Visible");
        foreach(bool release in new[]{false,true})
        {
            panel.SplashStatus=SplashStatus.Show;handler.Init(support,support);handler.Visible();Need(!fades.IsIn&&FieldValue(handler,"mCancellationTokenSource")!=null,"new initialization resets once-only state");if(release)handler.Release();else handler.Invisible();Need(FieldValue(handler,"mCancellationTokenSource")==null,"source cancellation clears token");panel.SplashStatus=SplashStatus.Hide;yield return null;yield return null;Need(support.Plays==1&&!fades.IsIn,"cancelled source wait cannot fade in or play later");
        }
        registration.Dispose();Need(!state.IsAppearPlayableBlocked(),"original blocker list restored");scope.Dispose();OfficialWwiseEvent.Host=oldSound;camera.targetTexture=null;rt.Release();Object.Destroy(rt);Object.Destroy(cameraObject);Object.Destroy(source);yield return null;
        Debug.Log("CHARACTER_APPEAR_HANDLER_CHECKS_PASSED");
    }
    static object FieldValue(object owner,string name)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).GetValue(owner);
}
