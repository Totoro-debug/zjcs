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
using UnityEngine.Rendering;
using UnityEngine.Rendering.Universal;
using UnityEngine.UI;
using Zjcs.Official.WorldUI;
using Object = UnityEngine.Object;

[InitializeOnLoad]
public static class CurrentPartnerInputDialogValidation
{
    const string Key = "CurrentPartnerInputDialogValidation.Active";
    static CurrentPartnerInputDialogValidation()
    {
        EditorApplication.playModeStateChanged += state => {
            if (state == PlayModeStateChange.EnteredPlayMode && SessionState.GetBool(Key, false))
                new GameObject("Original adventure tip validation").AddComponent<CurrentPartnerInputDialogRunner>();
        };
        EditorApplication.update += () => {
            if (SessionState.GetBool(Key, false) && EditorApplication.timeSinceStartup > SessionState.GetFloat(Key + ".Deadline", float.MaxValue))
                Finish(new TimeoutException("Adventure tip validation timed out"));
        };
    }
    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        if (!File.Exists(Path.Combine(work, ".zjcs-validation.json")) || !Path.GetFullPath(Application.dataPath).StartsWith(work + Path.DirectorySeparatorChar))
            throw new InvalidOperationException("Owned isolated Unity project required");
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
        typeof(PartnerPanelHostValidation).GetMethod("SetGameViewSize", BindingFlags.Static | BindingFlags.NonPublic)
            .Invoke(null, new object[] { 450, 800 });
        SessionState.SetBool(Key, true);
        SessionState.SetFloat(Key + ".Deadline", (float)EditorApplication.timeSinceStartup + 180);
        EditorApplication.EnterPlaymode();
    }
    public static void Finish(Exception error)
    {
        SessionState.SetBool(Key, false);
        if (error != null) Debug.LogException(error); else Debug.Log("CURRENT_PARTNER_INPUT_DIALOG_OK");
        EditorApplication.Exit(error == null ? 0 : 1);
    }
}

