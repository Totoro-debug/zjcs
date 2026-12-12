using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.DungeonImages;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonResultGradesRunner:MonoBehaviour
{
    [Serializable] sealed class Fixture{public Binding[] bindings;}
    [Serializable] sealed class Binding{public int grade;public string name;}
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current result grades: "+message);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work,"dungeon-result-grades-fixture.json")));
        var catalog=Resources.Load<OfficialDungeonResultGradeCatalog>(OfficialDungeonResultGradeCatalog.ResourcePath);
        Require(catalog&&!string.IsNullOrEmpty(catalog.Manifest)&&catalog.Entries.Length==fixture.bindings.Length,"actual current generic result-grade catalog");
        var camera=new GameObject("Current result grade camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var target=new RenderTexture(900,1280,24);camera.targetTexture=target;
        var canvas=new GameObject("Current result grade canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        int index=0;
        foreach(var row in fixture.bindings.OrderBy(row=>row.grade))
        {
            var sprite=OfficialDungeonResultGradeCatalog.Find(row.grade);Require(sprite&&sprite.name==row.name,"actual configured grade selection: "+row.grade);
            Require(sprite==catalog.Entries.Single(e=>e.Grade==row.grade).Sprite&&sprite==OfficialDungeonResultGradeCatalog.Find(row.grade),"shared catalog asset lifetime");
            if(row.grade==0)continue;
            var go=new GameObject(row.name,typeof(RectTransform),typeof(CanvasRenderer),typeof(Image));go.transform.SetParent(canvas.transform,false);
            var image=go.GetComponent<Image>();image.sprite=sprite;image.preserveAspect=true;
            var rect=image.rectTransform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.sizeDelta=new Vector2(360,235);rect.anchoredPosition=new Vector2(index%2==0?-220:220,480-(index/2)*330);index++;
        }
        Require(OfficialDungeonResultGradeCatalog.Find(0)==OfficialDungeonResultGradeCatalog.Find(3),"original no-grade and D mapping is preserved");
        Require(OfficialDungeonResultGradeCatalog.Find(-1)==null&&OfficialDungeonResultGradeCatalog.Find(int.MaxValue)==null,"unknown grades retain absent-sprite behavior");
        yield return null;yield return null;Canvas.ForceUpdateCanvases();
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=target;
        var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
        var colors=pixels.GetPixels32();var background=colors[0];Require(colors.Count(c=>Math.Abs(c.r-background.r)+Math.Abs(c.g-background.g)+Math.Abs(c.b-background.b)>60)>20000,"actual current result grade images render");
        File.WriteAllBytes(Path.Combine(work,"current-dungeon-result-grades.png"),pixels.EncodeToPNG());RenderTexture.active=previous;
        Object.Destroy(pixels);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(target);yield return null;
        Require(errors==0,"runtime errors");Debug.Log("Current result grade flow passed: all eight current grade mappings, seven original sprites, actual typed Resources catalog, shared lifetime, unknown-grade behavior and UGUI render.");
    }
}
