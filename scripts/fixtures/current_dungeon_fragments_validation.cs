using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.World;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonFragmentsRunner : MonoBehaviour
{
    public Action<string> Completed;
    int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current fragment: "+message);}
    IEnumerator Start()
    {
        var routine=Check();
        while(true)
        {
            bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}
            if(!next)break;yield return routine.Current;
        }
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var slots=new ProfileSlotCatalog(Path.Combine(work,"dungeon-fragments-profiles"));string slot=slots.CreateSlot();
        var module=DailyDungeonModule.Open(slots,slot);
        Require(module.TryBegin(11,0,_=>true,(_,__)=>true,(_,__,___)=>true,module.Catalog.settings.DailyDungeonBuyCostItemId,
            DateTimeOffset.Now.ToUnixTimeSeconds(),out string error),error);
        Require(module.RecordRoomCleared(module.ActiveRun.currentRoomId,string.Empty),"original cleared-room boundary before next-room selection");
        var map=module.BuildRouteHudModel().Map;
        var route=new WorldDailyDungeonRoute{ColumnCount=map.columnCount,RowCount=map.rowCount,RoomArray=map.roomArray,
            CurrentRoomId=module.ActiveRun.currentRoomId,FinishedRoomIdList=new System.Collections.Generic.HashSet<int>(module.ActiveRun.clearedRoomIds)};
        foreach(int id in map.roomArray.Where(id=>id>0).Distinct())
        {var room=module.FindRoom(id);route.Rooms.Add(id,new WorldDailyDungeonRoute.Room{Id=id,Type=room.type,NextRoomIds=room.nextRoomIds});}
        OfficialDungeonUiBindingRuntime.BindRouteStyles(route);
        int nextId=route.Rooms[route.CurrentRoomId].NextRoomIds[0];
        var camera=new GameObject("Current fragment camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,1280,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current fragment canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var staging=new GameObject("Inactive current fragment staging");staging.SetActive(false);
        var font=Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic");
        Type languageType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        using(var language=(IDisposable)Activator.CreateInstance(languageType,new object[]{font}))
        {
            var localize=languageType.GetMethod("LocalizedText",BindingFlags.Instance|BindingFlags.NonPublic);
            foreach(string name in new[]{"DailyDungeonRoomItem","DailyDungeonMiniMapRoomItem","ArenaGuardSkillGridSlot","ArenaRuleAwardTitle","DailyDungeonEndTransitionEffect"})
            {
                var root=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/"+name),staging.transform,false);
                if(name=="DailyDungeonRoomItem")OfficialDungeonUiBindingRuntime.Apply(root,name);
                foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
                    text.Localizer=key=>(string)localize.Invoke(language,new object[]{key,Array.Empty<object>()});
                var room=root.GetComponent<WorldDailyDungeonRoomItem>();
                if(room)
                {
                    room.RefreshView(nextId,route,true);var style=route.Styles[route.Rooms[nextId].Type];
                    Require(room.FrameImage.sprite==style.NoPassFrame&&room.IconImage.sprite==style.NoPassIcon,"current unvisited room artwork");
                    room.ShowSelectedRoom(nextId,route);Require(room.SelectImage.gameObject.activeSelf&&room.FrameImage.sprite==style.PassFrame,"original selected room state");
                    Require(room.RoomRoadDatas.Any(r=>r.Object.activeSelf&&r.Image.color==route.RoadColors[2]),"original selected incoming road");
                }
                root.transform.SetParent(canvas.transform,false);
                if(root.transform is RectTransform rect)
                {
                    rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=Vector2.zero;
                    float fit=Mathf.Min(2.5f,612f/Mathf.Max(1,rect.rect.width),1088f/Mathf.Max(1,rect.rect.height));
                    rect.localScale=Vector3.one*fit;
                }
                root.SetActive(true);yield return null;yield return null;Canvas.ForceUpdateCanvases();
                var spriteRenderer=root.GetComponent<SpriteRenderer>();
                if(spriteRenderer)
                {
                    Require(!spriteRenderer.sprite&&spriteRenderer.sharedMaterial&&spriteRenderer.sharedMaterial.shader.isSupported,"original transition renderer retains its unassigned sprite");
                    Require(Mathf.Abs(spriteRenderer.color.r-.990566f)<.000001f&&Mathf.Abs(spriteRenderer.color.g-.042052314f)<.000001f
                        &&Mathf.Abs(spriteRenderer.color.b-.8967966f)<.000001f&&spriteRenderer.color.a==1,"native transition prototype color");
                }
                foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
                    Require(text.GetComponent<TMP_Text>().font==font&&!string.IsNullOrEmpty(text.Text),"native title current language and font");
                Capture(camera,texture,Path.Combine(work,"current-fragment-"+name+".png"));
                if(room){room.RefreshView(0,route,false);Require(room.IsEmptyRoom&&!room.SelectImage.gameObject.activeSelf,"original empty-room reset");}
                root.SetActive(false);Object.Destroy(root);yield return null;
            }
        }
        Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);
        Require(errors==0,"runtime component errors");
        Debug.Log("Current native fragment flow passed: actual current room configuration, selected road/icon states, empty-room reset, language/font and five renders.");
    }
    static void Capture(Camera camera,RenderTexture texture,string path)
    {
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;
        var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
