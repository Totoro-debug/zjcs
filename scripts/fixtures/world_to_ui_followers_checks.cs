using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.WorldToUI;
using Zjcs.Official.ProfessionUI;
using Object=UnityEngine.Object;

public static class WorldToUiFollowersChecks
{
    static void Need(bool ok,string reason){if(!ok)throw new InvalidOperationException("Current world-to-UI: "+reason);}
    static object Get(object o,string n)=>o.GetType().GetField(n,BindingFlags.NonPublic|BindingFlags.Instance).GetValue(o);
    static void Set(object o,string n,object v)=>o.GetType().GetField(n,BindingFlags.NonPublic|BindingFlags.Instance).SetValue(o,v);
    static void Step(WorldToUIFollowerBatchUpdater updater)=>typeof(WorldToUIFollowerBatchUpdater).GetMethod("LateUpdate",BindingFlags.NonPublic|BindingFlags.Instance).Invoke(updater,null);
    static int Capture(Camera camera,string name)
    {
        Canvas.ForceUpdateCanvases();camera.Render();var rt=camera.targetTexture;var previous=RenderTexture.active;RenderTexture.active=rt;
        var image=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);image.Apply();RenderTexture.active=previous;
        int green=image.GetPixels32().Count(p=>p.g>100&&p.r<20&&p.b<20);
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),image.EncodeToPNG());Object.Destroy(image);return green;
    }
    public static IEnumerator Verify()
    {
        var root=new GameObject("Original world-to-UI ownership");root.SetActive(false);
        var cameraObject=new GameObject("Original follower test camera");cameraObject.tag="MainCamera";
        var camera=cameraObject.AddComponent<Camera>();camera.enabled=true;camera.orthographic=true;camera.orthographicSize=5;camera.transform.position=new Vector3(0,0,-10);
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(256,256,24);camera.targetTexture=rt;
        var canvasObject=new GameObject("Follower canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler));canvasObject.transform.SetParent(root.transform,false);
        var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;
        canvasObject.GetComponent<CanvasScaler>().referenceResolution=new Vector2(256,256);
        var viewport=new GameObject("Original follower viewport",typeof(RectTransform));viewport.transform.SetParent(canvasObject.transform,false);
        var prefab=new GameObject("Follower prefab",typeof(RectTransform));prefab.transform.SetParent(root.transform,false);prefab.SetActive(false);
        var followerPrefab=prefab.AddComponent<WorldToUIFollower>();Set(followerPrefab,"mRectTransform",prefab.GetComponent<RectTransform>());
        var pool=root.AddComponent<WorldToUIFollowerPool>();Set(pool,"mFollowerPrefab",followerPrefab);
        var updater=root.AddComponent<WorldToUIFollowerBatchUpdater>();Set(updater,"mCanvas",canvas);Set(updater,"mPool",pool);Set(updater,"mViewPort",viewport.transform);
        IWorldToUIManager manager=new WorldToUIManager();updater.Configure(manager);
        var before=ProfessionGameObjectPoolBridge.Provider;int created=0;
        ProfessionGameObjectPoolBridge.Provider=(scope,source,parent,stays)=>{created++;return Object.Instantiate(source,parent,stays);};
        root.SetActive(true);yield return null;Canvas.ForceUpdateCanvases();
        Need(manager.GetLastUpdater()==updater,"source enable registers the actual updater");
        var target=new GameObject("Actual moving world target");target.transform.position=new Vector3(1,1,0);
        WorldToUIFollowerAttachment Attachment(string name)
        {
            var go=new GameObject(name,typeof(RectTransform),typeof(Image));go.transform.SetParent(root.transform,false);
            go.GetComponent<RectTransform>().sizeDelta=new Vector2(20,10);go.GetComponent<Image>().color=Color.green;
            return go.AddComponent<WorldToUIFollowerAttachment>();
        }
        var first=Attachment("First attachment");var second=Attachment("Second attachment");
        first.transform.localScale=new Vector3(2,3,4);updater.AddAttachment(target.transform,first);updater.AddAttachment(target.transform,second);Step(updater);
        var follower=first.Follower;
        Need(follower!=null&&follower==second.Follower&&follower.TargetTransform==target.transform&&created==1&&first.transform.localScale==Vector3.one,
            "source shared-target pooling and attachment bind resets local scale");
        Need(follower.RectTransform==follower.GetComponent<RectTransform>()&&follower.transform.localPosition.x>0&&follower.transform.localPosition.y>0,
            "source projection moves the real follower in the camera quadrant");
        Need(Capture(camera,"world-to-ui-followers-visible.png")>20,"actual projected UGUI attachments render");
        var originalPosition=follower.transform.localPosition;target.transform.position+=Vector3.right;Step(updater);
        Need(follower.transform.localPosition.x>originalPosition.x,"source projection follows actual world movement");
        var scale=follower.transform.localScale;camera.orthographicSize=2.5f;Step(updater);
        Need(Mathf.Approximately(follower.transform.localScale.x,scale.x*2)&&follower.transform.localScale.z==1,"source camera size scales X/Y while retaining Z");
        target.transform.position=new Vector3(100,0,0);Step(updater);
        Need(follower.transform.localScale==Vector3.zero&&Capture(camera,"world-to-ui-followers-culled.png")==0,"source strict camera culling hides the rendered follower");
        manager.HideAll();Need(viewport.transform.localScale==Vector3.zero,"source manager hides the entire updater viewport");
        target.transform.position=Vector3.zero;Step(updater);Need(follower.transform.localScale==Vector3.zero,"hidden source updater defers projection");
        manager.ShowAll();Step(updater);Need(viewport.transform.localScale==Vector3.one&&follower.transform.localScale.x>0,"source show resumes projection");
        first.transform.SetParent(root.transform,false);manager.Recycle(first);Need(first.Follower==null&&second.Follower==follower,"recycling one attachment keeps the shared target active");
        var targets=new[]{target,new GameObject("Second world target"),new GameObject("Third world target")};
        var third=Attachment("Third attachment");var fourth=Attachment("Fourth attachment");updater.AddAttachment(targets[1].transform,third);updater.AddAttachment(targets[2].transform,fourth);
        var last=fourth.Follower;second.transform.SetParent(root.transform,false);manager.Recycle(second);
        Need((int)Get(updater,"mCounter")==2&&ReferenceEquals(((IList)Get(updater,"mTransformPairs"))[0].GetType().GetField("TargetTransform").GetValue(((IList)Get(updater,"mTransformPairs"))[0]),targets[2].transform),
            "source removing the first target moves the last target into its index");
        fourth.transform.SetParent(root.transform,false);manager.Recycle(fourth);third.transform.SetParent(root.transform,false);manager.Recycle(third);
        Need((int)Get(updater,"mCounter")==0,"source index remapping permits subsequent removals");
        updater.AddAttachment(target.transform,first);Need(created==3,"source follower pool reuses a returned instance");
        int unbound=0;first.OnUnbind+=()=>unbound++;first.transform.SetParent(root.transform,false);var reused=first.Follower;
        updater.RemoveFollower(reused);Need(first.Follower==null&&unbound==1,"source target removal returns the follower, unbinds and notifies attachments");
        updater.enabled=false;Need(manager.GetLastUpdater()==null,"source disable unregisters updater");
        updater.enabled=true;Need(manager.GetLastUpdater()==updater,"source re-enable registers once");
        Object.Destroy(root);Object.Destroy(targets[0]);Object.Destroy(targets[1]);Object.Destroy(targets[2]);yield return null;
        ProfessionGameObjectPoolBridge.Provider=before;Need(manager.GetLastUpdater()==null,"destroy removes the source updater from its manager");
        Object.Destroy(cameraObject);Object.Destroy(rt);yield return null;
        Debug.Log("WORLD_TO_UI_FOLLOWERS_CHECKS_PASSED");
    }
}
