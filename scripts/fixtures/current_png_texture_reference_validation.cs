#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;
using Object = UnityEngine.Object;

public static class CurrentPngTextureReferenceValidation
{
    [Serializable] private sealed class Entry { public string path, sha256, meta_sha256; }
    [Serializable] private sealed class Plan { public int format; public string manifest; public Entry[] sprites, textures; }
    [Serializable] private sealed class Result { public bool passed; public int sprites, textures; public string plan_sha256, error; }
    private static string Sha(byte[] raw) { using var sha=SHA256.Create(); return BitConverter.ToString(sha.ComputeHash(raw)).Replace("-", "").ToLowerInvariant(); }
    private static string AssetPath(string path) => path.StartsWith("unity/Assets/", StringComparison.Ordinal) ? path.Substring(6) : throw new InvalidDataException("Native texture validation asset is outside Assets.");
    private static void Require(bool ok, string message) { if(!ok) throw new InvalidDataException(message); }
    public static void Run()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        string resultPath=Path.Combine(work,"png-reference-runtime-result.json");
        var result=new Result();
        int errors=0;
        Application.LogCallback onLog=(message,stack,type)=>{if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;};
        try
        {
            Require(File.Exists(Path.Combine(work,".zjcs-validation.json")),"An owned validation workspace is required.");
            var raw=File.ReadAllBytes(Path.Combine(work,"png-reference-bindings/plan.json"));
            result.plan_sha256=Sha(raw);
            var plan=JsonUtility.FromJson<Plan>(System.Text.Encoding.UTF8.GetString(raw));
            Require(plan.format==1 && !string.IsNullOrEmpty(plan.manifest),"Use the selected current native texture references.");
            foreach(var row in plan.sprites.Concat(plan.textures))
            {
                string path=AssetPath(row.path);
                Require(Sha(File.ReadAllBytes(path))==row.sha256 && Sha(File.ReadAllBytes(path+".meta"))==row.meta_sha256,"Actual imported source differs: "+path);
            }
            Application.logMessageReceived+=onLog;
            var expected=plan.sprites.Select(row=>AssetDatabase.LoadAssetAtPath<Sprite>(AssetPath(row.path))).ToArray();
            Require(expected.All(value=>value&&value.texture),"Every normalized original Sprite resolves its actual imported texture in Editor.");
            var textures=plan.textures.Select(row=>AssetDatabase.LoadAssetAtPath<Texture2D>(AssetPath(row.path))).ToArray();
            Require(textures.All(value=>value&&value.width>0&&value.height>0),"Every original PNG dependency loads in Editor.");
            var texturePaths=plan.textures.Select(row=>AssetPath(row.path)).ToArray();
            Require(expected.All(value=>texturePaths.Contains(AssetDatabase.GetAssetPath(value.texture))),"All Sprite textures use the exact verified native PNG dependencies.");
            string output=Path.Combine(work,"png-reference-bundle");Directory.CreateDirectory(output);
            var paths=plan.sprites.Concat(plan.textures).Select(row=>AssetPath(row.path)).Distinct().ToArray();
            var manifest=BuildPipeline.BuildAssetBundles(output,new[]{new AssetBundleBuild{assetBundleName="native-png-sprites",assetNames=paths}},
                BuildAssetBundleOptions.ForceRebuildAssetBundle|BuildAssetBundleOptions.UncompressedAssetBundle,BuildTarget.StandaloneWindows64);
            Require(manifest&&errors==0,"The complete normalized native Sprite closure builds for Windows without errors.");
            var bundle=AssetBundle.LoadFromFile(Path.Combine(output,"native-png-sprites"));
            Require(bundle,"The actual Windows native Sprite bundle loads.");
            try
            {
                for(int i=0;i<plan.sprites.Length;i++)
                {
                    var sprite=bundle.LoadAsset<Sprite>(AssetPath(plan.sprites[i].path));
                    var original=expected[i];
                    Require(sprite&&sprite.texture,"Windows Sprite texture is missing: "+plan.sprites[i].path);
                    Require(sprite.name==original.name && sprite.rect==original.rect && sprite.pivot==original.pivot
                        && sprite.border==original.border && sprite.pixelsPerUnit==original.pixelsPerUnit
                        && sprite.vertices.SequenceEqual(original.vertices) && sprite.triangles.SequenceEqual(original.triangles)
                        && sprite.uv.SequenceEqual(original.uv) && sprite.texture.width==original.texture.width && sprite.texture.height==original.texture.height,
                        "Native Sprite geometry, UV, border, pivot and texture identity survive Windows serialization: "+sprite.name);
                    if(plan.sprites[i].path.EndsWith("Sprite_cb821fac328d30a7.asset",StringComparison.Ordinal)) Render(work,sprite);
                }
                foreach(var row in plan.textures) Require(bundle.LoadAsset<Texture2D>(AssetPath(row.path)),"Windows PNG dependency is missing: "+row.path);
            }
            finally { bundle.Unload(true); }
            Require(errors==0 && File.Exists(Path.Combine(work,"native-png-sprite-render.png")),"Actual native Sprite rendering and the complete Windows reload produce no errors.");
            result.sprites=plan.sprites.Length;result.textures=plan.textures.Length;result.passed=true;
        }
        catch(Exception error) { result.error=error.ToString();throw; }
        finally {Application.logMessageReceived-=onLog;File.WriteAllText(resultPath,JsonUtility.ToJson(result,true));}
        Debug.Log("CURRENT_PNG_TEXTURE_REFERENCES_PASSED: "+result.sprites+" Sprites; "+result.textures+" textures");
    }
    private static void Render(string work,Sprite sprite)
    {
        var root=new GameObject("OwnedNativeSpriteRendering");
        var actor=new GameObject("OriginalNativeSprite");
        var target=new RenderTexture(256,256,24);
        var image=new Texture2D(256,256,TextureFormat.RGBA32,false);
        var previous=RenderTexture.active;
        try
        {
            actor.layer=31;var renderer=actor.AddComponent<SpriteRenderer>();renderer.sprite=sprite;
            var camera=root.AddComponent<Camera>();camera.enabled=false;camera.orthographic=true;camera.cullingMask=1<<31;
            camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.15f,.15f,.15f,1);
            var bounds=renderer.bounds;camera.transform.position=new Vector3(bounds.center.x,bounds.center.y,-10);
            camera.orthographicSize=Mathf.Max(bounds.size.x,bounds.size.y)*.55f;camera.targetTexture=target;
            target.Create();camera.Render();RenderTexture.active=target;image.ReadPixels(new Rect(0,0,256,256),0,0);image.Apply();
            File.WriteAllBytes(Path.Combine(work,"native-png-sprite-render.png"),image.EncodeToPNG());
        }
        finally {RenderTexture.active=previous;Object.DestroyImmediate(root);Object.DestroyImmediate(actor);target.Release();Object.DestroyImmediate(target);Object.DestroyImmediate(image);}
    }
}
#endif
