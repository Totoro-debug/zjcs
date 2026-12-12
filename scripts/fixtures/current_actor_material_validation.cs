using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Official.BattleMaterialPlayables;
using Zjcs.Official.ProfessionUI;
using Zjcs.Presentation.Combat;

public static class CurrentActorMaterialValidation
{
    const string Pending="CurrentActorMaterialValidation.Pending";
    static IEnumerator running;
    static double deadline;
    static string Work=>Path.GetFullPath(Path.Combine(Application.dataPath,"../.."));
    [InitializeOnLoadMethod]
    static void Install()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Pending,false))
                EditorApplication.delayCall+=Begin;
        };
        if(EditorApplication.isPlaying&&SessionState.GetBool(Pending,false))EditorApplication.delayCall+=Begin;
    }
    public static void Run()
    {
        SessionState.SetBool(Pending,true);
        if(EditorApplication.isPlaying)Begin();else EditorApplication.EnterPlaymode();
    }
    static void Begin()
    {
        if(!SessionState.GetBool(Pending,false))return;SessionState.SetBool(Pending,false);
        running=Steps();deadline=EditorApplication.timeSinceStartup+120;EditorApplication.update+=Advance;
    }
    static void Advance()
    {
        try
        {
            if(EditorApplication.timeSinceStartup>deadline)throw new TimeoutException("Actor material fixture timed out");
            if(running.MoveNext())return;
            EditorApplication.update-=Advance;running=null;EditorApplication.Exit(0);
        }
        catch(Exception error)
        {
            EditorApplication.update-=Advance;(running as IDisposable)?.Dispose();running=null;
            Debug.LogException(error);EditorApplication.Exit(1);
        }
    }
    static IEnumerator Steps()
    {
        foreach(int id in new[]{3196,4600})
        {
            string label=id==3196?"RockEmperor":"VoodooDoll";
            var assets=Resources.Load<BattleNativeMonsterAssets>("Combat/NativeMonsters/SkillActors/"+label+"/catalog");
            if(!assets||string.IsNullOrEmpty(assets.SourceManifest))throw new Exception("Current actor source differs");
            var binding=BattleNativeMonsterAppearanceCatalog.Find(id,assets);
            if(binding==null||binding.MaterialPropertyHasMeshRenderer!=(id==3196))
                throw new Exception("Original actor material collection differs");
            var model=BattleNativeMonsterRenderer.Create(assets,id,null,label,binding.Materials);
            try
            {
                model.BindOriginalAnimator(assets,id);model.BindOriginalAttachments(assets,id);
                using(var appearance=new OfficialBattleMonsterAppearance(model,binding))
                {
                    for(int i=0;i<30;i++){appearance.Tick();model.Advance(.02f);yield return null;}
                    var original=model.EntityRoot.GetComponent<MeshMaterialProperty>();
                    if(!original||(original.MeshRenderer!=null)!=binding.MaterialPropertyHasMeshRenderer)
                        throw new Exception("Original appearance did not install its material property");
                    original.Init();if(!original.Valid)throw new Exception("Original material collection is invalid");
                    UnityEngine.Object.DestroyImmediate(original);
                    var property=OfficialBattleActorMaterialBinding.Bind(model.EntityRoot,id);
                    if(!property||(property.MeshRenderer!=null)!=binding.MaterialPropertyHasMeshRenderer)
                        throw new Exception("Source-driven material rebind failed");
                    property.Init();
                    var materials=model.GetComponent<AppearanceRendererLite>().GetIndependentMaterials();
                    if(!property.Valid||!property.HasFloat("_Light")||materials.Length==0)
                        throw new Exception("Native appearance materials were not collected");
                    var values=materials.Select(m=>m.GetFloat("_Light")).ToArray();
                    property.UseFloat("_Light");property.SetFloat("_Light",.37f);
                    if(materials.Any(m=>Mathf.Abs(m.GetFloat("_Light")-.37f)>.00001f))
                        throw new Exception("Material property did not reach original appearance materials: "+id+" values="+string.Join(",",materials.Select(m=>m.GetFloat("_Light"))));
                    property.ReturnFloat("_Light");
                    if(materials.Where((m,i)=>Mathf.Abs(m.GetFloat("_Light")-values[i])>.00001f).Any())
                        throw new Exception("Original material values did not restore");
                    var controlled=new GameObject("Controlled actor boundary");
                    try
                    {
                        if(OfficialBattleActorMaterialBinding.Bind(controlled.transform,id)||controlled.GetComponent<MeshMaterialProperty>())
                            throw new Exception("Missing original model gained a material property");
                    }
                    finally{UnityEngine.Object.DestroyImmediate(controlled);}
                    int visible=Capture(model.EntityRoot,id);
                    File.WriteAllText(Path.Combine(Work,"actor-material-"+id+"-result.json"),
                        "{\"passed\":true,\"entity\":"+id+",\"directRenderer\":"+(id==3196?"true":"false")+
                        ",\"materials\":"+materials.Length+",\"visiblePixels\":"+visible+"}");
                    UnityEngine.Object.DestroyImmediate(property);
                }
            }
            finally{model.Release();}
            yield return null;
        }
    }
    static int Capture(Transform root,int id)
    {
        const string folder="Assets/Official/World/Map/13/NativePipeline";
        foreach(string guid in AssetDatabase.FindAssets("t:ScriptableObject",new[]{folder}))
            foreach(var asset in AssetDatabase.LoadAllAssetsAtPath(AssetDatabase.GUIDToAssetPath(guid)))
                if(asset is ScriptableObject)ResourceReloader.ReloadAllNullIn(asset,"Packages/com.unity.render-pipelines.universal");
        GraphicsSettings.renderPipelineAsset=AssetDatabase.LoadAssetAtPath<UniversalRenderPipelineAsset>(folder+"/UniversalRenderPipeline.asset");
        var renderers=root.GetComponentsInChildren<Renderer>().Where(r=>r.enabled).ToArray();
        if(renderers.Length==0)throw new Exception("Current actor has no native renderers");
        Bounds bounds=renderers[0].bounds;foreach(var renderer in renderers)bounds.Encapsulate(renderer.bounds);
        var cameraObject=new GameObject("Offscreen actor camera");var camera=cameraObject.AddComponent<Camera>();
        camera.orthographic=true;camera.orthographicSize=Mathf.Max(bounds.size.x,bounds.size.y)*.65f+.2f;
        camera.transform.position=bounds.center-new Vector3(0,0,100);camera.farClipPlane=300;
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;
        var rt=new RenderTexture(512,512,24);rt.Create();camera.targetTexture=rt;camera.Render();RenderTexture.active=rt;
        var image=new Texture2D(512,512,TextureFormat.RGBA32,false);image.ReadPixels(new Rect(0,0,512,512),0,0);image.Apply();
        int visible=image.GetPixels32().Count(p=>p.r>8||p.g>8||p.b>8);
        File.WriteAllBytes(Path.Combine(Work,"actor-material-"+id+".png"),image.EncodeToPNG());
        RenderTexture.active=null;camera.targetTexture=null;rt.Release();
        UnityEngine.Object.Destroy(rt);UnityEngine.Object.Destroy(image);UnityEngine.Object.Destroy(cameraObject);
        if(visible<10)throw new Exception("Current actor render is empty");
        return visible;
    }
}
