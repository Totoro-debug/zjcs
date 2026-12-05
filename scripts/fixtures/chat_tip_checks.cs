using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using GConfig;
using UnityEngine;
using UnityEngine.UI;
using UnityEngine.EventSystems;
using TMPro;
using Zjcs.Official.ChatTips;
using Zjcs.Official.ChatEmoji;
using Zjcs.Official.PlayerBubbles;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Zjcs.Official.WorldToUI;
using Zjcs.Official.LanguageGraphics;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Offline.ProfessionUI;
using Zjcs.Offline.World.NativeChatTips;
using Zjcs.Offline.World.NativeChatEmoji;
using Zjcs.Offline.World.NativeMap14SharedEntities;
using Object=UnityEngine.Object;

public static partial class ChatTipChecks
{
    static void Need(bool value,string reason){if(!value)throw new InvalidOperationException("Original chat tip: "+reason);}
    static object HandlerGet(object owner,string name)
    {
        for(var type=owner.GetType();type!=null;type=type.BaseType){var field=type.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(field!=null)return field.GetValue(owner);}
        return NativeMap14SharedPrefabs.Get(owner,name);
    }
    static void HandlerField(object owner,string name,object value)
    {
        for(var type=owner.GetType();type!=null;type=type.BaseType){var field=type.GetField(name,BindingFlags.Instance|BindingFlags.Public|BindingFlags.NonPublic|BindingFlags.DeclaredOnly);if(field!=null){field.SetValue(owner,value);return;}}
        throw new MissingFieldException(name);
    }
    static void Capture(Camera camera,string name)
    {
        Canvas.ForceUpdateCanvases();camera.Render();var previous=RenderTexture.active;var rt=camera.targetTexture;RenderTexture.active=rt;
        var image=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);image.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);image.Apply();RenderTexture.active=previous;
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"chat-tip-"+name+".png"),image.EncodeToPNG());int pixels=image.GetPixels32().Count(p=>p.r>5||p.g>5||p.b>5);Object.Destroy(image);Need(pixels>100,"actual native tip renders pixels: "+name);
    }
    sealed class Followers:IWorldToUIManager
    {
        readonly WorldToUIFollowerBatchUpdater updater;public int Recycled;
        public Followers(WorldToUIFollowerBatchUpdater updater){this.updater=updater;}
        public WorldToUIFollowerBatchUpdater GetLastUpdater()=>updater;
        public void Recycle(WorldToUIFollowerAttachment attachment){Recycled++;attachment.UnbindFollower();}
        public void RegisterUpdater(WorldToUIFollowerBatchUpdater value){}public void UnregisterUpdater(WorldToUIFollowerBatchUpdater value){}
        public void ShowAll(){}public void HideAll(){}
    }
    [Serializable]sealed class ChatTextEntry { public string key,text; }
    [Serializable]sealed class ChatTextData { public ChatTextEntry[] texts; }
    sealed class ChatLanguage:ILanguageTypeService
    {
        public LanguageType CurrentLanguage{get;set;}=LanguageType.zh_CN;
        public bool IsShowLanguageKey{get;set;}public bool IsShowMissingKeyText{get;set;}
        public event Action<LanguageType> OnLanguageChanged;
    }
    sealed class ChatClickProbe:ChatHyperLinkClickHandler
    {
        public int Clicks;public IChatInfo Message=>ChatMsg;public IChatHyperLinkData Link=>Data;public IWindowOperator Window=>WindowOperator;
        public override void OnClick(){Clicks++;Need(ChatMsg!=null&&Data!=null&&WindowOperator!=null,"source link SetData precedes OnClick");}
    }
    public static IEnumerator Verify(MainlineSharedWorld world)
    {
        var shared=world.Assemblies;var parsers=shared.Shared.GetType("Parsers",true).GetField("Instance").GetValue(null);var config=(ConfigManager)HandlerGet(parsers,"mManager");
        var beforeLoader=config.FileLoader;var beforeFactory=GConfig.FileLoader.sFileLoader;var beforeTransform=config.PathTransformFunc;NativeChatTipsConfiguration.Load(shared,config);
        Need(ReferenceEquals(beforeLoader,config.FileLoader)&&ReferenceEquals(beforeFactory,GConfig.FileLoader.sFileLoader)&&ReferenceEquals(beforeTransform,config.PathTransformFunc),"chat rule parsing restores the original shared configuration scope");
        var parser=parsers.GetType().GetProperty("ChatSystemMsgRuleInfoParser").GetValue(parsers);var all=((IEnumerable)parser.GetType().GetMethod("GetAll").Invoke(parser,null)).Cast<object>();
        var changeRule=all.First(r=>Convert.ToInt32(HandlerGet(r,"RuleType"))==(int)ChatSystemMsgRuleType.ChangeSkill);int changeId=(int)HandlerGet(changeRule,"Id");
        var native=Resources.Load<NativeChatTipAssets>("ChatTips/Assets");var emojiAssets=Resources.Load<NativeChatEmojiAssetCatalog>("ChatEmoji/Assets");Need(native&&native.ChatTip&&native.ChatBubble&&emojiAssets,"complete original tip, bubble and emoji resource binding");
        var labels=JsonUtility.FromJson<ChatTextData>(Resources.Load<TextAsset>("ChatTips/texts").text).texts.ToDictionary(r=>r.key,r=>r.text);
        var resources=new OfflineProfessionImageResourceLoader(emojiAssets.Resources);using var tmpResources=new NativeChatEmojiTmpResources(resources,emojiAssets.Resources);var fonts=new FontAssetFontService(resources,emojiAssets.FontConfig.Deserialize);
        var images=new HashSet<Image>();var priorImages=ProfessionImageResourceBridge.Provider;ProfessionImageResourceBridge.Provider=image=>images.Contains(image)?resources:priorImages(image);
        var language=new ChatLanguage();var langType=shared.CommonType("ChatEmojiInfo").GetMethod("GetSubResPath").GetParameters()[0].ParameterType;
        void Inject(GameObject tree)
        {
            foreach(var image in tree.GetComponentsInChildren<Image>(true))images.Add(image);
            foreach(var text in tree.GetComponentsInChildren<TMP_Text>(true))fonts.SetupFont(text.font);
            foreach(var text in tree.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=key=>key=="{0}"?key:labels[key];
            foreach(var scale in tree.GetComponentsInChildren<CustomScaleByLanguageType>(true))scale.Configure(language);
        }
        var emoji=new NativeChatEmojiServices(shared,resources,()=>Enum.ToObject(langType,0),()=>emojiAssets.EmojiMaskColor,p=>emojiAssets.Resources.Entries.Any(e=>e.Path==p),Inject);
        var policy=NativeChatTipContentServices.ForLocalSystemMessages(shared,emoji,native.ChatMentionColor,key=>labels[key]);
        bool blocked=false;try{policy.CreateHyperLinkHandler(ChatHyperLinkType.Player);}catch(NotSupportedException){blocked=true;}Need(blocked,"offline policy supplies no real-player chat interaction substitute");
        var clicks=new ChatClickProbe();var content=new NativeChatTipContentServices(shared,emoji,native.ChatMentionColor,key=>labels[key],
            (data,index,detail)=>throw new Exception("Fixture does not request link display services."),data=>throw new Exception("Direct system-tip branch must not construct detail strategies."),type=>clicks);
        var owner=new GameObject("Original chat ownership");owner.SetActive(false);
        var canvasObject=new GameObject("Original chat canvas",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster));canvasObject.transform.SetParent(owner.transform,false);
        var cameraObject=new GameObject("Original chat camera");cameraObject.tag="MainCamera";var camera=cameraObject.AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=5;camera.transform.position=new Vector3(0,0,-10);camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=Color.black;var rt=new RenderTexture(576,1024,24);camera.targetTexture=rt;
        var canvas=canvasObject.GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=1;canvasObject.GetComponent<CanvasScaler>().referenceResolution=new Vector2(1080,1920);
        var viewport=new GameObject("Original chat viewport",typeof(RectTransform));viewport.transform.SetParent(canvasObject.transform,false);
        var pool=owner.AddComponent<WorldToUIFollowerPool>();HandlerField(pool,"mFollowerPrefab",Resources.Load<GameObject>("PlayerBubbles/Behaviour/WorldToUIFollower").GetComponent<WorldToUIFollower>());
        var updater=owner.AddComponent<WorldToUIFollowerBatchUpdater>();HandlerField(updater,"mCanvas",canvas);HandlerField(updater,"mPool",pool);HandlerField(updater,"mViewPort",viewport.transform);var followers=new Followers(updater);updater.Configure(followers);
        var instantiation=new NativeChatTipInstantiation(content,followers,emoji.BindTree);
        var priorPools=ProfessionGameObjectPoolBridge.Provider;ProfessionGameObjectPoolBridge.Provider=(scope,source,parent,keep)=>Object.Instantiate(source,parent,keep);
        var bubbleObject=Object.Instantiate(native.ChatBubble,owner.transform,false);var bubble=bubbleObject.GetComponent<PlayerBubbleChat>();Need(bubble&&bubble.ChatTips==native.ChatTip.GetComponent<ChatMsgTip>(),"original external prefab reference targets the actual ChatMsgTip component");bubble.Configure(instantiation);
        var target=new GameObject("Original chat player target");bubble.Init(PlayerBubbleType.Chat,PlayerBubblePriority.Medium,true,target);
        object Data(string name,ChatContentType type){var data=Activator.CreateInstance(shared.CommonType(name));NativeMap14SharedPrefabs.Set(data,"ContentType",Enum.ToObject(shared.CommonType("ChatContentType"),(int)type));return data;}
        NativeChatInfo Message(object data,ChatMsgType type){var raw=Activator.CreateInstance(shared.CommonType("ChatInfo"));NativeMap14SharedPrefabs.Set(raw,"Id",81001L);NativeMap14SharedPrefabs.Set(raw,"Sender",731L);NativeMap14SharedPrefabs.Set(raw,"Content",data);NativeMap14SharedPrefabs.Set(raw,"MsgType",Enum.ToObject(shared.CommonType("ChatMsgType"),(int)type));return new NativeChatInfo(shared,raw);}
        var detail=Activator.CreateInstance(shared.CommonType("ChatSystemMsgDetailDataCommon"));NativeMap14SharedPrefabs.Set(detail,"SystemRuleId",changeId);var systemData=Data("ChatContentDataSystem",ChatContentType.System);NativeMap14SharedPrefabs.Set(systemData,"Data",detail);var system=Message(systemData,ChatMsgType.System);
        Need(ReferenceEquals(((NativeChatInfo.ContentData)system.Content).Original,systemData)&&ReferenceEquals(((NativeChatInfo.SystemDetail)((IChatContentDataSystem)system.Content).Data).Original,detail),"chat projection retains exact shared message content and rule-detail objects");
        NativeMap14SharedPrefabs.Set(system.Original,"Sender",732L);Need(system.Sender==732,"same message projection reads live original fields");NativeMap14SharedPrefabs.Set(system.Original,"Sender",731L);
        int closes=0,stops=0;bool activeAtStop=false;bubble.OnStop+=_=>{stops++;activeAtStop=((ChatMsgTip)HandlerGet(bubble,"mMsgTip")).gameObject.activeSelf;};bubble.SetChatMsg(system).SetCloseCallback(()=>closes++);owner.SetActive(true);bubble.Play();
        var tip=(ChatMsgTip)HandlerGet(bubble,"mMsgTip");Need(tip&&tip.DurationS==4&&ReferenceEquals(tip.GetChatMsg(),system)&&ReferenceEquals(((NativeChatInfo)tip.ChatMsg).Original,system.Original),"source Play caches real tip, authored four-second duration and exact shared message");
        int refreshes=0;Action refresh=()=>refreshes++;tip.MsgContent.OnTextRefresh+=refresh;tip.MsgContent.OnTextRefresh+=refresh;
        Need(tip.SystemMsgBg.activeSelf&&!tip.NormalMsgBg.activeSelf&&!tip.MsgContentTmp.raycastTarget&&tip.FollowerAttachment.Follower!=null&&tip.FollowerAttachment.transform.localPosition==bubble.Offset,"source system background, raycast gate, actual follower and authored offset");
        yield return null;yield return null;yield return new WaitForSeconds(.2f);Need(tip.MsgContent.mTxt.Text==labels["ui_chat_player_change_skill"]&&refreshes==1,"actual end-of-frame source alignment resolves the original local system label and deduplicates its refresh listener: text="+tip.MsgContent.mTxt.Text+" refreshes="+refreshes);tip.MsgContent.OnTextRefresh-=refresh;Capture(camera,"Chat-System");
        var oldPosition=tip.transform.position;target.transform.position=new Vector3(.5f,0,0);yield return null;yield return null;Need(tip.transform.position.x!=oldPosition.x,"original world-to-UI updater follows the real player target");
        Time.timeScale=0;yield return new WaitForSecondsRealtime(.15f);Need(closes==0,"source chat animation pauses with game time");Time.timeScale=1;float deadline=Time.realtimeSinceStartup+6;while(closes==0&&Time.realtimeSinceStartup<deadline)yield return null;
        Need(closes==1&&tip.gameObject.activeSelf&&bubble.State==PlayerBubbleState.Show,"source native animation invokes close while caller still owns show and active state");
        bubble.Stop();Need(stops==0&&bubble.State==PlayerBubbleState.Hide&&!tip.gameObject.activeSelf&&tip.transform.parent==bubble.transform&&tip.FollowerAttachment.Follower==null,"noninstant source stop detaches and hides without firing completion");
        bubble.SetChatMsg(system).Play();Need(ReferenceEquals(HandlerGet(bubble,"mMsgTip"),tip),"later source Play reuses its cached tip");bubble.Stop(true);Need(stops==1&&activeAtStop&&!tip.gameObject.activeSelf,"instant source stop fires before deactivation");
        tip.DurationS=.8f;var dialog=Data("ChatContentDataDialog",ChatContentType.Dialog);NativeMap14SharedPrefabs.Set(dialog,"Dialog","<bad> [1] [301] [@A]");var normal=Message(dialog,ChatMsgType.Normal);NativeMap14SharedPrefabs.Set(normal.Original,"MentionedPlayers",new Dictionary<long,string>{{5,"A"}});bubble.SetChatMsg(normal).Play();yield return null;yield return null;yield return new WaitForSeconds(.1f);
        string rendered=tip.MsgContent.mTxt.Text;Need(rendered.Contains("*bad*")&&rendered.Contains("<sprite=")&&rendered.Contains("[301]")&&rendered.Contains("<color=#"+ColorUtility.ToHtmlStringRGB(native.ChatMentionColor)+">@A</color>"),"source text sanitizing, small/large emoji distinction and mention color execute against original config");Need(tip.NormalMsgBg.activeSelf&&!tip.SystemMsgBg.activeSelf&&tip.MsgContentTmp.textInfo.characterInfo.Any(c=>c.elementType==TMP_TextElementType.Sprite),"native normal background and actual inline sprite");Capture(camera,"Chat-Text");
        var previousStrategy=HandlerGet(tip,"mSimpleContentStrategy");var emojiData=Data("ChatContentDataEmoji",ChatContentType.Emoji);NativeMap14SharedPrefabs.Set(emojiData,"EmojiId",301);var emojiMessage=Message(emojiData,ChatMsgType.Normal);tip.Show(emojiMessage);yield return null;yield return null;
        Need(ReferenceEquals(HandlerGet(tip,"mSimpleContentStrategy"),previousStrategy)&&!tip.MsgContent.gameObject.activeSelf&&((ChatEmojiItem)HandlerGet(tip,"mEmoji")).gameObject.activeSelf,"source emoji early return retains the prior strategy until disable");Capture(camera,"Chat-Emoji");
        bubble.Pause();Need(stops==2&&activeAtStop&&bubble.State==PlayerBubbleState.Show&&!tip.gameObject.activeSelf&&HandlerGet(tip,"mSimpleContentStrategy")==null,"source Pause fires before hiding, preserves show state and clears the strategy on disable");
        var red=Data("ChatContentDataSendRedPacket",ChatContentType.SendRedPacket);bubble.SetChatMsg(Message(red,ChatMsgType.Normal)).Play();yield return null;yield return null;yield return new WaitForSeconds(.1f);Need(tip.MsgContent.mTxt.Text=="["+labels["ui_red_packet"]+"]","source red-packet summary retains its original localized text");bubble.Stop(true);
        var linkDictionaryType=system.Original.GetType().GetProperty("HyperLinkInfos").PropertyType;var links=(IDictionary)Activator.CreateInstance(linkDictionaryType);var link=Activator.CreateInstance(shared.CommonType("ChatHyperLinkData"));NativeMap14SharedPrefabs.Set(link,"Type",Enum.ToObject(shared.CommonType("ChatHyperLinkType"),0));links.Add(3,link);NativeMap14SharedPrefabs.Set(normal.Original,"HyperLinkInfos",links);NativeMap14SharedPrefabs.Set(dialog,"Dialog","点击");bubble.SetChatMsg(normal).Play();yield return null;tip.MsgContent.SetText("<link=\"3\">点击</link>");yield return null;yield return null;yield return new WaitForSeconds(.1f);Canvas.ForceUpdateCanvases();tip.MsgContentTmp.ForceMeshUpdate();
        Need(tip.MsgContentTmp.raycastTarget&&tip.MsgContentTmp.textInfo.linkCount==1,"source link raycast gate and actual TMP link geometry");var character=tip.MsgContentTmp.textInfo.characterInfo[0];var center=tip.MsgContentTmp.transform.TransformPoint((character.topLeft+character.bottomRight)*.5f);var screen=RectTransformUtility.WorldToScreenPoint(camera,center);var eventsObject=new GameObject("Isolated chat pointer events",typeof(EventSystem));var raycast=new RaycastResult{gameObject=tip.MsgContentTmp.gameObject,module=canvasObject.GetComponent<GraphicRaycaster>()};var pointer=new PointerEventData(eventsObject.GetComponent<EventSystem>()){position=screen,pointerPressRaycast=raycast,pointerCurrentRaycast=raycast};var listener=tip.MsgContentTmp.GetComponent<ChatHyperLinkClickListener>();listener.OnPointerClick(pointer);
        Need(clicks.Clicks==1&&ReferenceEquals(clicks.Message,normal)&&ReferenceEquals(((NativeChatInfo.HyperLink)clicks.Link).Original,link)&&clicks.Window.Operator==tip.MsgContentTmp.gameObject,"source pointer listener dispatches the exact shared message/link and actual window operator");bubble.Stop(true);Object.Destroy(eventsObject);
        Need(followers.Recycled==5&&tip.FollowerAttachment.Follower==null,"the five attached Play calls each recycle once; same-active-tip Show does not attach again");Object.Destroy(owner);Object.Destroy(target);Object.Destroy(cameraObject);Object.Destroy(rt);yield return null;fonts.Dispose();ProfessionImageResourceBridge.Provider=priorImages;ProfessionGameObjectPoolBridge.Provider=priorPools;
        Debug.Log("CHAT_TIP_NATIVE_CHECKS_PASSED");
    }
}
