using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Offline.TreasureUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

[InitializeOnLoad]
public static class MultiLoopScrollValidation
{
    private const string Active="Zjcs.MultiLoopScroll.Active";
    private static string Work=>Environment.GetEnvironmentVariable("ZJCS_MULTI_SCROLL_OUTPUT");
    private static int checks,errors,expectedErrors;
    private static EditorWindow[] views;
    private sealed class Runner:MonoBehaviour
    {
        private IEnumerator Start()
        {
            var stack=new Stack<IEnumerator>();stack.Push(Steps());
            while(stack.Count>0){var step=stack.Peek();bool next;try{next=step.MoveNext();}catch(Exception error){Finish(error);yield break;}
                if(!next){stack.Pop();continue;}if(step.Current is IEnumerator nested)stack.Push(nested);else yield return step.Current;}
            Finish(errors==0?null:new Exception("Unexpected Unity errors: "+errors));
        }
    }
    static MultiLoopScrollValidation()
    {
        EditorApplication.playModeStateChanged+=state=>{
            if(state!=PlayModeStateChange.EnteredPlayMode||!SessionState.GetBool(Active,false))return;
            Application.runInBackground=true;AudioListener.volume=0;Application.logMessageReceived+=Log;
            views=Resources.FindObjectsOfTypeAll(typeof(EditorWindow).Assembly.GetType("UnityEditor.GameView")).Cast<EditorWindow>().ToArray();
            new GameObject("Mixed original scroll verification").AddComponent<Runner>();
        };
        EditorApplication.update+=()=>{
            if(!SessionState.GetBool(Active,false))return;
            if(EditorApplication.isPlaying){EditorApplication.QueuePlayerLoopUpdate();foreach(var view in views??Array.Empty<EditorWindow>())if(view)view.Repaint();}
            if(EditorApplication.timeSinceStartup>SessionState.GetFloat(Active+".Deadline",float.MaxValue))Finish(new TimeoutException("Mixed original scroll verification timed out."));
        };
    }
    public static void Run()
    {
        string project=Environment.GetEnvironmentVariable("ZJCS_MULTI_SCROLL_PROJECT");
        if(string.IsNullOrEmpty(project)||Path.GetFullPath(Application.dataPath)!=Path.Combine(Path.GetFullPath(project),"Assets")||string.IsNullOrEmpty(Work))
            throw new InvalidOperationException("Use the explicit independent source project.");
        PlayerSettings.runInBackground=true;UnityEditorInternal.ProfilerDriver.enabled=false;DockGameViewWithoutFocus();
        typeof(Zjcs.Editor.Home.HomeAcceptanceLauncher).GetMethod("ConfigurePortraitGameView",BindingFlags.Static|BindingFlags.NonPublic).Invoke(null,new object[]{675,1463});
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Active,true);SessionState.SetFloat(Active+".Deadline",(float)EditorApplication.timeSinceStartup+600);EditorApplication.EnterPlaymode();
    }
    private static void Require(bool value,string detail){checks++;if(!value)throw new InvalidOperationException(detail);}
    private static void Log(string text,string stack,LogType type)
    {
        if(type==LogType.Error&&expectedErrors>0&&text.StartsWith("LoopScrollMultiPrefabSource;找不到第")){expectedErrors--;return;}
        if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert||text.Contains("was not found in the ["))errors++;
    }
    private sealed class Marker:MonoBehaviour {public bool Injected;public int Index;}
    private sealed class Pool:LoopScrollMultiPrefabSource
    {
        public int Borrows,Returns;
        public int Pooled=>mGameObjectPools.Where(pool=>pool!=null).Sum(pool=>pool.Count);
        public override GameObject GetObject(int index){Borrows++;return base.GetObject(index);}
        public override void ReturnObject(Transform row,int index){Returns++;base.ReturnObject(row,index);}
    }
    private sealed class Data:LoopScrollMultiDataSource
    {
        public TMP_FontAsset Font;public OfflineTreasureSlotsAssets Language;public bool UsesFactory;
        public readonly HashSet<int> Instances=new HashSet<int>();
        public readonly Dictionary<int,int> LastIndices=new Dictionary<int,int>();
        public int ChangedBindings,Provides;
        public static int Type(int index)=>index%4==0?0:1;
        public void Bind(GameObject row)
        {
            foreach(var label in row.GetComponentsInChildren<WorldMultiLanguageText>(true))
            {label.FontProvider=()=>Font;label.Localizer=Language.Text;}
        }
        public void ProvideData(Transform row,int index)
        {
            Provides++;var marker=row.GetComponent<Marker>()??row.gameObject.AddComponent<Marker>();
            Require(!UsesFactory||marker.Injected,"Owning scope injects the row before original ProvideData.");
            Require(row.name.StartsWith(Type(index)==0?"CenterHintContent":"NotGotTip"),"Mixed-prefab type is selected by final data index.");
            if(LastIndices.TryGetValue(row.GetInstanceID(),out int old)&&old!=index)ChangedBindings++;
            LastIndices[row.GetInstanceID()]=index;Instances.Add(row.GetInstanceID());marker.Index=index;
            Bind(row.gameObject);var label=row.GetComponentInChildren<WorldMultiLanguageText>(true);
            var geometry=row.GetComponent<LayoutElement>()??row.gameObject.AddComponent<LayoutElement>();
            geometry.preferredWidth=Type(index)==0?120:190;geometry.preferredHeight=Type(index)==0?84:152;
            if(Type(index)==0){var hint=row.GetComponent<Zjcs.Official.ProfessionUI.ItemIconAttachmentHint>();hint.SetCenterHintObjActive(true);hint.SetKey("treasure_common_unactivate");}
            else label.SetKey("ui_ItemIcon_not_got");
        }
    }
    private static RectTransform Rect(string name,Transform parent,Vector2 size)
    {
        var node=new GameObject(name,typeof(RectTransform));node.transform.SetParent(parent,false);
        var rect=(RectTransform)node.transform;rect.sizeDelta=size;return rect;
    }
    private static IEnumerator Settle(){for(int i=0;i<4;i++)yield return null;Canvas.ForceUpdateCanvases();}
    private static IEnumerator Steps()
    {
        float deadline=Time.realtimeSinceStartup+15;while((Screen.width!=675||Screen.height!=1463)&&Time.realtimeSinceStartup<deadline)yield return null;
        Require(Screen.width==675&&Screen.height==1463,"Independent portrait renderer.");
        var camera=new GameObject("Validation framebuffer clear").AddComponent<Camera>();
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;camera.cullingMask=0;camera.orthographic=true;
        new GameObject("Process-local scroll events",typeof(EventSystem));
        var canvas=new GameObject("Original mixed scroll fixture",typeof(RectTransform),typeof(Canvas),typeof(GraphicRaycaster));
        canvas.GetComponent<Canvas>().renderMode=RenderMode.ScreenSpaceOverlay;
        var language=Resources.Load<OfflineTreasureSlotsAssets>("Treasure/NativePanelRows/OfflineTreasurePanelAssets");
        var font=AssetDatabase.LoadAssetAtPath<TMP_FontAsset>("Assets/Official/ProfessionUI/Native/TextMesh Pro/Assets/Fonts & Materials/FZY4K SDF - dynamic.asset");
        var face=AssetDatabase.LoadAssetAtPath<Font>("Assets/Official/ProfessionUI/Fonts/FZY4K.TTF");
        Require(language&&font&&face,"Actual original text catalog, font and face.");
        typeof(TMP_FontAsset).GetField("m_SourceFontFile",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(font,face);
        var prefabs=new[]{"CenterHintContent","NotGotTip"}.Select(name=>AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Official/ProfessionUI/Native/Prefabs/UI/Item/Attachments/"+name+".prefab")).ToList();
        Require(prefabs.All(value=>value),"Two actual original native control hierarchies, with distinct templates.");
        int caseIndex=0;
        foreach(bool horizontal in new[]{false,true})foreach(bool reverse in new[]{false,true})
        {
            var root=Rect("Mixed source scroll",canvas.transform,horizontal?new Vector2(560,240):new Vector2(400,920));root.gameObject.SetActive(false);
            var viewport=Rect("Viewport",root,root.sizeDelta);viewport.gameObject.AddComponent<RectMask2D>();
            var content=Rect("Content",viewport,Vector2.zero);
            content.anchorMin=content.anchorMax=new Vector2(0,1);content.pivot=new Vector2(0,1);
            content.anchoredPosition=Vector2.zero;content.sizeDelta=horizontal?new Vector2(0,240):new Vector2(400,0);
            HorizontalOrVerticalLayoutGroup layout=horizontal?(HorizontalOrVerticalLayoutGroup)content.gameObject.AddComponent<HorizontalLayoutGroup>():content.gameObject.AddComponent<VerticalLayoutGroup>();
            layout.spacing=12;layout.childControlWidth=true;layout.childControlHeight=true;
            layout.childForceExpandWidth=!horizontal;layout.childForceExpandHeight=horizontal;
            var fitter=content.gameObject.AddComponent<ContentSizeFitter>();
            if(horizontal)fitter.horizontalFit=ContentSizeFitter.FitMode.PreferredSize;else fitter.verticalFit=ContentSizeFitter.FitMode.PreferredSize;
            LoopScrollRectMulti scroll=horizontal?(LoopScrollRectMulti)root.gameObject.AddComponent<LoopHorizontalScrollRectMulti>():root.gameObject.AddComponent<LoopVerticalScrollRectMulti>();
            scroll.content=content;scroll.viewport=viewport;scroll.horizontal=horizontal;scroll.vertical=!horizontal;scroll.reverseIndex=reverse;
            var pool=new Pool{Prefabs=new List<GameObject>(prefabs){null}};scroll.DefaultPrefabSource=pool;
            var data=new Data{Font=font,Language=language,UsesFactory=true};scroll.dataSource=data;
            int creates=0;
            scroll.InstantiatePrefab=(prefab,parent,world)=>{
                Require(parent&&!parent.gameObject.activeInHierarchy&&!world,"Original pool instantiates under its inactive scope.");
                var row=Object.Instantiate(prefab,parent,world);row.AddComponent<Marker>().Injected=true;data.Bind(row);creates++;
                // Only validation cell geometry varies; both native control hierarchies and styling remain original.
                var cell=row.AddComponent<LayoutElement>();cell.preferredWidth=prefab==prefabs[0]?120:190;cell.preferredHeight=prefab==prefabs[0]?84:152;
                return row;
            };
            scroll.OnGetPrefabIdxByItemIdx+=Data.Type;root.gameObject.SetActive(true);scroll.totalCount=91;
            bool complete=false;scroll.RefillCells(0,0,()=>complete=true);yield return Settle();
            Require(complete&&content.childCount>0&&content.childCount<91,"Original refill creates only the visible mixed rows, then calls completion.");
            Require(scroll.GetPrefabIdxByItemIdx(0)==Data.Type(reverse?90:0),"Public prefab query applies reverse index exactly once.");
            foreach(Transform row in content){var label=row.GetComponentInChildren<TMP_Text>(true);label.ForceMeshUpdate();Require(label.textInfo.characterCount>0,"Original Chinese controls generate visible text geometry.");}
            if(caseIndex==0)yield return Capture("01-original-mixed-controls");
            var initial=data.Instances.ToArray();
            scroll.RefillCells(45);yield return Settle();
            Require(data.Instances.Intersect(initial).Any()&&data.ChangedBindings>0&&pool.Returns>0,"Far refill recycles and rebinds the original per-template pools.");
            Require(content.Cast<Transform>().All(row=>row.gameObject.activeSelf&&row.GetComponent<Marker>().Index>=0&&row.GetComponent<Marker>().Index<91),"Borrowed rows remain active with valid final data indices.");
            scroll.RefillCells(20);yield return Settle();
            int oldStart=scroll.ItemTypeStart;Vector2 point=RectTransformUtility.WorldToScreenPoint(null,viewport.TransformPoint(viewport.rect.center));
            var pointer=new PointerEventData(EventSystem.current){button=PointerEventData.InputButton.Left,position=point,pressPosition=point,pointerId=-1};
            ExecuteEvents.Execute(root.gameObject,pointer,ExecuteEvents.initializePotentialDrag);ExecuteEvents.Execute(root.gameObject,pointer,ExecuteEvents.beginDragHandler);
            pointer.position+=horizontal?new Vector2(-420,0):new Vector2(0,420);
            ExecuteEvents.Execute(root.gameObject,pointer,ExecuteEvents.dragHandler);ExecuteEvents.Execute(root.gameObject,pointer,ExecuteEvents.endDragHandler);
            yield return Settle();scroll.StopMovement();
            Require(scroll.ItemTypeStart!=oldStart,"Process-local simulated drag advances the original virtualized viewport.");
            int physicalTarget=reverse?90-60:60;
            scroll.ScrollToCellWithinTime(60,.25f);float end=Time.realtimeSinceStartup+5;
            while(!(scroll.ItemTypeStart<=physicalTarget&&scroll.ItemTypeEnd>physicalTarget)&&Time.realtimeSinceStartup<end)yield return null;
            yield return new WaitForSeconds(.4f);scroll.StopScroll();scroll.StopMovement();
            Require(scroll.ItemTypeStart<=physicalTarget&&scroll.ItemTypeEnd>physicalTarget,"Original timed jump reaches the target logical row.");
            if(caseIndex==2)yield return Capture("02-original-horizontal-mixed-controls");
            scroll.ClearCells();yield return Settle();
            Require(content.childCount==0&&scroll.totalCount==0&&pool.Pooled==creates,"Clear returns every created row to its original template pool.");
            root.gameObject.SetActive(false);root.gameObject.SetActive(true);scroll.totalCount=13;scroll.RefillCells();yield return Settle();
            Require(content.childCount>0&&creates<25,"Reopen keeps the bounded original object pools.");
            scroll.ClearCells();
            var custom=new Pool();scroll.PrefabSource=custom;
            Require(ReferenceEquals(custom.Prefabs,pool.Prefabs),"Replacement source inherits the original default prefab list by reference.");
            scroll.totalCount=8;scroll.RefillCells();yield return Settle();
            Require(content.childCount>0&&custom.Borrows>0,"An injected replacement source drives the actual scroll.");
            // Select the intentionally missing template through a separate pool's selector.
            var missing=new Pool{Prefabs=new List<GameObject>{null}};missing.Init(root,_=>0,null);
            expectedErrors++;Require(missing.GetObject(0)==null&&expectedErrors==0,"Original null prefab slot logs and returns null.");
            expectedErrors++;missing.ReturnObject(root,0);Require(expectedErrors==0,"Original null prefab return branch reports its error.");
            scroll.ClearCells();int factoryCreates=creates;data.UsesFactory=false;scroll.InstantiatePrefab=null;
            var direct=new Pool();scroll.PrefabSource=direct;scroll.totalCount=8;scroll.RefillCells();yield return Settle();
            Require(direct.Borrows>0&&content.childCount>0&&creates==factoryCreates,"Default direct Unity instantiation remains usable without an injected factory.");
            scroll.ClearCells();Object.Destroy(root.gameObject);yield return null;caseIndex++;
        }
        Object.Destroy(canvas);Object.Destroy(camera.gameObject);yield return null;
    }
    private static void Finish(Exception error)
    {
        SessionState.SetBool(Active,false);Application.logMessageReceived-=Log;
        if(error==null){File.WriteAllText(Path.Combine(Work,"result.json"),"{\"success\":true,\"checks\":"+checks+"}");Debug.Log("MULTI_LOOP_SCROLL_PASSED: "+checks);}
        else Debug.LogException(error);EditorApplication.Exit(error==null?0:1);
    }
    private static IEnumerator Capture(string name)
    {
        yield return new WaitForEndOfFrame();var texture=new Texture2D(Screen.width,Screen.height,TextureFormat.RGBA32,false);
        texture.ReadPixels(new Rect(0,0,Screen.width,Screen.height),0,0);texture.Apply();
        File.WriteAllBytes(Path.Combine(Work,name+".png"),texture.EncodeToPNG());
        File.WriteAllLines(Path.Combine(Work,name+"-render.txt"),Object.FindObjectsOfType<TMP_Text>().Select(label=>
            label.name+" text="+label.text+" rect="+label.rectTransform.rect+" pos="+label.transform.position+" culled="+label.canvasRenderer.cull+" canvas="+label.canvas.name+" order="+label.canvas.sortingOrder));
        int colored=texture.GetPixels32().Count(pixel=>pixel.g>pixel.r+2&&pixel.r>pixel.b+40);Object.Destroy(texture);
        Require(colored>100,"Actual source hint pixels are visible, with no overlay or clipping hiding the scroll: "+colored);
    }
    // Shared native validation helpers are injected from the existing portrait-window fixture.
    // NATIVE_VALIDATION_HELPERS
}
