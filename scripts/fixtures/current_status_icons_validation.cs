using System;
using System.Collections;
using System.IO;
using System.Linq;
using TMPro;
using UnityEngine;
using Zjcs.Combat.Official;
using Zjcs.Presentation.Combat;
using Object=UnityEngine.Object;

public sealed class CurrentStatusIconsValidationRunner:MonoBehaviour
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
    IEnumerator Check()
    {
        var catalog=OfficialBattleHudCatalog.LoadDefault();
        var prefab=Resources.Load<GameObject>("Combat/Status/BattleStatusItem");
        Require(prefab!=null,"Current native status item prefab");
        var sourceAtlas=prefab.GetComponentInChildren<TMP_Text>(true).font.atlasTexture;
        var sourcePixels=sourceAtlas.GetRawTextureData<byte>().ToArray();
        var data=JsonUtility.FromJson<BattleStatusIconData>(Resources.Load<TextAsset>("Combat/battle-status-icons").text);
        Require(!string.IsNullOrEmpty(data.manifest) && data.statusEntityCount==1751 && data.entries.Length==787,"Current complete status icon catalog");
        var cameraObject=new GameObject("Current status render camera",typeof(Camera));
        var camera=cameraObject.GetComponent<Camera>();camera.tag="MainCamera";camera.orthographic=true;
        camera.orthographicSize=1.3f;camera.transform.position=new Vector3(0,-.3f,-10);
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;
        var target=new RenderTexture(960,540,24);camera.targetTexture=target;
        var body=new GameObject("Current status unit anchor");OfficialBattleUnitWorldHudView hud=null;
        try
        {
            var unit=new FightBattleUnitState{Id=999,RoleEntityId=3100,Hp=700,MaxHp=1000,LastMaxHp=1000};
            hud=OfficialBattleUnitWorldHudView.Create(catalog,unit,body.transform);
            int count=0;int localized=0;
            foreach(var row in data.entries)
            {
                Require(catalog.TryGetStatusDisplay(row.statusId,out var icon,out var background,out bool above,out bool stack,
                    out bool round,out bool custom,out bool roundStart),"Current status lookup "+row.statusId);
                Require(icon==catalog.FindSprite(row.iconFile) && background==catalog.FindSprite(row.backgroundFile),"Exact current status images");
                Require(above==row.showSpriteAboveUnit && stack==row.showStackCount && round==row.showRoundReplaceStack
                    && custom==row.showCustomCount && roundStart==row.hasRoundStartComponent,"Current native status flags");
                if(!string.IsNullOrEmpty(row.iconFile))Require(icon!=null,"Current status icon is bound");
                if(!string.IsNullOrEmpty(row.backgroundFile))Require(background!=null,"Current status background is bound");
                bool details=catalog.TryGetStatusDetails(row.statusId,out string name,out string description);
                Require(details==(!string.IsNullOrEmpty(row.nameText)&&!string.IsNullOrEmpty(row.descriptionText)),"Current status localization presence");
                if(details){Require(name==row.nameText && description==row.descriptionText,"Current exact localized status text");localized++;}
                unit.Statuses.Clear();var status=new FightBattleStatusState{InstanceId=1,ClassId=row.statusId,StackCount=7,DurationRound=6};
                unit.Statuses.Add(status);hud.Refresh(unit);
                var slot=hud.Root.Find("StatusLayout");var items=slot.GetComponentsInChildren<Zjcs.Official.WorldUI.FightStatusItem>(false);
                Require(items.Length==(above?1:0),"Native above-unit visibility "+row.statusId);
                if(above)
                {
                    Require(items[0].transform.Find("IconImg").GetComponent<SpriteRenderer>().sprite==icon,"Actual current world icon");
                    Require(items[0].transform.Find("BgImg").GetComponent<SpriteRenderer>().sprite==background,"Actual current world background");
                    Require(items[0].GetComponentInChildren<TMP_Text>(true).font.atlasTexture!=sourceAtlas,"Status item owns its dynamic font atlas");
                    status.ForbiddenType=1;hud.Refresh(unit);
                    Require(slot.GetComponentsInChildren<Zjcs.Official.WorldUI.FightStatusItem>(false).Length==0,"Forbidden status hidden");
                    status.ForbiddenType=0;hud.Refresh(unit);
                    Require(slot.GetComponentsInChildren<Zjcs.Official.WorldUI.FightStatusItem>(false).Length==1,"Released status restored");
                }
                if(++count%40==0)yield return null;
            }
            Require(localized==42,"Complete current stage status localization");
            foreach(int retired in new[]{24231,25004,25007,25016})
                Require(!catalog.TryGetStatusSprites(retired,out _,out _,out _),"Retired status absent "+retired);
            unit.Statuses.Clear();int shown=0;
            foreach(var row in data.entries.Where(r=>r.showSpriteAboveUnit && !string.IsNullOrEmpty(r.iconFile)).Take(5))
                unit.Statuses.Add(new FightBattleStatusState{InstanceId=++shown,ClassId=row.statusId,StackCount=7,DurationRound=6});
            hud.Refresh(unit);yield return null;camera.Render();var prior=RenderTexture.active;RenderTexture.active=target;
            var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
            try
            {
                pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();
                Require(pixels.GetPixels32().Count(p=>p.r>40||p.g>40||p.b>40)>400,"Actual current status/unit raster");
                File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"current-status-icons.png"),pixels.EncodeToPNG());
            }
            finally{RenderTexture.active=prior;Object.Destroy(pixels);}
            unit.Statuses.Clear();hud.Refresh(unit);yield return null;
            Require(hud.Root.Find("StatusLayout").GetComponentsInChildren<Zjcs.Official.WorldUI.FightStatusItem>(false).Length==0,"Status removal clears actual native items");
            Require(sourceAtlas.GetRawTextureData<byte>().SequenceEqual(sourcePixels),"Source status font atlas remains immutable");
            var ownedFonts=hud.Root.GetComponentsInChildren<TMP_Text>(true).Select(t=>t.font).Distinct().ToArray();
            hud.Dispose();hud=null;yield return null;
            Require(ownedFonts.Length>0 && ownedFonts.All(font=>font==null),"Disposed unit releases every owned status font");
            Debug.Log("Current status icons passed: 787 exact current bindings, all native flags and actual world items, forbidden/released/removed statuses, 42 exact stage texts, four retired statuses excluded and raster.");
        }
        finally{hud?.Dispose();Object.Destroy(body);Object.Destroy(cameraObject);Object.Destroy(target);}
    }
}
