using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using TMPro;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;
using Object=UnityEngine.Object;

public sealed class CurrentDungeonDifficultyTabsRunner:MonoBehaviour
{
    public Action<string> Completed;int errors;
    void OnEnable()=>Application.logMessageReceived+=Observe;
    void OnDisable()=>Application.logMessageReceived-=Observe;
    void Observe(string message,string stack,LogType type){if(type==LogType.Error||type==LogType.Exception||type==LogType.Assert)errors++;}
    static void Require(bool value,string message){if(!value)throw new InvalidOperationException("Current difficulty tabs: "+message);}
    sealed class Muted:IProfessionSoundHost{public uint PostEvent(uint id,GameObject emitter)=>0;}
    IEnumerator Start()
    {
        var routine=Check();while(true){bool next;try{next=routine.MoveNext();}catch(Exception error){Debug.LogException(error);Completed?.Invoke(error.ToString());yield break;}if(!next)break;yield return routine.Current;}
        Completed?.Invoke(errors==0?null:"Runtime errors: "+errors);
    }
    IEnumerator Check()
    {
        string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        var fixture=JsonUtility.FromJson<Fixture>(File.ReadAllText(Path.Combine(work,"dungeon-difficulty-tabs-fixture.json")));
        var camera=new GameObject("Current difficulty tab camera").AddComponent<Camera>();camera.clearFlags=CameraClearFlags.SolidColor;camera.backgroundColor=new Color(.08f,.1f,.14f);
        var texture=new RenderTexture(720,1280,24);camera.targetTexture=texture;
        var canvas=new GameObject("Current difficulty tab canvas",typeof(RectTransform),typeof(Canvas)).GetComponent<Canvas>();canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=camera;canvas.planeDistance=10;
        var staging=new GameObject("Inactive current difficulty tab staging");staging.SetActive(false);
        var events=new GameObject("Process-local difficulty-tab input",typeof(EventSystem)).GetComponent<EventSystem>();var pointer=new PointerEventData(events){button=PointerEventData.InputButton.Left};
        Type languageType=AppDomain.CurrentDomain.GetAssemblies().Select(a=>a.GetType("Zjcs.Presentation.Home.DailyDungeonUiBindingModule")).Single(t=>t!=null);
        using(var language=(IDisposable)Activator.CreateInstance(languageType,new object[]{Resources.Load<TMP_FontAsset>("Combat/FZY4K-Dynamic")}))
        {
            var localize=languageType.GetMethod("LocalizedText",BindingFlags.Instance|BindingFlags.NonPublic);
            foreach(string name in new[]{"DailyDungeonEntryPanelDifficultyTabGroupItem_11","DailyDungeonDialogDifficultyTabGroupItem_15"})
            {
                var root=Object.Instantiate(Resources.Load<GameObject>("Dungeons/UI/"+name),staging.transform,false);
                foreach(var label in root.GetComponentsInChildren<WorldMultiLanguageText>(true))
                {
                    label.Localizer=key=>key.StartsWith("{")?key:(string)localize.Invoke(language,new object[]{key,Array.Empty<object>()});
                    var nativeFont=label.GetComponent<TMP_Text>().font;label.FontProvider=()=>nativeFont;
                }
                var muted=new Muted();foreach(var sound in root.GetComponentsInChildren<ButtonSound>(true))sound.ClickEvent.InstanceHost=muted;
                foreach(var sound in root.GetComponentsInChildren<UIClickSound>(true))sound.AkEvent.InstanceHost=muted;
                root.transform.SetParent(canvas.transform,false);var rect=(RectTransform)root.transform;rect.anchorMin=rect.anchorMax=new Vector2(.5f,.5f);rect.anchoredPosition=Vector2.zero;
                var sizing=fixture.hosts?.SingleOrDefault(row=>row.name==name);
                if(sizing!=null){rect.SetSizeWithCurrentAnchors(RectTransform.Axis.Horizontal,sizing.width);rect.SetSizeWithCurrentAnchors(RectTransform.Axis.Vertical,sizing.height);}
                rect.localScale=Vector3.one*Mathf.Min(3f,612f/Mathf.Max(1,rect.rect.width),1088f/Mathf.Max(1,rect.rect.height));
                root.SetActive(true);yield return null;yield return null;Canvas.ForceUpdateCanvases();
                if(name=="DailyDungeonEntryPanelDifficultyTabGroupItem_11")
                    Require(root.GetComponentsInChildren<WorldMultiLanguageText>(true).Any(label=>label.myKey=="ui_null"&&label.Text=="ui_null"),"original standalone template placeholder is preserved until its host binds data");
                var tab=root.GetComponent<WorldTabItem>();var transition=root.GetComponentInChildren<WorldTabAnimatorTransition>(true);int changes=0;
                var groupObject=new GameObject("Native difficulty tab group",typeof(WorldTabGroup));var group=groupObject.GetComponent<WorldTabGroup>();group.allowSwitchOff=true;tab.SetGroup(group);tab.SetIsOnWithoutNotify(false,true);
                tab.OnValueChanged.AddListener(value=>changes++);transition.PlayEffect(false,true);transition.Anim.Update(0);
                Require(transition.Anim.GetCurrentAnimatorStateInfo(0).IsName(transition.ToggleOff),"original off state");Capture(camera,texture,Path.Combine(work,"current-difficulty-tab-"+name+"-off.png"));
                tab.OnPointerClick(pointer);yield return new WaitForSeconds(.35f);Require(tab.isOn&&changes==1,"native pointer selection and single callback");
                Require(transition.Anim.GetCurrentAnimatorStateInfo(0).IsName(transition.ToggleOn),"original selected state");
                transition.PlayEffect(true,true);transition.Anim.Update(0);Canvas.ForceUpdateCanvases();
                var selected=root.GetComponentsInChildren<Image>(true).Single(image=>image.name=="Selected");
                Require(selected.rectTransform.rect.width>0&&selected.rectTransform.rect.height>0,"native host layout supplies positive selected-image bounds");
                Debug.Log("Current native tab final selected image: "+name+", active="+selected.gameObject.activeInHierarchy+", enabled="+selected.enabled+", color="+selected.color+", sprite="+selected.sprite+", rect="+selected.rectTransform.rect+", scale="+selected.transform.localScale+", type="+selected.type+", fill="+selected.fillAmount);
                Capture(camera,texture,Path.Combine(work,"current-difficulty-tab-"+name+"-on.png"));
                tab.OnPointerClick(pointer);Require(tab.isOn&&changes==1,"original selected click guard");tab.SetIsOn(false,true,true);Require(!tab.isOn&&changes==2,"grouped unselection callback");
                tab.SetGroup(null);root.SetActive(false);Object.Destroy(root);Object.Destroy(groupObject);yield return null;
            }
        }
        Object.Destroy(events.gameObject);Object.Destroy(staging);Object.Destroy(canvas.gameObject);Object.Destroy(camera.gameObject);Object.Destroy(texture);
        Require(errors==0,"runtime component errors");Debug.Log("Current native difficulty-tab templates passed: original selection animations, local pointer callbacks, current labels and four renders. Live entry-page graph ownership is validated with its host separately.");
    }
    static void Capture(Camera camera,RenderTexture texture,string path)
    {
        var previous=RenderTexture.active;camera.Render();RenderTexture.active=texture;var pixels=new Texture2D(texture.width,texture.height,TextureFormat.RGBA32,false);
        pixels.ReadPixels(new Rect(0,0,texture.width,texture.height),0,0);pixels.Apply();File.WriteAllBytes(path,pixels.EncodeToPNG());RenderTexture.active=previous;Object.Destroy(pixels);
    }
    [Serializable] sealed class Fixture{public Host[] hosts;}
    [Serializable] sealed class Host{public string name;public float width,height;}
}
