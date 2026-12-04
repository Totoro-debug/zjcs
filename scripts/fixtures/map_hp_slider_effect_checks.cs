using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEditor.Animations;
using Zjcs.Official.BattleUnitUI;
using Zjcs.Official.World.Map13EntityRendering;
using Object=UnityEngine.Object;

public static class MapHpSliderEffectChecks
{
    static void Need(bool ok,string message){if(!ok)throw new InvalidOperationException("Current map HP: "+message);}
    static FieldInfo Field(Type type,string name)
    {
        for(;type!=null;type=type.BaseType){var f=type.GetField(name,BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.Instance);if(f!=null)return f;}
        throw new MissingFieldException(name);
    }
    static object Get(object owner,string name)=>Field(owner.GetType(),name).GetValue(owner);
    static void Set(object owner,string name,object value)=>Field(owner.GetType(),name).SetValue(owner,value);
    static void Stop(HpSliderEffectMap effect)=>typeof(HpSliderEffectMap).GetMethod("Stop",BindingFlags.NonPublic|BindingFlags.Instance).Invoke(effect,null);
    sealed class Ports:IMapHpSliderEffectServices
    {
        public GameObject Root;public bool Front,Available=true,Hidden=true;
        public GameObject MapRoot=>Root;public bool IsFront=>Front;
        public bool LoadingPanelAvailable=>Available;public bool SplashHidden=>Hidden;
    }
    public static IEnumerator Verify()
    {
        var root=new GameObject("Source map HP effect");root.SetActive(false);
        var controller=new AnimatorController();controller.AddParameter("Init",AnimatorControllerParameterType.Bool);controller.AddParameter("Play",AnimatorControllerParameterType.Bool);
        var machine=new AnimatorStateMachine();machine.AddState("Idle");
        controller.AddLayer(new AnimatorControllerLayer{name="Base",defaultWeight=1,stateMachine=machine});
        var anim=root.AddComponent<Animator>();anim.runtimeAnimatorController=controller;
        var sprite=Sprite.Create(Texture2D.whiteTexture,new Rect(0,0,Texture2D.whiteTexture.width,Texture2D.whiteTexture.height),Vector2.zero,1,0,SpriteMeshType.FullRect);
        var material=new Material(Shader.Find("Sprites/Default"));
        SlicedFilledRender Slider(string name,Color color)
        {
            var go=new GameObject(name);go.transform.SetParent(root.transform,false);go.layer=31;
            var render=go.AddComponent<SlicedFilledRender>();render.BindOriginalSprite(sprite);Set(render,"mMaterial",material);
            render.Size=new Vector2(4,.5f);render.Color=color;return render;
        }
        var shield=Slider("Shield",Color.blue);var hp=Slider("HP",Color.green);var add=Slider("Heal",Color.yellow);var sub=Slider("Damage",Color.red);
        var outline=new GameObject("Outline");outline.transform.SetParent(root.transform,false);
        var parent=new GameObject("Heal follower parent");parent.transform.SetParent(root.transform,false);parent.transform.localPosition=new Vector3(.25f,0,0);
        var follow=new GameObject("Heal follower");follow.transform.SetParent(parent.transform,false);follow.transform.localPosition=new Vector3(0,2,3);
        var effect=root.AddComponent<HpSliderEffectMap>();effect.ShieldSlider=shield;effect.HpSlider=hp;effect.HpAddSlider=add;effect.HpSubSlider=sub;
        effect.OutLineEffect=outline;effect.HpAddEffectTsf=follow.transform;effect.FadeAnimator=anim;
        effect.FadeAnimatorInitBoolKey="Init";effect.FadeAnimatorPlayBoolKey="Play";effect.OnlyUpdateShow=true;effect.WhenMapFront=true;
        effect.OnceUpdateDurationS=.12f;var ports=new Ports{Root=root};effect.ConfigureMap(ports);
        root.SetActive(true);yield return null;
        Need(anim.GetBool("Init")&&!anim.GetBool("Play")&&!outline.activeSelf,"source Awake/enable initializes actual animator and outline");
        effect.Init(.8f,1);effect.Value=.2f;
        Need(anim.GetBool("Play")&&hp.FillAmount==.2f&&sub.FillAmount==.8f,"damage sets the source endpoints before waiting");
        for(int i=0;i<4;i++)yield return null;
        Need(sub.FillAmount==.8f&&Get(effect,"mCancellationToken")!=null,"background map keeps the delayed damage slider and task");
        ports.Front=true;ports.Hidden=false;for(int i=0;i<4;i++)yield return null;
        Need(sub.FillAmount==.8f,"front map still waits for source splash hide");
        ports.Hidden=true;float deadline=Time.realtimeSinceStartup+3;
        while(Get(effect,"mCancellationToken")!=null&&Time.realtimeSinceStartup<deadline)yield return null;
        Need(sub.FillAmount==0&&hp.FillAmount==.2f&&!anim.GetBool("Play"),"source base completes and derived stop clears fade after slider cleanup");
        effect.OnceUpdateDurationS=.5f;effect.Value=.9f;yield return null;yield return null;
        Need(outline.activeSelf&&add.FillAmount==.9f&&hp.FillAmount<.9f,"healing plays the actual base interpolation and outline");
        Need(Mathf.Approximately(follow.transform.localPosition.x,hp.FillAmount*4-.25f)&&follow.transform.localPosition.y==2&&follow.transform.localPosition.z==3,"source heal follower preserves Y/Z and parent offset");
        float current=(float)Get(effect,"mCurrentValue");var cancelled=(System.Threading.CancellationTokenSource)Get(effect,"mCancellationToken");
        effect.Value=.1f;Need(!ReferenceEquals(cancelled,Get(effect,"mCancellationToken"))&&Mathf.Approximately(sub.FillAmount,current),"interruption cancels old playback and resumes from its current interpolated HP");
        Stop(effect);yield return null;Need(Get(effect,"mCancellationToken")==null&&hp.FillAmount==.1f&&!outline.activeSelf,"explicit stop clears task, intermediate bars and effects");
        ports.Root=null;effect.Value=.5f;yield return null;
        Need(Get(effect,"mCancellationToken")!=null&&anim.GetBool("Play")&&hp.FillAmount==.1f,"source missing map returns without silently stopping the allocated update");
        Stop(effect);ports.Root=root;ports.Available=false;effect.Value=.6f;yield return null;
        Need(Get(effect,"mCancellationToken")!=null&&hp.FillAmount==.5f,"source missing loading manager also returns before base interpolation");Stop(effect);
        ports.Available=true;ports.Front=false;effect.Value=.7f;var waiting=Get(effect,"mCancellationToken");
        effect.enabled=false;yield return null;Need(ReferenceEquals(waiting,Get(effect,"mCancellationToken")),"disabling the source behaviour does not cancel its waiting task");
        effect.enabled=true;Stop(effect);yield return null;
        effect.WhenMapFront=false;effect.OnceUpdateDurationS=.03f;ports.Root=null;ports.Available=false;effect.Value=.75f;
        deadline=Time.realtimeSinceStartup+3;while(Get(effect,"mCancellationToken")!=null&&Time.realtimeSinceStartup<deadline)yield return null;
        Need(hp.FillAmount==.75f&&Get(effect,"mCancellationToken")==null,"disabled front gate bypasses unavailable map/loading services");
        effect.OnlyUpdateShow=false;anim.SetBool("Play",true);effect.Value=.6f;Stop(effect);
        Need(anim.GetBool("Play"),"OnlyUpdateShow false preserves the original untouched play bool");
        effect.Init(3,10,2);Need(hp.FillAmount==.3f,"source Init retains its original zero-min normalization");
        effect.Refresh(6,2,10,8,4);Stop(effect);Need(hp.FillAmount==.5f&&shield.FillAmount==.5f,"source Refresh normalizes HP range and shield independently");
        shield.FillAmount=0;hp.FillAmount=.75f;add.FillAmount=0;sub.FillAmount=0;SlicedFilledRenderService.Current.RefreshAll();
        Need(hp.GetComponent<MeshFilter>().sharedMesh.vertexCount>0,"actual sliced renderer generates source HP geometry");
        var cameraObject=new GameObject("Map HP render check");var camera=cameraObject.AddComponent<Camera>();camera.enabled=false;
        camera.orthographic=true;camera.orthographicSize=1;camera.transform.position=new Vector3(2,0,-10);camera.cullingMask=1<<31;camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;
        var rt=new RenderTexture(256,128,24);camera.targetTexture=rt;camera.Render();var previous=RenderTexture.active;RenderTexture.active=rt;
        var image=new Texture2D(256,128,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,256,128),0,0);image.Apply();RenderTexture.active=previous;
        Need(image.GetPixels32().Count(p=>p.g>100&&p.r<30&&p.b<30)>100,"source sliced HP mesh is actually rendered");
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"map-hp-slider-effect.png"),image.EncodeToPNG());
        effect.WhenMapFront=true;ports.Root=root;ports.Available=true;ports.Front=false;effect.Value=.2f;Object.Destroy(root);
        yield return null;yield return null;
        Need(Get(effect,"mCancellationToken")==null,"destroy releases the original pending wait");
        Object.Destroy(cameraObject);Object.Destroy(rt);Object.Destroy(image);Object.Destroy(material);Object.Destroy(sprite);Object.Destroy(controller);Object.Destroy(machine);yield return null;
        Debug.Log("MAP_HP_SLIDER_EFFECT_CHECKS_PASSED");
    }
}
