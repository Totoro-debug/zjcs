using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
public static class CurrentBattleSpeedUnityValidation
{
    const string Key="Zjcs.CurrentBattleSpeedUnityValidation";
    [InitializeOnLoadMethod] static void Hook()
    {
        EditorApplication.playModeStateChanged+=state=>
        {
            if(!SessionState.GetBool(Key,false)) return;
            if(state==PlayModeStateChange.EnteredPlayMode)
            {
                var runner=new GameObject("Current speed controller and actual widget").AddComponent<CurrentBattleSpeedUnityValidationRunner>();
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
            string request=Path.Combine(work,"speed-ui-run.request");
            if(File.Exists(request)) {File.Delete(request);SessionState.SetBool(Key+".request",true);AssetDatabase.Refresh();return;}
            if(SessionState.GetBool(Key+".request",false)) {SessionState.SetBool(Key+".request",false);Run();}
        };
    }
    public static void Run()
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"speed-ui-result.json"),JsonUtility.ToJson(new Result{passed=false,error="Running the actual speed widget/controller flow."}));
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
        SessionState.SetBool(Key,true);SessionState.SetInt(Key+".exit",1);EditorApplication.isPlaying=true;
    }
    static void Finish(string failure)
    {
        File.WriteAllText(Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"speed-ui-result.json"),JsonUtility.ToJson(new Result{passed=failure==null,error=failure},true));
        SessionState.SetInt(Key+".exit",failure==null?0:1);EditorApplication.isPlaying=false;
    }
    [Serializable] sealed class Result {public bool passed;public string error;}
}
