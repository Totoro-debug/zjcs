using System;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Spine;
using Spine.Unity;
using Zjcs.Offline.PartnersUI;
using Zjcs.Offline.ProfessionUI;

public static class CurrentDungeonRouteActorValidation
{
    [Serializable] sealed class Fixture { public Clip[] clips; public string[] strings; public string skeleton; }
    [Serializable] sealed class Clip { public string name,resource; }
    static void Require(bool value,string message) { if(!value)throw new InvalidOperationException(message); }
    public static void Run()
    {
        try { Check();EditorApplication.Exit(0); }
        catch(Exception error) { Debug.LogException(error);EditorApplication.Exit(1); }
    }
    public static void Render()
    {
        try { Check();RenderSkins();EditorApplication.Exit(0); }
        catch(Exception error) { Debug.LogException(error);EditorApplication.Exit(1); }
    }
    static void Set(object owner,string field,object value)=>owner.GetType().GetField(field,BindingFlags.Instance|BindingFlags.NonPublic).SetValue(owner,value);
    static void RenderSkins()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var asset=AssetDatabase.LoadAssetAtPath<PartnerNativeUiSkeletonAsset>("Assets/CurrentDungeonRouteActor/npc_middle_model.asset");
        var material=AssetDatabase.LoadAssetAtPath<Material>("Assets/CurrentDungeonNativeAssets/Materials/Spine/SkeletonGraphicDye_0.mat");
        var camera=new GameObject("Current local actor camera").AddComponent<Camera>();
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var target=new RenderTexture(480,640,24);camera.targetTexture=target;
        var canvas=new GameObject("Current local actor canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        foreach(string skin in new[]{"body_8401","body_8402","body_8404"})
        {
            var root=new GameObject("Current original UI actor",typeof(RectTransform));root.SetActive(false);root.transform.SetParent(canvas.transform,false);
            var graphic=root.AddComponent<ProfessionNativeUiGraphic>();
            graphic.material=material;graphic.allowMultipleCanvasRenderers=true;
            var actor=root.AddComponent<PartnerNativeUiActor>();
            Set(actor,"graphic",graphic);Set(actor,"renderRoot",root.transform);
            actor.SelectAsset(asset);
            var combined=root.AddComponent<Zjcs.Official.PartnersUI.AppearanceCombineSkin>();
            combined.Configure(actor);
            typeof(Zjcs.Official.PartnersUI.AppearanceCombineSkin).GetMethod("OnEnable",BindingFlags.Instance|BindingFlags.NonPublic).Invoke(combined,null);
            combined.SetSkin(skin);actor.PlayAnimation("map/happy_01",false);
            actor.Pose.Apply(graphic.State,actor.GetOrLoadAnimation("map/happy_01").Duration*.5f);
            graphic.ApplyAnimation();
            using(var meshes=new ProfessionNativeMeshBatches(graphic.State.SlotCount))
            {
                meshes.Build(graphic.State.Pose,graphic.State.CreateDrawSlots(),true,false);
                Require(meshes.Batches.Count>0,"Current original UI skin creates native meshes "+skin);
                var bounds=meshes.Batches[0].Mesh.bounds;
                foreach(var batch in meshes.Batches.Skip(1))bounds.Encapsulate(batch.Mesh.bounds);
                float scale=Mathf.Min(400/(bounds.size.x*graphic.MeshScale),540/(bounds.size.y*graphic.MeshScale));
                graphic.rectTransform.localScale=Vector3.one*scale;
                graphic.rectTransform.anchoredPosition=-(Vector2)bounds.center*graphic.MeshScale*scale;
            }
            root.SetActive(true);graphic.ApplyAnimation();Canvas.ForceUpdateCanvases();camera.Render();
            var previous=RenderTexture.active;RenderTexture.active=target;
            var pixels=new Texture2D(480,640,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,480,640),0,0);pixels.Apply();
            var colors=pixels.GetPixels32();var background=colors[0];
            Require(colors.Count(c=>Math.Abs(c.r-background.r)+Math.Abs(c.g-background.g)+Math.Abs(c.b-background.b)>60)>1000,"Current local actor actually rendered "+skin);
            File.WriteAllBytes(Path.Combine(work,"current-route-local-actor-"+skin+".png"),pixels.EncodeToPNG());
            RenderTexture.active=previous;UnityEngine.Object.DestroyImmediate(pixels);UnityEngine.Object.DestroyImmediate(root);
        }
        UnityEngine.Object.DestroyImmediate(canvas.gameObject);UnityEngine.Object.DestroyImmediate(camera.gameObject);UnityEngine.Object.DestroyImmediate(target);
        Debug.Log("Current local UI actor rendering passed: original combined-skin component, local actor, full original textures and split animation for three skins.");
    }
    static void Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-route-animations-fixture.json")));
        var original=AssetDatabase.LoadAssetAtPath<SkeletonDataAsset>(fixture.skeleton);
        var asset=AssetDatabase.LoadAssetAtPath<PartnerNativeUiSkeletonAsset>("Assets/CurrentDungeonRouteActor/npc_middle_model.asset");
        Require(original&&asset,"Current original and local UI actor assets imported");
        var data=original.GetSkeletonData(false);
        Require(asset.Data.BoneCount==data.Bones.Count,"Original bone membership retained");
        Require(asset.Data.AnimationNames.Count()==fixture.clips.Length+data.Animations.Count,"Complete split and base animation membership");
        var reader=new SkeletonBinary(new AtlasAttachmentLoader(original.atlasAssets.Where(a=>a).Select(a=>a.GetAtlas()).ToArray())){Scale=original.scale};
        float worstBasis=0,worstPosition=0;string worst="";int checks=0;
        foreach(string skin in new[]{"body_8401","body_8402","body_8404"})
        foreach(string name in new[]{"map/happy_01","map/run_01","map/win_01"})
        {
            var sourceAnimation=data.FindAnimation(name);
            if(sourceAnimation==null)
            {
                var row=fixture.clips.Single(c=>c.name==name);
                sourceAnimation=reader.ReadAnimationFromByteArray(Resources.Load<TextAsset>(row.resource).bytes,fixture.strings,data);
            }
            var go=new GameObject("Current original actor pose comparison",typeof(RectTransform),typeof(CanvasRenderer),typeof(ProfessionNativeUiGraphic));
            var graphic=go.GetComponent<ProfessionNativeUiGraphic>();
            using(var pose=new PartnerNativeUiPose(asset,graphic,(page,blend)=>null,page=>null))
            {
                var local=pose.CreateSkeleton(skin);pose.Play(local,name,false);
                var expected=new Skeleton(data);expected.SetSkin(skin);expected.SetToSetupPose();expected.UpdateCache();
                float time=0;
                for(int frame=0;frame<=120;frame++)
                {
                    float delta=frame==0?0:1f/60;
                    time+=delta;pose.Apply(local,delta);
                    sourceAnimation.Apply(expected,Mathf.Max(0,time-delta),time,false,null,1,MixBlend.Setup,MixDirection.In);
                    expected.Update(delta);expected.UpdateWorldTransform(Skeleton.Physics.Update);
                    for(int i=0;i<data.Bones.Count;i++)
                    {
                        var bone=expected.Bones.Items[i];
                        Require(local.Pose.IsActive(i)==bone.Active,"Original active bone "+skin+"/"+name+"/"+bone.Data.Name);
                        if(!bone.Active)continue;
                        var matrix=local.Pose.World(i);
                        float basis=Mathf.Max(Mathf.Abs(matrix.m00-bone.A),Mathf.Abs(matrix.m01-bone.B),Mathf.Abs(matrix.m10-bone.C),Mathf.Abs(matrix.m11-bone.D));
                        float position=Mathf.Max(Mathf.Abs(matrix.m03*asset.Data.DataScale-bone.WorldX),Mathf.Abs(matrix.m13*asset.Data.DataScale-bone.WorldY));
                        if(basis>worstBasis||position>worstPosition)worst=skin+"/"+name+"/"+frame+"/"+bone.Data.Name;
                        worstBasis=Mathf.Max(worstBasis,basis);worstPosition=Mathf.Max(worstPosition,position);
                        Require(float.IsFinite(basis)&&float.IsFinite(position)&&basis<.0001f&&position<.003f,"Original SDK pose differs "+skin+"/"+name+"/"+frame+"/"+bone.Data.Name+" basis="+basis+" position="+position);
                        checks++;
                    }
                }
            }
            UnityEngine.Object.DestroyImmediate(go);
        }
        Debug.Log("Current dungeon local UI actor poses passed: "+checks+" active bone comparisons; basis="+worstBasis+" position="+worstPosition+" at "+worst);
    }
}
