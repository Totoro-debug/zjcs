using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.CharacterCreation;

// Isolated mesh renderer fixture. The asset-catalog adapter supplies only the
// production shader; archive loading, selection, animation and dye code are real.
public static class CreationSexAtlasValidation
{
    [InitializeOnLoadMethod]
    private static void Resume()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state != PlayModeStateChange.EnteredPlayMode || !SessionState.GetBool("CreationSexAtlasValidation",false)) return;
            SessionState.SetBool("CreationSexAtlasValidation",false);
            EditorApplication.delayCall += Check;
        };
    }

    public static void Run()
    {
        SessionState.SetBool("CreationSexAtlasValidation",true);
        EditorApplication.isPlaying = true;
    }

    private static void Check()
    {
        string output = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        try
        {
            for (int body = 0; body < 2; body++)
            {
                string sex = body == 0 ? "male" : "female", suffix = body == 0 ? "M" : "F";
                var root = new GameObject(sex);
                var player = root.AddComponent<CharacterCreationMeshFramePlayer>();
                player.Initialize(sex);
                string[] defaults = { "eye_"+suffix+"_01", "brow_"+suffix+"_01", "mouth_"+suffix+"_01",
                    "hair_"+suffix+"_01", "ethnicity_G_01", "body_0_"+suffix+"_01", "faceShape_"+suffix+"_01" };
                player.ApplySkins(defaults);
                Capture(root, output, sex+"-default");
                var bindings = root.GetComponentsInChildren<CharacterCreationDyeMapBinding>();
                var eye = bindings.First(x => x.name == "__skin__eye_"+suffix+"_01");
                var texture = eye.GetComponent<Renderer>().sharedMaterial.mainTexture;
                if (texture.width != (body == 0 ? 1444 : 1456) || texture.height != (body == 0 ? 240 : 268))
                    throw new Exception("Wrong sex face atlas: " + sex);
                if (!eye.DyeMask || eye.DyeMask.width != texture.width || eye.DyeMask.height != texture.height)
                    throw new Exception("Wrong sex face dye mask: " + sex);
                var available = (HashSet<string>)typeof(CharacterCreationMeshFramePlayer)
                    .GetField("availableSkinNames", BindingFlags.Instance|BindingFlags.NonPublic).GetValue(player);
                foreach (string prefix in new[] { "eye_", "brow_", "mouth_" })
                foreach (string skin in available.Where(x => x.StartsWith(prefix+suffix+"_")))
                {
                    player.ApplySkins(defaults.Where(x => !x.StartsWith(prefix)).Concat(new[] { skin }));
                    foreach (var r in root.GetComponentsInChildren<Renderer>().Where(x => x.name == "__skin__"+skin))
                    {
                        var t = r.sharedMaterial.mainTexture;
                        int expected = prefix == "brow_" ? (body == 0 ? 500 : 512) : texture.width;
                        if (t.width != expected) throw new Exception("Wrong atlas during option switch: " + skin);
                    }
                    if (skin.EndsWith("_02")) Capture(root,output,sex+"-"+skin);
                }
                player.ApplySkins(defaults);
                foreach (string pose in new[] { "home/idle_01", "map/run_01" })
                {
                    player.Play(pose);
                    foreach (float time in new[] { .2f, .7f, 1.2f })
                    {
                        typeof(CharacterCreationMeshFramePlayer).GetField("elapsed", BindingFlags.Instance|BindingFlags.NonPublic).SetValue(player,time);
                        player.SendMessage("Update");
                        Capture(root,output,sex+"-"+pose.Replace('/','-')+"-"+time.ToString("0.0",System.Globalization.CultureInfo.InvariantCulture));
                    }
                }
                player.ApplyDye(new Dictionary<int,Vector4[]> { {0,new[] { new Vector4(.2f,0,0,1) }} });
                Capture(root,output,sex+"-eye-dye");
                UnityEngine.Object.DestroyImmediate(root);
            }
            File.WriteAllText(Path.Combine(output,"result.txt"),"passed");
            EditorApplication.Exit(0);
        }
        catch (Exception e) { Debug.LogException(e); EditorApplication.Exit(1); }
    }

    private static void Capture(GameObject root,string output,string name)
    {
        var renderers = root.GetComponentsInChildren<Renderer>().Where(x => x.enabled).ToArray();
        var bounds = renderers[0].bounds;
        foreach(var r in renderers) bounds.Encapsulate(r.bounds);
        var go = new GameObject("Capture",typeof(Camera));
        var camera = go.GetComponent<Camera>();
        camera.orthographic=true; camera.orthographicSize=bounds.size.y*.56f;
        camera.transform.position=bounds.center+Vector3.back*20;
        camera.clearFlags=CameraClearFlags.SolidColor; camera.backgroundColor=new Color(.45f,.6f,.5f,1);
        var target=new RenderTexture(600,800,24); camera.targetTexture=target;
        camera.Render(); var previous=RenderTexture.active; RenderTexture.active=target;
        var image=new Texture2D(600,800,TextureFormat.RGBA32,false);
        image.ReadPixels(new Rect(0,0,600,800),0,0); image.Apply();
        File.WriteAllBytes(Path.Combine(output,name+".png"),image.EncodeToPNG());
        RenderTexture.active=previous;
        UnityEngine.Object.DestroyImmediate(image); UnityEngine.Object.DestroyImmediate(go); UnityEngine.Object.DestroyImmediate(target);
    }
}
