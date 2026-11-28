using System;
using System.Collections;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Object=UnityEngine.Object;
#if UNITY_EDITOR
using UnityEditor;

public sealed class CurrentDungeonUiImagesRunner : MonoBehaviour
{
    public Action<string> Completed;
    [Serializable] sealed class Fixture { public Entry[] prefabs; }
    [Serializable] sealed class Entry { public string name,path; }
    [Serializable] sealed class Document { public Prefab[] prefabs; }
    [Serializable] sealed class Prefab { public string name; public ImageBinding[] images; }
    [Serializable] sealed class ImageBinding { public string path; public string[] objects; public SpriteBinding sprite; }
    [Serializable] sealed class SpriteBinding { public string file,sha256; }
    string work;
    IEnumerator Start()
    {
        work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var routine=Check();
        while(true)
        {
            bool next;
            try { next=routine.MoveNext(); }
            catch(Exception error) { Debug.LogException(error); Completed?.Invoke(error.ToString());yield break; }
            if(!next)break;
            yield return routine.Current;
        }
        Completed?.Invoke(null);
    }
    IEnumerator Check()
    {
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work,"dungeon-ui-images-fixture.json")));
        var font=Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic");
        if(!font)throw new InvalidOperationException("Actual dungeon font is missing.");
        var camera=new GameObject("Dungeon UI validation camera").AddComponent<Camera>();
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var target=new RenderTexture(720,1280,24);camera.targetTexture=target;
        var canvas=new GameObject("Actual dungeon UI canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,1920);
        scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        var staging=new GameObject("Inactive native dungeon prefab staging");staging.SetActive(false);
        int checkedImages=0;
        foreach(var entry in fixture.prefabs)
        {
            var prefab=AssetDatabase.LoadAssetAtPath<GameObject>(entry.path);
            if(!prefab)throw new InvalidOperationException("Actual dungeon prefab missing: "+entry.path);
            var root=Object.Instantiate(prefab,staging.transform,false);root.name=entry.name;
            using(var bindings=new Zjcs.Presentation.Home.DailyDungeonUiBindingModule(font))
            {
                bindings.Apply(root,entry.name);
                if(entry.name=="DailyDungeonBigMapDialog")Zjcs.Presentation.World.OfficialDungeonUiBindingRuntime.Apply(root,entry.name);
                checkedImages+=CheckImages(root,entry.name);
                root.transform.SetParent(canvas.transform,false);root.SetActive(true);
                yield return null;yield return null;
                Canvas.ForceUpdateCanvases();
                var previous=RenderTexture.active;camera.Render();RenderTexture.active=target;
                var pixels=new Texture2D(720,1280,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,720,1280),0,0);pixels.Apply();
                File.WriteAllBytes(Path.Combine(work,"dungeon-current-"+entry.name+".png"),pixels.EncodeToPNG());
                RenderTexture.active=previous;Object.Destroy(pixels);
            }
            // Disposing a binding module must preserve the imported shared images.
            checkedImages+=CheckImages(root,entry.name);
            root.SetActive(false);Object.Destroy(root);yield return null;
        }
        Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(target);
        Debug.Log("Current dungeon UI image flow passed: "+fixture.prefabs.Length+" original prefabs, "+checkedImages+" image bindings before/after disposal.");
    }
    int CheckImages(GameObject root,string name)
    {
        var prefab=new[]{"official-bindings.json","leaderboard-bindings.json","result-bindings.json","npc-adventure-bindings.json"}
            .Select(file=>JsonUtility.FromJson<Document>(File.ReadAllText(Path.Combine(Application.streamingAssetsPath,"Dungeons","UI",file))))
            .SelectMany(document=>document.prefabs).First(p=>p.name==name);int count=0;
        foreach(var row in prefab.images)
        {
            Transform node=root.transform;
            if(!string.IsNullOrEmpty(row.path))foreach(var index in row.path.Split('/'))node=node.GetChild(int.Parse(index));
            var image=node.GetComponent<Image>();
            var expected=row.sprite==null?null:Zjcs.Official.DungeonImages.OfficialDungeonSpriteCatalog.Load(row.sprite.file,row.sprite.sha256);
            if(!image||image.sprite!=expected)throw new InvalidOperationException("Current native image differs: "+name+"/"+row.path);
            count++;
        }
        return count;
    }
}
#endif
