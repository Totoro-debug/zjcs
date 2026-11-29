using System;
using System.Collections;
using System.IO;
using System.Linq;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.State;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonRuntimeFlowRunner : MonoBehaviour
{
    public Action<string> Completed;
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
    static void Require(bool condition,string reason) { if(!condition)throw new InvalidOperationException("Current dungeon flow: "+reason); }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var slots=new ProfileSlotCatalog(Path.Combine(work,"dungeon-runtime-flow-profiles"));string slot=slots.CreateSlot();
        var module=DailyDungeonModule.Open(slots,slot);int claims=module.RemainEntries;
        Require(module.Catalog.manifest=="911_156995","actual selected runtime source");
        Require(module.TryBegin(11,0,_=>true,(_,__)=>true,(_,__,___)=>true,module.Catalog.settings.DailyDungeonBuyCostItemId,
            DateTimeOffset.Now.ToUnixTimeSeconds(),out string error),"actual route entry: "+error);
        int first=module.ActiveRun.currentRoomId;
        Require(module.RecordRoomCleared(first,string.Empty),"persist the battle-completion boundary before choosing the next room");
        var targets=module.FindRoom(first).nextRoomIds;
        Require(targets.Length>0,"original branch selection");int selected=targets[0];
        var camera=new GameObject("Current dungeon route camera").AddComponent<Camera>();
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,1280,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current dungeon route canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.WorldSpace;canvas.worldCamera=camera;
        ((RectTransform)canvas.transform).sizeDelta=new Vector2(1080,1920);
        camera.orthographic=true;camera.orthographicSize=960;camera.transform.position=new Vector3(0,0,-2000);
        camera.nearClipPlane=1;camera.farClipPlane=4000;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution=new Vector2(1080,1920);scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        var staging=new GameObject("Inactive original route staging");staging.SetActive(false);
        var prefab=Resources.Load<GameObject>("Dungeons/UI/884_156692/DailyDungeonBigMapDialog");
        Require(prefab!=null,"original route prefab");var root=Object.Instantiate(prefab,staging.transform,false);root.name="DailyDungeonBigMapDialog";
        bool clicked=false,closed=false;
        root.transform.SetParent(canvas.transform,false);root.SetActive(true);
        yield return null;yield return null;
        Canvas.ForceUpdateCanvases();
        OfficialDungeonRoutePresenter.Refresh(root,module,id=>{clicked=module.ChooseNextRoom(id);},()=>closed=true);
        yield return null;yield return null;
        Canvas.ForceUpdateCanvases();
        var target=root.GetComponentsInChildren<Button>(true).SingleOrDefault(button=>button.transform.parent!=null&&button.transform.parent.name=="Room_"+selected);
        if(!target)
        {
            Transform cell=root.GetComponentsInChildren<Transform>(true).FirstOrDefault(node=>node.name=="Room_"+selected);
            target=cell?cell.GetComponentInChildren<Button>(true):null;
        }
        Require(target!=null&&target.interactable,"actual available room button");
        var corners=new Vector3[4];((RectTransform)target.transform).GetWorldCorners(corners);
        Debug.Log("Actual available room viewport: "+camera.WorldToViewportPoint(corners[0])+" to "+camera.WorldToViewportPoint(corners[2]));
        Capture(camera,texture,work,"current-dungeon-route-select.png");
        target.onClick.Invoke();yield return null;
        Require(clicked&&module.ActiveRun.currentRoomId==selected,"actual route presenter callback and selected room");
        var reopened=DailyDungeonModule.Open(slots,slot);
        Require(reopened.ActiveRun!=null&&reopened.ActiveRun.currentRoomId==selected&&reopened.ActiveRun.clearedRoomIds.Contains(first),"cold route save restore");
        Require(reopened.RemainEntries==claims,"entry and selection do not consume claims");
        root.GetComponentsInChildren<Button>(true).Single(button=>button.name=="CloseBtn").onClick.Invoke();
        Require(closed,"actual close callback");
        Capture(camera,texture,work,"current-dungeon-route-selected.png");
        root.SetActive(false);Object.Destroy(root);Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);
        Debug.Log("Current dungeon runtime UI flow passed: real route presenter, available room input, close callback, cold save restore and uncharged entry.");
    }
    static void Capture(Camera camera,RenderTexture target,string work,string name)
    {
        Canvas.ForceUpdateCanvases();var previous=RenderTexture.active;camera.Render();RenderTexture.active=target;
        var pixels=new Texture2D(720,1280,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,720,1280),0,0);pixels.Apply();
        File.WriteAllBytes(Path.Combine(work,name),pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
