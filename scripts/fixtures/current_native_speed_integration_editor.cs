using System;
using System.IO;
using System.Reflection;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
public static class CurrentNativeSpeedIntegrationValidation
{
    const string Key="Zjcs.CurrentNativeSpeedIntegrationValidation";
    [InitializeOnLoadMethod] static void Hook()
    {
        EditorApplication.playModeStateChanged+=state=>
        {
            if(!SessionState.GetBool(Key,false)) return;
            if(state==PlayModeStateChange.EnteredPlayMode)
            {
                var runner=new GameObject("Current speed controller and actual widget").AddComponent<CurrentNativeSpeedIntegrationValidationRunner>();
                runner.Completed=Finish;
            }
            if(state==PlayModeStateChange.EnteredEditMode)
            {
                SessionState.SetBool(Key,false);
                if(SessionState.GetInt(Key+".exit",1)==0 || Environment.GetEnvironmentVariable("ZJCS_ROUND_KEEP_EDITOR")!="1")
                    EditorApplication.delayCall+=()=>EditorApplication.Exit(SessionState.GetInt(Key+".exit",1));
            }
        };
        EditorApplication.update+=()=>
        {
            if(EditorApplication.isCompiling || EditorApplication.isPlayingOrWillChangePlaymode) return;
            string work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");if(string.IsNullOrEmpty(work)) return;
            string request=Path.Combine(work,"native-speed-integration-run.request");
            if(File.Exists(request)) {File.Delete(request);SessionState.SetBool(Key+".request",true);AssetDatabase.Refresh();return;}
            if(SessionState.GetBool(Key+".request",false)) {SessionState.SetBool(Key+".request",false);Run();}
        };
    }
    public static void Run()
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"native-speed-integration-result.json"),JsonUtility.ToJson(new Result{passed=false,error="Running the actual speed widget/controller flow."}));
        ConfigureView();
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Key,true);SessionState.SetInt(Key+".exit",1);EditorApplication.isPlaying=true;
    }
    static void ConfigureView()
    {
        var editor = typeof(UnityEditor.Editor).Assembly;
        var sizesType = editor.GetType("UnityEditor.GameViewSizes");
        var sizes = typeof(ScriptableSingleton<>).MakeGenericType(sizesType).GetProperty("instance").GetValue(null);
        var group = sizesType.GetMethod("GetGroup").Invoke(sizes, new[] {Enum.ToObject(editor.GetType("UnityEditor.GameViewSizeGroupType"), 1)});
        var size = Activator.CreateInstance(editor.GetType("UnityEditor.GameViewSize"), BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic,
            null, new object[] {Enum.ToObject(editor.GetType("UnityEditor.GameViewSizeType"), 1), 720, 1280, "Native speed integration"}, null);
        group.GetType().GetMethod("AddCustomSize").Invoke(group, new[] {size});
        var index = (int)group.GetType().GetMethod("GetTotalCount").Invoke(group, null) - 1;
        var viewType = editor.GetType("UnityEditor.GameView");
        var view = EditorWindow.GetWindow(viewType, false, null, false);
        viewType.GetProperty("selectedSizeIndex", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).SetValue(view, index);
    }

    static void Finish(string failure)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"native-speed-integration-result.json"),JsonUtility.ToJson(new Result{passed=failure==null,error=failure,inputs=File.ReadAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"native-speed-integration-input-sha256.txt")).Trim()},true));
        SessionState.SetInt(Key+".exit",failure==null?0:1);EditorApplication.isPlaying=false;
    }
    [Serializable] sealed class Result {public bool passed;public string error;public string inputs;}
}
