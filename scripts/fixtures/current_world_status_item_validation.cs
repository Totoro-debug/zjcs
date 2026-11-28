using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.RegularExpressions;
using TMPro;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.WorldUI;
using Zjcs.Combat.Official;
using Object=UnityEngine.Object;

public static class CurrentWorldStatusItemValidation
{
    [Serializable] sealed class Fixture { public string icon; public int objects; }
    sealed class Handle:IWorldStatusSpriteHandle
    {
        public Sprite Result {get;set;}
        public int Id; public List<int> Released; public bool Disposed;
        public void Dispose() {Require(!Disposed,"resource operation disposed twice");Disposed=true;Released.Add(Id);}
    }
    sealed class Loader:IWorldStatusResourceLoader
    {
        public Sprite Icon,Bg; public readonly List<string> Requested=new List<string>();
        public readonly List<int> Released=new List<int>();
        public IWorldStatusSpriteHandle LoadSprite(string path)
        {
            Requested.Add(path);Require(path=="icon"||path=="background","unexpected sprite address");
            return new Handle {Result=path=="icon"?Icon:Bg,Id=Requested.Count,Released=Released};
        }
    }
    static void Require(bool value,string reason) {if(!value)throw new InvalidDataException("Current world status: "+reason);}
    public static void Check()
    {
        var work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work,"status-item-fixture.json")));
        var prefab=Resources.Load<GameObject>("Combat/Status/BattleStatusItem");Require(prefab!=null,"current native prefab");
        var root=Object.Instantiate(prefab);var view=root.GetComponent<FightStatusItem>();
        try
        {
            Require(view!=null,"current original status component");
            Require(root.activeInHierarchy && view.enabled,"original active/enabled state");
            Require(root.GetComponentsInChildren<Transform>(true).Length==4,"all original hierarchy nodes");
            var serialized=File.ReadAllText(Path.Combine(Path.GetDirectoryName(Application.dataPath),AssetDatabase.GetAssetPath(prefab)));
            Require(Regex.Matches(serialized,@"(?m)^--- !u!").Count==fixture.objects,"all original serialized objects retained");
            Require(root.GetComponentsInChildren<Component>(true).Count(c=>!(c is MeshFilter))+root.GetComponentsInChildren<Transform>(true).Length==fixture.objects,
                "all original GameObjects and components retained");
            var filters=root.GetComponentsInChildren<MeshFilter>(true);
            Require(filters.Length==1 && filters[0].name=="StackCountText","TMP creates its own runtime text MeshFilter");
            var language=root.GetComponentInChildren<WorldMultiLanguageText>(true);
            var text=root.GetComponentInChildren<TextMeshPro>(true);
            Require(language!=null && text!=null && language.gameObject==text.gameObject && language.myKey=="{0}","original count language component and binding");
            var bg=root.transform.Find("BgImg").GetComponent<SpriteRenderer>();
            var icon=root.transform.Find("IconImg").GetComponent<SpriteRenderer>();
            var originalBg=bg.sprite;var originalIcon=AssetDatabase.LoadAssetAtPath<Sprite>(fixture.icon);
            Require(originalBg!=null && originalIcon!=null,"exact current image resources");
            foreach(int count in new[]{1,7,0,-1,int.MaxValue})
            {
                view.Show(originalIcon,originalBg,count);
                Require(icon.sprite==originalIcon && bg.sprite==originalBg,"original Sprite overload");
                Require(text.gameObject.activeSelf==(count>0),"original count visibility "+count);
                if(count>0) Require(text.text==count.ToString(),"original language count format "+count);
            }
            var loader=new Loader {Icon=originalIcon,Bg=originalBg};view.BindResources(loader);
            view.Show("icon","background",8);
            Require(loader.Requested.SequenceEqual(new[]{"icon","background"}) && text.text=="8","original typed-load and retain order");
            view.Show("",null,0);
            Require(icon.sprite==null && bg.sprite==null && !text.gameObject.activeSelf && loader.Requested.Count==2,"empty string addresses clear without loads");
            root.SetActive(false);
            Require(loader.Released.SequenceEqual(new[]{1,2}),"original disable resource disposal order: "+string.Join(",",loader.Released));
            root.SetActive(true);view.Show("icon","background",7);
            Require(text.gameObject.activeSelf && text.text=="7" && loader.Released.Count==2,"pooled reactivation resets its resource bag");
            var checkpoint=new FightBattleCheckpoint {StageId=1,MaxRound=100,RandomSeed=23};
            var unit=new FightBattleUnitState {Id=1,CharacterType=1,Hp=100,MaxHp=100};
            unit.Turn.Id=1;unit.Statuses.Add(new FightBattleStatusState {ClassId=24009,StackCount=7});checkpoint.Units.Add(unit);
            var saved=FightBattleCheckpointSerializer.Save(checkpoint);
            File.WriteAllText(Path.Combine(work,"status-view-checkpoint.json"),saved);
            var restored=FightBattleCheckpointSerializer.Load(saved);
            root.SetActive(false);Require(loader.Released.SequenceEqual(new[]{1,2,3,4}),"release before restoring the view");
            root.SetActive(true);view.Show(originalIcon,originalBg,restored.Units[0].Statuses[0].StackCount);
            Require(text.text=="7" && text.gameObject.activeSelf,"actual battle checkpoint restored into the native count view");
            Capture(root,text,Path.Combine(work,"current-world-status-item.png"));
            view.UpdateCount(0);Require(!text.gameObject.activeSelf,"pooled count hides again");
            view.UpdateCount(3);Require(text.text=="3" && text.gameObject.activeSelf,"pooled count shows again");
            Debug.Log("Current world status item passed: complete native hierarchy/components, Sprite and string loads, original count/language visibility, pooled resource disposal, exact current images and real battle checkpoint restoration.");
        }
        finally {Object.DestroyImmediate(root);}
    }
    static void Capture(GameObject root,TextMeshPro text,string path)
    {
        foreach(var t in root.GetComponentsInChildren<Transform>(true))t.gameObject.layer=31;
        text.ForceMeshUpdate(true,true);Require(text.textInfo.characterCount==1,"rendered current count glyph");
        var renderers=root.GetComponentsInChildren<Renderer>().Where(x=>x.enabled).ToArray();
        var bounds=renderers[0].bounds;foreach(var r in renderers.Skip(1))bounds.Encapsulate(r.bounds);
        var owner=new GameObject("Current status diagnostic camera");var camera=owner.AddComponent<Camera>();
        camera.orthographic=true;camera.orthographicSize=Mathf.Max(.25f,Mathf.Max(bounds.extents.x,bounds.extents.y)*1.3f);
        camera.transform.position=new Vector3(bounds.center.x,bounds.center.y,bounds.center.z-10);
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.06f,.09f,.12f);camera.cullingMask=1<<31;
        var target=new RenderTexture(512,512,24);var pixels=new Texture2D(512,512,TextureFormat.RGBA32,false);
        var previous=RenderTexture.active;camera.targetTexture=target;camera.Render();RenderTexture.active=target;
        pixels.ReadPixels(new Rect(0,0,512,512),0,0);pixels.Apply();
        Require(pixels.GetPixels32().Select(p=>(p.r<<16)|(p.g<<8)|p.b).Distinct().Count()>50,"actual rendered native status frame");
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;camera.targetTexture=null;
        Object.DestroyImmediate(pixels);Object.DestroyImmediate(target);Object.DestroyImmediate(owner);
    }
}
