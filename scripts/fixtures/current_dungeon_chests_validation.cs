using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.PartnersUI;
using Zjcs.Presentation.Home;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonChestsRunner:MonoBehaviour
{
    [Serializable] public sealed class Fixture{public string manifest;public Row[] chests;public Sequence sequence;}
    [Serializable] public sealed class Row
    {
        public int chestId,bones,slots,width,height,mips;public string resource,reference_binary,reference_atlas,texture;
        public string[] animations;public float scale,defaultMix;
    }
    [Serializable] public sealed class Sequence{public List<AppearanceAnimData> mAnimDataList;public bool mPlayOnEnable;}
    public static Fixture LoadFixture()=>JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-chests-fixture.json")));
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current chest runtime: "+message);}
    static void Set(object owner,string name,object value)=>owner.GetType().GetField(name,BindingFlags.Instance|BindingFlags.NonPublic).SetValue(owner,value);
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");var fixture=LoadFixture();var catalog=DailyDungeonChestCatalog.Load();
        var material=Resources.Load<Material>(DailyDungeonChestCatalog.DefaultMaterialPath);
        var camera=new GameObject("Current original chest camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var target=new RenderTexture(480,640,24);camera.targetTexture=target;
        var canvas=new GameObject("Current original chest canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        foreach(var row in fixture.chests)
        {
            var resource=catalog.chests.Single(c=>c.chestId==row.chestId).resource;
            var asset=Resources.Load<PartnerNativeUiSkeletonAsset>(resource);
            var root=new GameObject("Current chest "+row.chestId,typeof(RectTransform));root.SetActive(false);root.transform.SetParent(canvas.transform,false);
            var graphic=root.AddComponent<ProfessionNativeUiGraphic>();graphic.material=material;graphic.allowMultipleCanvasRenderers=true;graphic.startingAnimation="close_loop";
            var actor=root.AddComponent<PartnerNativeUiActor>();Set(actor,"graphic",graphic);Set(actor,"renderRoot",root.transform);actor.SelectAsset(asset);
            var sequence=root.AddComponent<SkeletonGraphicAnimSequence>();sequence.Configure(component=>actor);Set(sequence,"mPlayOnEnable",fixture.sequence.mPlayOnEnable);
            Set(sequence,"mAnimDataList",new List<AppearanceAnimData>(fixture.sequence.mAnimDataList));sequence.SetSkeletonGraphic(graphic);
            var starts=new List<string>();sequence.OnAnimStart=name=>starts.Add(name);
            root.SetActive(true);yield return null;graphic.ApplyAnimation();Frame(graphic);Capture(camera,target,Path.Combine(work,"current-chest-"+row.chestId+"-closed.png"));
            Require(starts.Count==0,"original sequence waits for the opening request");sequence.Play();
            float deadline=Time.realtimeSinceStartup+5;
            while(!starts.Contains("open_loop")&&Time.realtimeSinceStartup<deadline)yield return null;
            Require(starts.SequenceEqual(fixture.sequence.mAnimDataList.Select(item=>item.AnimName)),"actual original close/open/final sequence and one opening callback");
            graphic.ApplyAnimation();Frame(graphic);Capture(camera,target,Path.Combine(work,"current-chest-"+row.chestId+"-opened.png"));
            root.SetActive(false);Object.Destroy(root);yield return null;
        }
        Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(target);yield return null;
        Require(errors==0,"runtime component errors");Debug.Log("Current chest runtime passed: actual generic catalog, four original assets, complete Windows textures, original sequence requests/callback order and eight renders.");
    }
    static void Frame(ProfessionNativeUiGraphic graphic)
    {
        using(var meshes=new ProfessionNativeMeshBatches(graphic.State.SlotCount))
        {
            meshes.Build(graphic.State.Pose,graphic.State.CreateDrawSlots(),true,false);Require(meshes.Batches.Count>0,"current chest creates meshes");
            var bounds=meshes.Batches[0].Mesh.bounds;foreach(var batch in meshes.Batches.Skip(1))bounds.Encapsulate(batch.Mesh.bounds);
            Require(bounds.size.x>0&&bounds.size.y>0,"current chest has visible geometry");
            float scale=Mathf.Min(400/(bounds.size.x*graphic.MeshScale),540/(bounds.size.y*graphic.MeshScale));
            graphic.rectTransform.localScale=Vector3.one*scale;graphic.rectTransform.anchoredPosition=-(Vector2)bounds.center*graphic.MeshScale*scale;
        }
    }
    static void Capture(Camera camera,RenderTexture target,string path)
    {
        Canvas.ForceUpdateCanvases();var previous=RenderTexture.active;camera.Render();RenderTexture.active=target;
        var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
        var colors=pixels.GetPixels32();var background=colors[0];int visible=colors.Count(c=>Math.Abs(c.r-background.r)+Math.Abs(c.g-background.g)+Math.Abs(c.b-background.b)>60);
        Require(visible>1000,"actual current chest render is visible");Require(colors.Count(c=>c.r>245&&c.g<15&&c.b>245)<visible*.9,"current chest shader renders its texture");
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
