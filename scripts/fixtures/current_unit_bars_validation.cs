using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Presentation.Combat;
using Object=UnityEngine.Object;

public sealed class CurrentUnitBarsValidationRunner:MonoBehaviour
{
    public Action<string> Completed;
    string errors;
    void Log(string message,string stack,LogType kind)
    {if(kind==LogType.Error || kind==LogType.Exception || kind==LogType.Assert)errors=message+"\n"+stack;}
    IEnumerator Start()
    {
        Application.logMessageReceived+=Log;var steps=Check();string failure=null;
        while(true)
        {
            bool more=false;object next=null;
            try{more=steps.MoveNext();if(more)next=steps.Current;}catch(Exception error){failure=error.ToString();}
            if(!more || failure!=null)break;
            yield return next;
        }
        (steps as IDisposable)?.Dispose();Application.logMessageReceived-=Log;Completed(failure??errors);
    }
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException(message);}
    static void Near(Vector3 a,float[] b,string label)
    {Require(Vector3.Distance(a,new Vector3(b[0],b[1],b[2]))<.00001f,label);}
    IEnumerator Check()
    {
        var catalog=OfficialBattleHudCatalog.LoadDefault();
        var data=JsonUtility.FromJson<BattleUnitBarRuntimeData>(Resources.Load<TextAsset>("Combat/unit-bars-runtime").text);
        Require(!string.IsNullOrEmpty(data.manifest) && data.entities.Length==593,"Current complete numeric entity coverage");
        var cameraObject=new GameObject("Current unit health render camera",typeof(Camera));
        var camera=cameraObject.GetComponent<Camera>();camera.tag="MainCamera";camera.orthographic=true;
        camera.orthographicSize=1.3f;camera.transform.position=new Vector3(0,-.3f,-10);
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;
        var target=new RenderTexture(960,540,24);camera.targetTexture=target;
        var body=new GameObject("Current entity health anchor");
        OfficialBattleUnitWorldHudView hud=null;
        try
        {
            int count=0;
            foreach(var binding in data.entities)
            {
                var unit=new FightBattleUnitState{Id=999,RoleEntityId=binding.entityId,Hp=1000,MaxHp=1000,LastMaxHp=1000,
                    Resilience=70,MaxResilience=100};
                hud=OfficialBattleUnitWorldHudView.Create(catalog,unit,body.transform);
                Require(hud!=null,"Native unit layout lookup "+binding.entityId);
                foreach(var part in binding.parts)
                {
                    var node=hud.Root.Find(part.name) as RectTransform;
                    Require(node!=null,"Native unit part "+binding.entityId+" / "+part.name);
                    Near(node.localPosition,part.position,"Native part position");Near(node.localScale,part.scale,"Native part scale");
                    Require(Vector2.Distance(node.sizeDelta,new Vector2(part.size[0],part.size[1]))<.00001f,"Native part size");
                    var image=node.GetComponentInChildren<Image>(true);
                    Require(image!=null && image.sprite==catalog.FindSprite(part.spriteFile),"Current native Sprite binding");
                    Require(node.GetComponent<Canvas>().sortingOrder==32000+part.order,"Current native renderer order");
                }
                var status=hud.Root.Find("StatusLayout") as RectTransform;
                if(binding.statusLayout!=null && binding.statusLayout.position!=null && binding.statusLayout.position.Length==3)
                {Near(status.localPosition,binding.statusLayout.position,"Status position");Near(status.localScale,binding.statusLayout.scale,"Status scale");}
                unit.Hp=250;hud.Refresh(unit);hud.Tick(binding.duration+1);
                var hp=binding.parts.Single(p=>p.role=="HpSlider");
                var mask=hud.Root.Find(hp.name+"/FillMask") as RectTransform;
                Require(mask!=null && Mathf.Abs(mask.sizeDelta.x-hp.size[0]*.25f)<.00001f,"Current HP decrease mask");
                unit.Hp=750;hud.Refresh(unit);hud.Tick(binding.duration+1);
                Require(Mathf.Abs(mask.sizeDelta.x-hp.size[0]*.75f)<.00001f,"Current HP increase mask");
                hud.SetVisible(false);Require(!hud.Root.gameObject.activeSelf,"Unit health hide");hud.SetVisible(true);
                hud.Dispose();hud=null;count++;
                if(count%30==0)yield return null;
            }
            var sample=new FightBattleUnitState{Id=999,RoleEntityId=3100,Hp=700,MaxHp=1000,LastMaxHp=1000};
            hud=OfficialBattleUnitWorldHudView.Create(catalog,sample,body.transform);
            yield return null;Canvas.ForceUpdateCanvases();camera.Render();
            var prior=RenderTexture.active;RenderTexture.active=target;
            var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
            try
            {
                pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
                Require(pixels.GetPixels32().Count(p=>p.r>40 || p.g>40 || p.b>40)>250,"Actual current unit health raster");
                File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"current-unit-bars.png"),pixels.EncodeToPNG());
            }
            finally{RenderTexture.active=prior;Object.Destroy(pixels);}
            Debug.Log("Current unit health passed: all 593 layouts, actual Sprite/geometry/sorting/status slots, decrease/increase animation, visibility and render.");
        }
        finally{hud?.Dispose();Object.Destroy(body);Object.Destroy(cameraObject);Object.Destroy(target);}
    }
}