public sealed class CurrentPartnerInputDialogRunner : MonoBehaviour
{
    int errors;
    Camera cameraUi;
    RenderTexture target;
    EventSystem events;
    IEnumerator Start()
    {
        Application.logMessageReceived += (_, __, type) => { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; };
        var run = Check();
        while (true)
        {
            object current;
            try { if (!run.MoveNext()) break; current = run.Current; }
            catch (Exception error) { CurrentPartnerInputDialogValidation.Finish(error); yield break; }
            yield return current;
        }
        CurrentPartnerInputDialogValidation.Finish(errors == 0 ? null : new Exception("Unexpected adventure tip errors: " + errors));
    }
    [Serializable] sealed class Words { public Entry[] texts; }
    [Serializable] sealed class Entry { public string key,text; }
    IEnumerator Check()
    {
        float deadline=Time.realtimeSinceStartup+10;
        while((Screen.width!=450||Screen.height!=800)&&Time.realtimeSinceStartup<deadline)yield return null;
        Require(Screen.width==450&&Screen.height==800,"Portrait viewport");
        var pipeline=UniversalRenderPipelineAsset.Create(ScriptableObject.CreateInstance<Renderer2DData>());
        GraphicsSettings.defaultRenderPipeline=pipeline;QualitySettings.renderPipeline=pipeline;
        cameraUi=new GameObject("Input dialog camera",typeof(Camera)).GetComponent<Camera>();
        cameraUi.clearFlags=CameraClearFlags.SolidColor;cameraUi.backgroundColor=new Color(.15f,.18f,.2f);
        cameraUi.transform.position=new Vector3(0,0,-10);
        target=new RenderTexture(450,800,24);cameraUi.targetTexture=target;
        var canvas=new GameObject("Input dialog viewport",typeof(RectTransform),typeof(Canvas),typeof(CanvasScaler),typeof(GraphicRaycaster)).GetComponent<Canvas>();
        canvas.renderMode=RenderMode.ScreenSpaceCamera;canvas.worldCamera=cameraUi;canvas.planeDistance=1;
        var scaler=canvas.GetComponent<CanvasScaler>();scaler.uiScaleMode=CanvasScaler.ScaleMode.ScaleWithScreenSize;
        scaler.referenceResolution=new Vector2(1080,1920);scaler.screenMatchMode=CanvasScaler.ScreenMatchMode.Expand;
        events=new GameObject("Injected input dialog events",typeof(EventSystem)).GetComponent<EventSystem>();
        var prefab=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Official/Partners/UI/Input/InputDialog.prefab");
        Require(prefab,"Current dialog imported");
        var inactive=new GameObject("Inactive input binding",typeof(RectTransform));inactive.SetActive(false);inactive.transform.SetParent(canvas.transform,false);
        var root=Object.Instantiate(prefab,inactive.transform,false);root.SetActive(false);
        foreach(var t in root.GetComponentsInChildren<Transform>(true))Require(GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(t.gameObject)==0,"No missing native script: "+t.name);
        var words=JsonUtility.FromJson<Words>(File.ReadAllText(Path.Combine(Application.dataPath,"Official/Partners/UI/Input/partner-input-texts.json"))).texts.ToDictionary(v=>v.key,v=>v.text);
        var font=root.GetComponentsInChildren<TMP_Text>(true).First(t=>t.font).font;
        typeof(TMP_FontAsset).GetField("m_SourceFontFile",BindingFlags.Instance|BindingFlags.NonPublic).SetValue(font,AssetDatabase.LoadAssetAtPath<Font>("Assets/Official/Skills/NativeText/FZY4K.ttf"));
        font.fallbackFontAssetTable.Clear();WorldMultiLanguageText.LanguageFont=()=>font;
        foreach(var text in root.GetComponentsInChildren<WorldMultiLanguageText>(true))text.Localizer=key=>words.TryGetValue(key,out var value)?value:key;
        foreach(var text in root.GetComponentsInChildren<TMP_Text>(true))text.font=font;
        var dialog=root.GetComponent<WorldInputDialog>();int closes=0,cancels=0,resets=0;string submitted=null;
        dialog.CloseWindow=_=>{closes++;root.SetActive(false);};
        dialog.Init("ui_npc_change_tag","ui_npc_input_tag",value=>submitted=value,()=>cancels++,()=>resets++,false,12);
        root.transform.SetParent(canvas.transform,false);root.transform.localPosition=Vector3.zero;root.transform.localScale=Vector3.one;root.transform.localRotation=Quaternion.identity;
        root.SetActive(true);var popup=root.GetComponent<WorldPopupWindow>();popup.Show();
        foreach(var child in root.GetComponentsInChildren<Canvas>(true))child.worldCamera=cameraUi;
        for(int i=0;i<40;i++)yield return null;Canvas.ForceUpdateCanvases();
        Require(dialog.TitleText.Text==words["ui_npc_change_tag"],"Production title localization");
        Require(dialog.PlaceholderText.Text==words["ui_npc_input_tag"],"Production placeholder localization");
        var line=root.GetComponentsInChildren<Transform>(true).Single(t=>t.name=="LineImg");
        Require(line.GetComponent<Image>().sprite&&line.GetComponent<LayoutElement>().ignoreLayout,"Current separator sprite and original layout isolation");
        Require(((RectTransform)line).rect.height==43,"Current separator height");
        Debug.Log("INPUT_REFERENCES text="+(dialog.InputField.textComponent?dialog.InputField.textComponent.name:"NULL")+" font="+(dialog.InputField.textComponent&&dialog.InputField.textComponent.font?dialog.InputField.textComponent.font.name:"NULL")+" placeholder="+(dialog.InputField.placeholder?dialog.InputField.placeholder.name:"NULL"));
        Require(dialog.InputField.textComponent&&dialog.InputField.textComponent.font&&dialog.InputField.placeholder,"Production input renderer references");
        dialog.RefreshInput("测试标签");
        yield return null;Canvas.ForceUpdateCanvases();
        Debug.Log("INPUT_LABEL text="+dialog.InputField.textComponent.text+" placeholder="+dialog.InputField.placeholder.enabled+" enabled="+dialog.InputField.isActiveAndEnabled);
        Require(dialog.InputField.textComponent.text.Contains("测试标签")&&!dialog.InputField.placeholder.enabled,"Typed text visible and placeholder hidden");Require(dialog.InputField.text=="测试标签"&&dialog.InputField.characterLimit==12,"Production text input and limit");
        Require(font.HasCharacters("测试标签"+words["ui_npc_change_tag"]+words["ui_npc_input_tag"]+words["cancel"]+words["confirm"],out uint[] missing,false,true),"Official font glyph coverage");
        foreach(var text in root.GetComponentsInChildren<TMP_Text>(true))
        {
            if(!text.gameObject.activeInHierarchy||string.IsNullOrEmpty(text.text))continue;
            text.ForceMeshUpdate(true,true);
            Require(text.fontSharedMaterial&&text.mesh,"Visible text material and generated glyph mesh: "+text.name);
            Debug.Log("INPUT_TEXT_RENDER "+text.name+" active="+text.gameObject.activeInHierarchy+" text="+text.text+" chars="+text.textInfo.characterCount+" vertices="+text.mesh.vertexCount+" color="+text.color+" atlas="+font.atlasTexture.width+"x"+font.atlasTexture.height+" shader="+text.fontSharedMaterial.shader.name+" supported="+text.fontSharedMaterial.shader.isSupported+" face="+text.fontSharedMaterial.GetColor("_FaceColor"));
        }
        Capture("input-dialog-current.png");
        Click(dialog.ConfirmBtn);Require(submitted=="测试标签"&&closes==0,"Submit callback keeps original auto-close choice");
        Click(dialog.ResetBtn);Require(resets==1,"Reset callback");
        dialog.ShowTip("ui_npc_input_tag");yield return null;Canvas.ForceUpdateCanvases();Capture("input-dialog-tip.png");
        Click(dialog.CancelBtn);Require(cancels==1&&closes==1&&dialog.InputField.text=="","Cancel closes and releases input state");
        dialog.Init("ui_npc_change_tag","ui_npc_input_tag",value=>submitted=value,autoClose:true);root.SetActive(true);yield return null;
        dialog.RefreshInput("再次提交");Click(dialog.ConfirmBtn);Require(submitted=="再次提交"&&closes==2&&dialog.InputField.text=="","Reopen, submit and automatic close");
        Destroy(root);Destroy(inactive);yield return null;
        Debug.Log("Verified current native input dialog: layout, separator, localization, input, submit, reset, cancel, reopen and disable cleanup.");
    }
    void Click(Button button)
    {
        Require(button&&button.gameObject.activeInHierarchy&&button.interactable,"Original button enabled");
        ExecuteEvents.Execute(button.gameObject,new PointerEventData(events){button=PointerEventData.InputButton.Left},ExecuteEvents.pointerClickHandler);
    }
    void Capture(string name)
    {
        Canvas.ForceUpdateCanvases();
        RenderPipeline.SubmitRenderRequest(cameraUi, new UniversalRenderPipeline.SingleCameraRequest { destination = target });
        var previous = RenderTexture.active; RenderTexture.active = target;
        var pixels = new Texture2D(target.width, target.height, TextureFormat.RGBA32, false);
        pixels.ReadPixels(new Rect(0, 0, target.width, target.height), 0, 0); pixels.Apply();
        File.WriteAllBytes(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"), name), pixels.EncodeToPNG());
        RenderTexture.active = previous; Destroy(pixels);
    }
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
}
