using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using Zjcs.Official.WorldUI;
using Zjcs.Official.World.NativeLabelUI.Framework;
using Zjcs.Official.StoryNodes;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonSharedConfirmRunner:MonoBehaviour
{
    public Action<string> Completed;int errors,confirmed,cancelled,closed,posted;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string text,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string why){if(!value)throw new InvalidOperationException("Current shared confirmation: "+why);}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Unity errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var template=Resources.Load<GameObject>("UI/ConfirmDialog");var font=template.GetComponentInChildren<TMP_Text>(true).font;
        Type bindingType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        var language=(IDisposable)Activator.CreateInstance(bindingType,new object[]{font});
        var texts=(ILocalizationTextService)bindingType.GetField("languageTexts",BindingFlags.Instance|BindingFlags.NonPublic).GetValue(language);LanguageManager.Initialize(texts);
        var camera=new GameObject("Current native shared dialog camera").AddComponent<Camera>();camera.orthographic=true;camera.orthographicSize=960;camera.transform.position=new Vector3(0,0,-1500);camera.farClipPlane=3000;
        camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);var target=new RenderTexture(540,960,24);camera.targetTexture=target;
        var canvas=new GameObject("Original shared dialog parent",typeof(RectTransform),typeof(Canvas));((RectTransform)canvas.transform).sizeDelta=new Vector2(1080,1920);
        canvas.GetComponent<Canvas>().renderMode=RenderMode.WorldSpace;canvas.GetComponent<Canvas>().worldCamera=camera;
        var staging=new GameObject("Inactive shared dialog services");staging.SetActive(false);
        var root=Instantiate(template,staging.transform,false);root.SetActive(false);
        foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true)){text.Localizer=key=>key.StartsWith("{")?key:texts.GetText(key,LanguageType.zh_CN);text.FontProvider=()=>font;}
        var nodes=new StoryNodeRegisterMgr();
        foreach(var registry in root.GetComponentsInChildren<Zjcs.Official.ProfessionUI.StoryNodeRegister>(true))registry.Init(nodes);
        Action<AudioClip,GameObject> post=(clip,owner)=>{Require(clip&&owner,"preserve actual sound and emitter");posted++;};
        foreach(var sound in root.GetComponentsInChildren<WorldButtonSound>(true))sound.Post=post;
        foreach(var sound in root.GetComponentsInChildren<WorldPopupWindowSound>(true))sound.Post=post;
        var view=root.GetComponent<WorldConfirmDialog>();var popup=view.PopupWindow;
        view.CloseWindow=()=>{closed++;popup.Hide(null);};popup.SetMaskClickAction(view.CloseWindow);
        void Init()=>view.Init("ui_daily_dungeon_get_reward_confirm_dialog_remain_count_tip",new object[]{2,3},()=>confirmed++,()=>cancelled++);
        root.transform.SetParent(canvas.transform,false);Init();Require(!view.HintGo.activeSelf,"Init clears old hint before activation");root.SetActive(true);popup.Show();
        yield return new WaitForSeconds(.8f);yield return new WaitForEndOfFrame();
        Require(popup.State==WorldPopupWindow.EState.Show&&nodes.GetNode("ConfirmDialog.ConfirmBtn")==view.ConfirmBtn.gameObject,"original show and story registration");
        Require(view.ContentText.mTmp.text.Contains("2")&&view.ContentText.mTmp.text.Contains("3")&&!view.ContentText.mTmp.text.Contains("ui_daily_"),"actual current localized confirmation arguments");
        Capture(camera,target,Path.Combine(work,"current-shared-confirm.png"));
        view.SetHintTextKey("ui_daily_dungeon_get_reward_confirm_dialog_buy_count_tip",4);yield return new WaitForEndOfFrame();
        view.ContentText.SetKey("ui_daily_dungeon_get_reward_confirm_dialog_cost_current_count_tip",2,3);yield return new WaitForEndOfFrame();yield return null;
        Capture(camera,target,Path.Combine(work,"current-shared-confirm-hint.png"));
        string expectedHint=string.Format(texts.GetText("ui_daily_dungeon_get_reward_confirm_dialog_buy_count_tip",LanguageType.zh_CN),4);
        Require(view.HintGo.activeSelf&&view.HintText.Text==expectedHint,"native hint arguments: "+view.HintText.Text+"; key="+view.HintText.myKey+"; active="+view.HintGo.activeSelf);
        Require(view.HintText.GetComponent<TMP_Text>().alignment==view.ContentText.mTmp.alignment,"hint follows actual multiline content alignment");
        view.ConfirmBtn.onClick.Invoke();yield return new WaitForSeconds(.6f);
        Require(confirmed==1&&cancelled==0&&closed==1&&!root.activeSelf&&!nodes.GetNode("ConfirmDialog.ConfirmBtn"),"confirm callback precedes hide and does not auto-cancel; story node releases");
        Init();root.SetActive(true);popup.Show();yield return new WaitForSeconds(.7f);Require(!view.HintGo.activeSelf,"reused original dialog clears hint");
        view.CancelBtn.onClick.Invoke();yield return new WaitForSeconds(.6f);Require(cancelled==1&&closed==2&&!root.activeSelf,"cancel callback executes once");
        Init();root.SetActive(true);popup.Show();popup.OnMaskClick();Require(closed==2,"original half-second mask protection");
        yield return new WaitForSeconds(.7f);view.SetCloseByClickMask(false);popup.OnMaskClick();Require(closed==2,"original mask close switch");view.SetCloseByClickMask(true);popup.OnMaskClick();yield return new WaitForSeconds(.6f);
        Require(closed==3&&cancelled==2&&!root.activeSelf,"mask close invokes original automatic cancellation once");
        Init();root.SetActive(true);popup.Show();yield return null;view.SetCloseOnConfirm(false);view.ConfirmBtn.onClick.Invoke();view.ConfirmBtn.onClick.Invoke();
        Require(confirmed==3&&root.activeSelf&&closed==3,"original nonclosing confirm permits repeated callbacks");
        root.SetActive(false);Require(cancelled==3,"nonclosing callback retains original disable cancellation");
        Init();view.SetCancelCallbackAutoExecute(false);root.SetActive(true);popup.Show();yield return null;root.SetActive(false);Require(cancelled==3,"explicit automatic-cancel opt-out");
        Init();view.SetCancelCallbackAutoExecute(true);root.SetActive(true);popup.Show();view.SetCustomWidthBtn();view.SetCancelBtnShow(false);Require(!view.CancelBtn.gameObject.activeSelf&&view.CancelBtnLayoutElement.preferredWidth==262,"source cancel visibility and authored custom width");
        DateTime clock=new DateTime(2026,11,30,12,0,0);view.LockMaskWithTime.mShowRemainTimeInfo.Clock=()=>clock;view.SetConfirmBtnLock(.25f);yield return null;
        Require(view.LockMaskWithTime.mLockedStateSwitcher.State,"source timed confirmation lock");clock=clock.AddSeconds(1);yield return new WaitForSeconds(.25f);Require(!view.LockMaskWithTime.mLockedStateSwitcher.State,"source timer unlock");
        root.SetActive(false);Require(view.CancelBtn.gameObject.activeSelf&&view.PopupWindow.CloseByClickMask,"original disable resets cancel and mask policy");
        Require(posted==7,"actual current hide/click PCM callbacks; the original show event remains empty");
        Object.Destroy(root);Object.Destroy(staging);yield return null;Require(errors==0,"native lifecycle has no Unity errors");
        Object.Destroy(canvas);Object.Destroy(camera.gameObject);Object.Destroy(target);language.Dispose();
        Debug.Log("Current shared confirmation passed: complete native fields and hierarchy, current localized text and PCM, show/hide, callback order, repeat confirmation, cancel, mask protection, hint alignment, timed lock and pooled lifecycle.");
    }
    static void Capture(Camera camera,RenderTexture target,string path)
    {
        Canvas.ForceUpdateCanvases();camera.Render();var previous=RenderTexture.active;RenderTexture.active=target;var pixels=new Texture2D(target.width,target.height,TextureFormat.RGBA32,false);
        pixels.ReadPixels(new Rect(0,0,target.width,target.height),0,0);pixels.Apply();var colors=pixels.GetPixels32();var bg=colors[0];
        Require(colors.Count(c=>Math.Abs(c.r-bg.r)+Math.Abs(c.g-bg.g)+Math.Abs(c.b-bg.b)>60)>10000,"actual native dialog renders");
        File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
}
