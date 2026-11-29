using System;
using System.Collections;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Presentation.Home;
using Zjcs.Official.DungeonImages;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonAppearanceRunner : MonoBehaviour
{
    public Action<string> Completed;
    [Serializable] sealed class Document { public string artworkManifest; public Artwork[] artwork; public Prefab[] prefabs; }
    [Serializable] sealed class Artwork { public int dungeonId; public SpriteBinding entry,background,icon; }
    [Serializable] sealed class SpriteBinding { public string file,sha256,name; }
    [Serializable] sealed class Prefab { public string name; public ImageBinding[] images; }
    [Serializable] sealed class ImageBinding { public string path; public SpriteBinding sprite; }
    IEnumerator Start()
    {
        var routine=Check();
        while(true)
        {
            bool next;
            try { next=routine.MoveNext(); }
            catch(Exception error) { Debug.LogException(error);Completed?.Invoke(error.ToString());yield break; }
            if(!next)break;
            yield return routine.Current;
        }
        Completed?.Invoke(null);
    }
    static void Require(bool value,string reason) { if(!value)throw new InvalidOperationException("Current dungeon appearance: "+reason); }
    IEnumerator Check()
    {
        var document=JsonUtility.FromJson<Document>(File.ReadAllText(Path.Combine(Application.streamingAssetsPath,"Dungeons/UI/official-bindings.json")));
        Require(document.artworkManifest=="911_156995"&&document.artwork.Length==45,"actual current appearance configuration");
        var font=Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic");Require(font,"actual production font");
        var staging=new GameObject("Inactive actual dungeon appearance staging");staging.SetActive(false);
        var camera=new GameObject("Current dungeon appearance camera").AddComponent<Camera>();
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,1280,24);camera.targetTexture=texture;
        var canvas=new GameObject("Actual dungeon appearance canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution=new Vector2(1080,1920);scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        int checkedTargets=0;
        using(var bindings=new DailyDungeonUiBindingModule(font))
        foreach(string name in new[]{"DailyDungeonEntryPanelItem","DailyDungeonDialog"})
        {
            var prefab=Resources.Load<GameObject>("Dungeons/UI/884_156692/"+name);Require(prefab,"actual production prefab "+name);
            var root=Object.Instantiate(prefab,staging.transform,false);root.name=name;bindings.Apply(root,name);
            var fields=document.prefabs.Single(row=>row.name==name).images;
            foreach(var row in document.artwork)
            {
                bindings.ApplyArtwork(root,name,row.dungeonId);int count=0;
                foreach(var field in fields)
                {
                    string original=field.sprite?.name??string.Empty;
                    var expected=original.StartsWith("ListImg_",StringComparison.Ordinal)?row.entry:
                        original.StartsWith("DetailBg_",StringComparison.Ordinal)?row.background:
                        original.StartsWith("DetailBuilding_",StringComparison.Ordinal)?row.icon:null;
                    if(expected==null)continue;
                    Transform target=root.transform;
                    if(!string.IsNullOrEmpty(field.path))foreach(string index in field.path.Split('/'))target=target.GetChild(int.Parse(index));
                    var image=target.GetComponent<Image>();
                    Require(image&&image.sprite==OfficialDungeonSpriteCatalog.Load(expected.file,expected.sha256),name+"/"+row.dungeonId+"/"+field.path);
                    count++;checkedTargets++;
                }
                Require(count>0,"real artwork image targets "+name+"/"+row.dungeonId);
                if(name=="DailyDungeonDialog"&&row.entry.name.StartsWith("ListImg_Map_25_",StringComparison.Ordinal))
                {
                    root.transform.SetParent(canvas.transform,false);root.SetActive(true);yield return new WaitForSeconds(.4f);
                    Canvas.ForceUpdateCanvases();var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;
                    var pixels=new Texture2D(720,1280,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,720,1280),0,0);pixels.Apply();
                    File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"current-dungeon-appearance-"+row.dungeonId+".png"),pixels.EncodeToPNG());
                    RenderTexture.active=previous;Object.Destroy(pixels);root.SetActive(false);root.transform.SetParent(staging.transform,false);
                }
            }
            Object.Destroy(root);yield return null;
        }
        Object.Destroy(staging);
        Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);
        Debug.Log("Current dungeon appearance flow passed: 45 original dungeon definitions, "+checkedTargets+" actual list/detail image assignments.");
    }
}
