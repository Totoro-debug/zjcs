using System;
using System.Collections;
using System.IO;
using System.Linq;
using Spine.Unity;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Official.MapPlayerWeaponViews;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.NativeSpine;
using Object = UnityEngine.Object;

public static class NativeWeaponChecks
{
    static void Need(bool value,string message)
    { if (!value)throw new InvalidOperationException("Native weapon SDK: "+message); }
    public static IEnumerator Verify()
    {
        const string path="Assets/NativeWeaponValidation/Prefabs/Appearance/PlayerPart/pWeapon_100_G_007/pWeapon_100_G_007_Integrated.prefab";
        var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(path);
        Need(prefab,"original current weapon prefab loads");
        var template=prefab.GetComponentInChildren<SkeletonAnimation>(true);
        Need(template&&template.skeletonDataAsset,"original SDK renderer and data reference");
        var catalog=AssetDatabase.LoadAssetAtPath<NativeSpineAppearanceCatalog>("Assets/NativeWeaponValidation/NativeWeaponAppearanceCatalog.asset");
        Need(catalog,"original weapon texture demand catalog");
        var config=ScriptableObject.CreateInstance<AppearanceAssetManagerConfig>();
        var manager=new AppearanceAssetManager(config,callback=>new LowMemorySubscription(callback));
        var resources=new NativeSpineAppearanceBindings(catalog,manager);
        // Copy the original serialized SDK component. The outer part rental and
        // texture-demand controllers are tested separately from this boundary.
        var root=new GameObject("Original weapon SDK settings");root.SetActive(false);root.layer=31;
        var source=root.AddComponent<SkeletonAnimation>();EditorUtility.CopySerialized(template,source);
        source.Initialize(false);Need(source.Skeleton!=null,"actual SDK skeleton initializes");
        var endpoint=new GameObject("Separate SDK facade owner");endpoint.SetActive(false);
        var adapter=endpoint.AddComponent<NativeSpineAppearanceAdapter>();
        adapter.Bind(source,template.GetComponent<NativeSpineAppearanceAdapter>().SkeletonDataName);
        var liteTemplate=template.GetComponent<AppearanceRendererLite>();
        Need(liteTemplate&& (liteTemplate.RenderExistingMeshes==null||liteTemplate.RenderExistingMeshes.Count==0),"isolated renderer has no outside mesh replacement targets");
        var lite=root.AddComponent<AppearanceRendererLite>();EditorUtility.CopySerialized(liteTemplate,lite);
        lite.SkeletonRenderer=adapter;lite.Configure(resources);
        var weapon=(IProfessionWeaponSkeleton)adapter;var native=(ISkeletonComponent)adapter;
        Need(weapon.Component==source&&ReferenceEquals(native.Skeleton,source.Skeleton)&&native.SkeletonDataAsset==source.skeletonDataAsset,
            "component, skeleton and data are the exact source objects even across GameObjects");
        var data=source.Skeleton.Data;
        Need(data.Skins.Count>0&&data.Animations.Count>0,"original skins and animations are available");
        foreach(var skin in data.Skins)
        { weapon.SetSkin(skin.Name);Need(weapon.SkinName==skin.Name,"original skin selection"); }
        weapon.SetSkin(template.initialSkinName);source.Skeleton.SetSlotsToSetupPose();
        int clips=0;
        foreach(var animation in data.Animations)
        {
            weapon.PlayAnimation(animation.Name,true);
            var track=source.AnimationState.GetCurrent(0);
            Need(ReferenceEquals(track.Animation,animation)&&track.Loop&&track.MixDuration==0&&track.MixTime==0,
                "original playback entry, loop and zero mix: "+animation.Name);
            source.AnimationState.Update(.15f);source.ApplyAnimation();source.LateUpdateMesh();clips++;
        }
        var fadeObject=new GameObject("Native weapon source alpha");var fade=fadeObject.AddComponent<SkeletonRendererFade>();
        fade.SetAlpha(.35f);fade.SetSkeletonRenderer(native);
        Need(Mathf.Approximately(source.Skeleton.A,.35f),"source alpha is applied on binding");
        fade.SetAlpha(0);Need(!fadeObject.activeSelf&&source.Skeleton.A==0,"zero alpha hides and updates actual skeleton");
        fade.SetAlpha(1);Need(fadeObject.activeSelf&&source.Skeleton.A==1,"positive alpha restores");
        var pipeline=AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>("Assets/Official/World/Map/13/NativePipeline/UniversalRenderPipeline.asset");
        Need(pipeline,"shared original native render pipeline");
        // Resolve null SDK shader references through the installed SDK's own
        // Reload attributes. These post passes are unused by this weapon camera.
        var post=AssetDatabase.LoadAssetAtPath<PostProcessData>("Assets/Official/World/Map/13/NativePipeline/PostProcessData.asset");
        Need(post,"shared pipeline post resources");
        ResourceReloader.ReloadAllNullIn(post,"Packages/com.unity.render-pipelines.universal");
        var previousPipeline=GraphicsSettings.defaultRenderPipeline;var previousQuality=QualitySettings.renderPipeline;
        GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;
        var lightObject=new GameObject("Isolated original weapon lighting");var light=lightObject.AddComponent<Light2D>();
        light.lightType=Light2D.LightType.Global;light.intensity=1;
        source.AnimationState.ClearTracks();source.Skeleton.SetToSetupPose();
        weapon.PlayAnimation(template.AnimationName,true);
        root.SetActive(true);source.LateUpdateMesh();
        var mesh=root.GetComponent<MeshFilter>().sharedMesh;
        Need(mesh&&mesh.vertexCount>0,"real SDK builds the original weapon mesh");
        var cameraObject=new GameObject("Isolated weapon render camera");var camera=cameraObject.AddComponent<Camera>();
        cameraObject.AddComponent<UniversalAdditionalCameraData>();
        camera.enabled=false;camera.orthographic=true;camera.cullingMask=1<<31;camera.clearFlags=CameraClearFlags.SolidColor;
        camera.backgroundColor=new Color(0,0,0,0);var bounds=root.GetComponent<MeshRenderer>().bounds;
        camera.transform.position=new Vector3(bounds.center.x,bounds.center.y,bounds.center.z-10);
        camera.orthographicSize=Mathf.Max(bounds.extents.y,bounds.extents.x*1.5f)*1.2f;
        camera.nearClipPlane=.01f;camera.farClipPlane=100;
        var rt=new RenderTexture(256,384,24,RenderTextureFormat.ARGB32);camera.targetTexture=rt;camera.Render();
        var previous=RenderTexture.active;RenderTexture.active=rt;
        var image=new Texture2D(256,384,TextureFormat.RGBA32,false);image.ReadPixels(new Rect(0,0,256,384),0,0);image.Apply();
        RenderTexture.active=previous;var pixels=image.GetPixels32();
        int visible=pixels.Count(p=>p.a>20&&(p.r>10||p.g>10||p.b>10)),magenta=pixels.Count(p=>p.a>20&&p.r>240&&p.g<20&&p.b>240);
        File.WriteAllBytes(Path.Combine(Directory.GetParent(Application.dataPath).Parent.FullName,"native-weapon-sdk.png"),image.EncodeToPNG());
        Debug.Log("Native weapon render: clips="+clips+" skin="+weapon.SkinName+" animation="+template.AnimationName+" vertices="+mesh.vertexCount+" bounds="+bounds+" visible="+visible+" magenta="+magenta+
            " materials="+string.Join(";",root.GetComponent<MeshRenderer>().sharedMaterials.Select(m=>m.name+":"+m.shader.name+":"+(m.mainTexture?m.mainTexture.name:"NO_TEXTURE"))));
        Need(visible>100&&magenta<visible/10,"actual textured render is visible without shader-error fill");
        Object.Destroy(cameraObject);Object.Destroy(rt);Object.Destroy(image);Object.Destroy(fadeObject);Object.Destroy(lightObject);
        Object.Destroy(endpoint);Object.Destroy(root);yield return null;
        manager.Dispose();resources.Dispose();Object.Destroy(config);
        GraphicsSettings.defaultRenderPipeline=previousPipeline;QualitySettings.renderPipeline=previousQuality;
        Need(resources.OpenTextureHandles==0&&resources.OpenAssetHandles==0,"original render owner releases texture and asset handles");
        Debug.Log("NATIVE_WEAPON_SDK_CHECKS_PASSED clips="+clips+" visible="+visible);
    }
    sealed class LowMemorySubscription:IDisposable
    {
        readonly Application.LowMemoryCallback callback;
        public LowMemorySubscription(Action action){callback=()=>action();Application.lowMemory+=callback;}
        public void Dispose(){Application.lowMemory-=callback;}
    }
}
