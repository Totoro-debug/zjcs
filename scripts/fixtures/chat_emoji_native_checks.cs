using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEngine;
using UnityEngine.UI;
using TMPro;
using Spine.Unity;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.LanguageGraphics;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.World.NativeChatEmoji;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Object=UnityEngine.Object;

public static partial class ChatEmojiChecks
{
    sealed class LanguagePort:ILanguageTypeService
    {
        LanguageType current=LanguageType.zh_CN;
        public LanguageType CurrentLanguage {get=>current;set{current=value;OnLanguageChanged?.Invoke(value);}}
        public bool IsShowLanguageKey{get;set;}public bool IsShowMissingKeyText{get;set;}
        public event Action<LanguageType> OnLanguageChanged;
        public int Count=>OnLanguageChanged?.GetInvocationList().Length??0;
    }
    [Serializable]sealed class TextEntry {public string key,text;}
    [Serializable]sealed class TextData {public TextEntry[] texts;}
    sealed class TextPort:ILocalizationTextService
    {
        readonly Dictionary<string,string> texts;
        public TextPort(Dictionary<string,string> texts){this.texts=texts;}
        public LanguageType CurrentLanguage=>LanguageType.zh_CN;
        public void ReloadData(){}
        public bool ContainsKey(string key)=>texts.ContainsKey(key);
        public bool TryGetOriginalText(string key,LanguageType language,out string result)=>texts.TryGetValue(key,out result);
        public string GetText(string key,LanguageType language,params object[] args){var text=key=="{0}"?key:texts[key];return args==null||args.Length==0?text:string.Format(text,args);}
        public string GetTextFormated(string key,LanguageType language,params object[] args)=>GetText(key,language,args);
        public void SetReplacer(ITextReplacer value)=>throw new NotSupportedException();
        public bool TryGetText(string key,LanguageType language,out string result)=>texts.TryGetValue(key,out result);
        public bool TryGetText(string key,out string result)=>texts.TryGetValue(key,out result);
        public void AddDataProvider(ILanguageTextDataProvider value)=>throw new NotSupportedException();
    }
    sealed class TrackedResources:IProfessionImageResourceLoader
    {
        readonly IProfessionImageResourceLoader inner;
        readonly List<Func<bool>> released=new List<Func<bool>>();
        public int Open=>released.Count(f=>!f());
        public TrackedResources(IProfessionImageResourceLoader inner){this.inner=inner;}
        IProfessionAssetOperation<T> Track<T>(IProfessionAssetOperation<T> op)where T:Object{released.Add(()=>!op.IsValid);Need(op.Status==2&&op.Result,"actual native resource exists");return op;}
        public IProfessionAssetOperation<T> LoadAsset<T>(string p)where T:Object=>Track(inner.LoadAsset<T>(p));
        public IProfessionAssetOperation<T> LoadAssetAsync<T>(string p)where T:Object=>Track(inner.LoadAssetAsync<T>(p));
        public IProfessionAssetOperation<T> LoadAssetByGuid<T>(string p)where T:Object=>Track(inner.LoadAssetByGuid<T>(p));
        public IProfessionAssetOperation<T> LoadAssetAsyncByGuid<T>(string p)where T:Object=>Track(inner.LoadAssetAsyncByGuid<T>(p));
    }
    static void Field(object owner,string name,object value)
    {
        for(var t=owner.GetType();t!=null;t=t.BaseType){var f=t.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(f!=null){f.SetValue(owner,value);return;}}
        throw new MissingFieldException(name);
    }
    static void Capture(Camera camera,int id,bool locked)
    {
        Canvas.ForceUpdateCanvases();camera.Render();var previous=RenderTexture.active;var rt=camera.targetTexture;RenderTexture.active=rt;
        var image=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);image.Apply();RenderTexture.active=previous;
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"chat-emoji-"+id+"-"+(locked?"locked":"open")+".png"),image.EncodeToPNG());
        int pixels=image.GetPixels32().Count(p=>p.r>8||p.g>8||p.b>8);Object.Destroy(image);Need(pixels>30,"actual original emoji renders pixels "+id+" locked="+locked);
    }
    static IEnumerator VerifyNative(MainlineSharedWorld world,List<Row> rows)
    {
        var assets=Resources.Load<NativeChatEmojiAssetCatalog>("ChatEmoji/Assets");Need(assets&&assets.Resources,"original native emoji catalog and mask configuration");
        var resources=new TrackedResources(new OfflineProfessionImageResourceLoader(assets.Resources));var paths=new HashSet<string>(assets.Resources.Entries.Select(e=>e.Path));
        using var tmpResources=new NativeChatEmojiTmpResources(new OfflineProfessionImageResourceLoader(assets.Resources),assets.Resources);
        var fonts=new FontAssetFontService(new OfflineProfessionImageResourceLoader(assets.Resources),assets.FontConfig.Deserialize);
        var language=new LanguagePort();var languageType=world.Assemblies.CommonType("ChatEmojiInfo").GetMethod("GetSubResPath").GetParameters()[0].ParameterType;
        var texts=JsonUtility.FromJson<TextData>(Resources.Load<TextAsset>("ChatEmoji/texts").text).texts.ToDictionary(e=>e.key,e=>e.text);
        var managerField=typeof(LanguageManager).GetField("sInstance",BindingFlags.Static|BindingFlags.NonPublic);var previousManager=managerField.GetValue(null);LanguageManager.Initialize(new TextPort(texts));
        var images=new HashSet<Image>();var priorImages=ProfessionImageResourceBridge.Provider;ProfessionImageResourceBridge.Provider=image=>images.Contains(image)?resources:priorImages(image);
        void Inject(GameObject root)
        {
            foreach(var image in root.GetComponentsInChildren<Image>(true))images.Add(image);
            foreach(var control in root.GetComponentsInChildren<CustomScaleByLanguageType>(true))control.Configure(language);
            foreach(var text in root.GetComponentsInChildren<TMP_Text>(true))fonts.SetupFont(text.font);
            foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=key=>key=="{0}"?key:texts[key];
        }
        var services=new NativeChatEmojiServices(world.Assemblies,resources,()=>Enum.ToObject(languageType,(int)language.CurrentLanguage),()=>assets.EmojiMaskColor,paths.Contains,Inject);
        var cameraObject=new GameObject("Original emoji validation camera");var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.transform.position=new Vector3(0,0,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(576,1024,24);camera.targetTexture=rt;
        var canvasObject=new GameObject("Original emoji validation canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler));var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;var scaler=canvasObject.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;scaler.referenceResolution=new Vector2(1080,1920);
        var owner=new GameObject("Original emoji item fixture",typeof(RectTransform));owner.transform.SetParent(canvasObject.transform,false);owner.SetActive(false);var item=owner.AddComponent<ChatEmojiItem>();Field(item,"mSlot",owner.GetComponent<RectTransform>());item.Configure(services);owner.SetActive(true);
        foreach(int id in new[]{1,201,301,400,101,441})
        {
            var info=services.Emoji(id);item.Init(id);yield return null;yield return null;
            var current=(ChatEmojiUIBase)Get(item,"mEmojiUI");Need(current&&ReferenceEquals(Get(current,"mInfo"),Get(item,"mInfo")),"item passes exact config facade into the original renderer "+id);
            Need(current.transform.parent==owner.transform&&current.transform.localPosition==Vector3.zero&&current.transform.localRotation==Quaternion.identity&&current.transform.localScale==Vector3.one,"original UI instantiate resets local transform "+id);
            CheckRenderer(current,info,false,assets.EmojiMaskColor);Capture(camera,id,false);
            var old=current;item.Init(info,true);yield return null;yield return null;current=(ChatEmojiUIBase)Get(item,"mEmojiUI");Need(!old&&current&&ReferenceEquals(Get(current,"mInfo"),info),"reinit destroys prior child and retains supplied original config facade "+id);
            CheckRenderer(current,info,true,assets.EmojiMaskColor);Capture(camera,id,true);
            owner.SetActive(false);yield return null;Need(!current&&Get(item,"mEmojiUI")==null&&resources.Open==0&&language.Count==0,"disable destroys original child, releases all native handles and language callbacks "+id);
            owner.SetActive(true);yield return null;Need(Get(item,"mEmojiUI")!=null,"enable recreates initialized source item "+id);owner.SetActive(false);yield return null;Need(resources.Open==0,"recreated source resources release "+id);owner.SetActive(true);
        }
        owner.SetActive(false);Object.Destroy(owner);Object.Destroy(canvasObject);Object.Destroy(cameraObject);Object.Destroy(rt);yield return null;
        Need(resources.Open==0&&language.Count==0,"all renderer ownership closes");fonts.Dispose();tmpResources.Dispose();Need(tmpResources.OpenHandles==0,"TMP scene resource scope releases its retained source operations");ProfessionImageResourceBridge.Provider=priorImages;managerField.SetValue(null,previousManager);
        Debug.Log("CHAT_EMOJI_NATIVE_CHECKS_PASSED");
    }
    static void CheckRenderer(ChatEmojiUIBase current,IChatEmojiInfo info,bool locked,Color mask)
    {
        if(current is ChatEmojiUIStaticTMP)
        {
            var image=(TMP_Text)Get(current,"mEmojiImg");var overlay=(TMP_Text)Get(current,"mEmojiMask");Need(image.text.Contains("index="+info.Index)&&overlay.gameObject.activeSelf==locked,"original TMP sprite and lock overlay");
            image.ForceMeshUpdate();Need(image.textInfo.characterCount==1&&image.textInfo.characterInfo[0].elementType==TMP_TextElementType.Sprite,"TMP produces one actual sprite instead of literal tag characters: sprites="+image.textInfo.spriteCount+" characters="+image.textInfo.characterCount+" element="+image.textInfo.characterInfo[0].elementType+" rich="+image.richText+" text="+image.text);
            if(locked){overlay.ForceMeshUpdate();Need(overlay.textInfo.characterCount==1&&overlay.textInfo.characterInfo[0].elementType==TMP_TextElementType.Sprite,"locked TMP overlay also produces one actual sprite");}
            if(locked)Need(overlay.text.Contains(ColorUtility.ToHtmlStringRGBA(mask)),"TMP mask uses actual source RGBA");
        }
        else if(current is ChatEmojiUIDynamic)
        {
            var graphic=(SkeletonGraphic)Get(current,"mEmoji");Need(graphic.Skeleton!=null&&graphic.skeletonDataAsset&&graphic.timeScale==(locked?0:1)&&graphic.color==(locked?mask:Color.white),"original Spine asset, initialized skeleton, lock time scale and tint");
        }
        else if(current is ChatEmojiUIDynamicGif)
        {
            var animator=(Animator)Get(current,"mAnimator");Need(animator.runtimeAnimatorController is AnimatorOverrideController&&animator.speed==(locked?0:1)&&((Image)Get(current,"mEmojiImg")).color==(locked?mask:Color.white),"original GIF override controller, speed and tint");
        }
        else if(current is ChatEmojiUIStaticImg)
        {
            Need(((ImageProxy)Get(current,"mEmojiImg")).Sprite&&((GameObject)Get(current,"mEmojiMaskGo")).activeSelf==locked,"original image resource and mask visibility");
            if(locked)Need(((ImageProxy)Get(current,"mEmojiMask")).Sprite,"locked mask loads the same native image");
            var text=(WorldMultiLanguageText)Get(current,"mEmojiTxt");if(text){var overlay=(WorldMultiLanguageText)Get(current,"mEmojiTxtMask");if(overlay)Need(text.gameObject.activeSelf!=locked&&overlay.gameObject.activeSelf==locked,"original separate text-mask branch");else Need(text.Color==(locked?mask:Color.white),"original single-text tint branch");var tmp=text.GetComponent<TMP_Text>();foreach(char c in text.Text)Need(tmp.font.HasCharacter(c,true,true),"original raw font supplies localized glyph "+c);}
        }
        else throw new Exception("Unexpected source emoji renderer "+current.GetType());
    }
}
