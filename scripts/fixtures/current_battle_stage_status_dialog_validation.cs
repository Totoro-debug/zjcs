#if UNITY_EDITOR
using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Combat.Official;
using Zjcs.Presentation.Combat;
using Zjcs.Official.BattleStageStatusUI;
using Zjcs.Official.WorldUI;
using Zjcs.Offline.HomeHudUI;
using Object=UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentStageStatusDialogValidation
{
    const string Key="Zjcs.CurrentStageStatusDialog";
    static CurrentStageStatusDialogValidation()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state==PlayModeStateChange.EnteredPlayMode&&SessionState.GetBool(Key,false))
                new GameObject("CurrentStageStatusFixture").AddComponent<CurrentStageStatusDialogRunner>();
        };
        EditorApplication.update+=()=>{
            if(SessionState.GetBool(Key,false)&&EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+"Deadline",float.MaxValue))
                Finish(new TimeoutException("Current stage status dialog timeout."));
        };
    }
    public static void Run()
    {
        string work=Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if(!Path.GetFullPath(Application.dataPath).StartsWith(work+Path.DirectorySeparatorChar))throw new InvalidOperationException("Owned isolated project required.");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Key,true);SessionState.SetFloat(Key+"Deadline",(float)EditorApplication.timeSinceStartup+180);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key,false);
        if(error!=null)Debug.LogException(error);
        else Debug.Log("CURRENT_STAGE_STATUS_DIALOG_PASSED: current catalog version, actual native dialog, localized rows, scroll, scale update, popup clips and mask-close input; isolated capture uses a process-owned render target.");
        EditorApplication.Exit(error==null?0:1);
    }
}
public sealed class CurrentStageStatusDialogRunner:MonoBehaviour
{
    Camera cameraUi;RenderTexture target;EventSystem events;int errors;
    IEnumerator Start()
    {
        Application.runInBackground=true;AudioListener.volume=0;
        Application.logMessageReceived+=(message,trace,type)=>{if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;};
        var stack=new Stack<IEnumerator>();stack.Push(Check());
        while(stack.Count>0)
        {
            bool more;object current=null;
            try{more=stack.Peek().MoveNext();if(more)current=stack.Peek().Current;}
            catch(Exception e){CurrentStageStatusDialogValidation.Finish(e);yield break;}
            if(!more){stack.Pop();continue;}if(current is IEnumerator nested){stack.Push(nested);continue;}yield return current;
        }
        CurrentStageStatusDialogValidation.Finish(errors==0?null:new Exception("Unexpected Unity errors: "+errors));
    }
    IEnumerator Check()
    {
        var cameraObject=new GameObject("StageStatusCamera",typeof(Camera),typeof(AudioListener));cameraObject.tag="MainCamera";
        cameraUi=cameraObject.GetComponent<Camera>();cameraUi.orthographic=true;cameraUi.clearFlags=CameraClearFlags.SolidColor;cameraUi.backgroundColor=new Color(.15f,.24f,.28f);cameraUi.transform.position=new Vector3(0,0,-10);
        target=new RenderTexture(608,1080,24);target.Create();cameraUi.targetTexture=target;
        var canvas=new GameObject("StageStatusCanvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=cameraUi;canvas.planeDistance=1;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,1920);scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        events=new GameObject("StageStatusEventSystem",typeof(EventSystem)).GetComponent<EventSystem>();
        var fonts=OfflineHomeHudAssets.LoadDefault().CreateFontService();fonts.Initialize();
        var catalog=OfficialBattleHudCatalog.LoadDefault();fonts.SetupFont(catalog.Font);
        var ids=new List<int>{26030,26004,26005,26006,26007,26008,26009,26010,26011,26012,26013,26014,26015,26016};
        var checkpoint=new FightBattleCheckpoint{PreparationPending=true};
        var view=OfficialBattleStageStatusDialogView.Open(canvas.transform,catalog,ids,checkpoint);
        float deadline=Time.realtimeSinceStartup+8;
        while(view&&!view.IsReady&&Time.realtimeSinceStartup<deadline)yield return null;
        Require(view&&view.IsReady,"actual window, current catalog and original popup open");
        var popup=view.GetComponent<WorldPopupWindow>();Require(popup.mShowClip&&popup.mHideClip,"original popup clips");
        var scroll=view.GetComponentInChildren<LoopVerticalScrollRect>();Require(scroll&&scroll.totalCount==ids.Count,"original virtual list count");
        var rows=scroll.content.GetComponentsInChildren<FightStageStatusDialogItemUI>();Require(rows.Length>0&&rows.Length<ids.Count,"native row virtualization");
        var text=rows[0].transform.Find("Labels/ContentText").GetComponent<TMP_Text>();
        Require(text.text.Contains("战斗开始后计算具体效果。"),"current preparing description: "+text.text);
        Capture("current-stage-status-preparing.png");
        checkpoint.PreparationPending=false;view.Refresh(checkpoint,.875d);yield return null;
        Require(text.text.Contains("87.5%"),"scale notification updates the original row: "+text.text);
        Capture("current-stage-status-updated.png");
        string[] before=rows.Select(row=>row.transform.Find("Labels/NameText").GetComponent<TMP_Text>().text).ToArray();
        for(int i=0;i<20;i++){var pointer=new PointerEventData(events){scrollDelta=new Vector2(0,-40)};ExecuteEvents.Execute(scroll.gameObject,pointer,ExecuteEvents.scrollHandler);yield return null;}
        for(int i=0;i<20;i++)yield return null;
        var after=scroll.content.GetComponentsInChildren<FightStageStatusDialogItemUI>().Select(row=>row.transform.Find("Labels/NameText").GetComponent<TMP_Text>().text).ToArray();
        Require(!before.SequenceEqual(after),"process-local wheel input changes visible native rows");Capture("current-stage-status-scrolled.png");
        yield return new WaitForSeconds(.7f);
        var mask=canvas.GetComponentsInChildren<Button>(true).First(button=>button.name=="BlurMask");
        Require(mask.IsInteractable(),"original blur-mask button is interactable");
        var click=new PointerEventData(events){button=PointerEventData.InputButton.Left};
        ExecuteEvents.Execute(mask.gameObject,click,ExecuteEvents.pointerDownHandler);
        ExecuteEvents.Execute(mask.gameObject,click,ExecuteEvents.pointerUpHandler);
        ExecuteEvents.Execute(mask.gameObject,click,ExecuteEvents.pointerClickHandler);
        deadline=Time.realtimeSinceStartup+5;while(view&&Time.realtimeSinceStartup<deadline)yield return null;
        Require(!view,"native mask closes and releases the dialog");Capture("current-stage-status-closed.png");
        fonts.Dispose();cameraUi.targetTexture=null;target.Release();Object.Destroy(target);
    }
    void Capture(string name)
    {
        Canvas.ForceUpdateCanvases();cameraUi.Render();var previous=RenderTexture.active;RenderTexture.active=target;
        var texture=new Texture2D(target.width,target.height,TextureFormat.RGB24,false);texture.ReadPixels(new Rect(0,0,target.width,target.height),0,0);texture.Apply();RenderTexture.active=previous;
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),name),texture.EncodeToPNG());Object.Destroy(texture);
    }
    static void Require(bool condition,string message){if(!condition)throw new InvalidOperationException(message);}
}
#endif
