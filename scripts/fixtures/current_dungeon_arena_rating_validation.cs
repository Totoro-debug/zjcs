using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonArenaRatingRunner:MonoBehaviour
{
    sealed class Language:ILocalizationTextService
    {
        readonly Func<string,string> localize;
        public Language(Func<string,string> getText){localize=getText;}
        public LanguageType CurrentLanguage=>LanguageType.zh_CN;
        public void ReloadData(){}
        public bool ContainsKey(string key)=>localize(key)!=key;
        public bool TryGetOriginalText(string key,LanguageType language,out string result){result=localize(key);return result!=key;}
        public string GetText(string key,LanguageType language,params object[] args)=>args.Length==0?localize(key):string.Format(localize(key),args);
        public string GetTextFormated(string key,LanguageType language,params object[] args)=>GetText(key,language,args);
        public void SetReplacer(ITextReplacer replacer){}
        public bool TryGetText(string key,LanguageType language,out string result)=>TryGetOriginalText(key,language,out result);
        public bool TryGetText(string key,out string result)=>TryGetOriginalText(key,CurrentLanguage,out result);
        public void AddDataProvider(ILanguageTextDataProvider provider){}
    }
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current arena rating: "+message);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var camera=new GameObject("Current native rating camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,1280,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current native rating canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var staging=new GameObject("Inactive native rating staging");staging.SetActive(false);
        var font=Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic");
        Type languageType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        using(var language=(IDisposable)Activator.CreateInstance(languageType,new object[]{font}))
        {
            var localize=languageType.GetMethod("LocalizedText",BindingFlags.Instance|BindingFlags.NonPublic);
            LanguageManager.Initialize(new Language(key=>(string)localize.Invoke(language,new object[]{key,Array.Empty<object>()})));
            var root=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/ArenaCombatRatingInfo"),staging.transform,false);
            foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
            {
                text.Localizer=key=>key.StartsWith("{")?key:(string)localize.Invoke(language,new object[]{key,Array.Empty<object>()});
                var nativeFont=text.GetComponent<TMP_Text>().font;text.FontProvider=()=>nativeFont;
            }
            var view=root.GetComponent<ArenaOpponentCombatRatingInfo>();
            var label=(WorldMultiLanguageText)typeof(ArenaOpponentCombatRatingInfo).GetField("mCombatRatingText",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(view);
            root.transform.SetParent(canvas.transform,false);
            var rect=(RectTransform)root.transform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=Vector2.zero;
            root.SetActive(true);yield return null;yield return null;Canvas.ForceUpdateCanvases();
            foreach(long value in new[]{0L,999L,10000L,1357913579L,long.MaxValue})
            {
                view.UpdateTargetInfo(null,value);string expected=CultureNumberArg.Compact(value).ToString();
                Require(label.myKey=="{0}"&&label.Text==expected,"actual native label receives original compact argument: "+value);
                view.UpdateTargetInfo(new object(),value);Require(label.Text==expected,"original unused rank argument remains irrelevant");
            }
            view.UpdateTargetInfo(null,1357913579L);Canvas.ForceUpdateCanvases();
            Frame(rect);
            yield return null;Capture(camera,texture,Path.Combine(work,"current-arena-rating-default.png"));
            // Inspect the normally inactive number slot explicitly; the production
            // prefab retains its original saved visibility and the host owns it.
            Require(!root.transform.Find("CombatRatingGo").gameObject.activeSelf&&root.transform.Find("CounteractionGo").gameObject.activeSelf,"original saved prototype visibility");
            root.transform.Find("CombatRatingGo").gameObject.SetActive(true);
            root.transform.Find("CounteractionGo").gameObject.SetActive(false);
            yield return null;Canvas.ForceUpdateCanvases();
            Frame(rect);
            Require(label.gameObject.activeInHierarchy,"number-slot visual fixture is visible");
            yield return null;Capture(camera,texture,Path.Combine(work,"current-arena-rating.png"));
            root.SetActive(false);Object.Destroy(root);yield return null;
        }
        Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);
        Require(errors==0,"runtime component errors");Debug.Log("Current native arena rating passed: complete hierarchy, actual compact-number updates, unused rank argument, refresh and render.");
    }
    static void Frame(RectTransform root)
    {
        bool first=true;var bounds=new Bounds();
        Action<Vector3> include=point=>{point=root.InverseTransformPoint(point);if(first){bounds=new Bounds(point,Vector3.zero);first=false;}else bounds.Encapsulate(point);};
        foreach(var graphic in root.GetComponentsInChildren<Graphic>())
        {
            if(!graphic.enabled)continue;
            if(graphic is TMP_Text text)
            {
                text.ForceMeshUpdate();var b=text.textBounds;
                foreach(float x in new[]{b.min.x,b.max.x})foreach(float y in new[]{b.min.y,b.max.y})include(text.transform.TransformPoint(new Vector3(x,y,0)));
            }
            else
            {
                var corners=new Vector3[4];graphic.rectTransform.GetWorldCorners(corners);foreach(var point in corners)include(point);
            }
        }
        Require(!first&&bounds.size.x>0&&bounds.size.y>0,"native rating has visible rendered bounds");
        float scale=Mathf.Min(3f,612f/bounds.size.x,1088f/bounds.size.y);root.localScale=Vector3.one*scale;root.anchoredPosition=-(Vector2)bounds.center*scale;
    }
    static void Capture(Camera camera,RenderTexture texture,string path)
    {
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;
        var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
