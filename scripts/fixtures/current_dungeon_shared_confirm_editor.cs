using System;
using System.IO;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class CurrentDungeonSharedConfirmValidation
{
    const string Key="Zjcs.CurrentDungeonSharedConfirmValidation";
    [Serializable]sealed class Result{public bool passed;public string error;}
    static string ResultPath=>Path.Combine(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"),"dungeon-shared-confirm-result.json");
    [InitializeOnLoadMethod]static void Hook()
    {
        EditorApplication.playModeStateChanged+=state=>
        {
            if(!SessionState.GetBool(Key,false))return;
            if(state==PlayModeStateChange.EnteredPlayMode)new GameObject("Current shared confirmation lifecycle").AddComponent<CurrentDungeonSharedConfirmRunner>().Completed=Finish;
            if(state==PlayModeStateChange.EnteredEditMode){SessionState.SetBool(Key,false);EditorApplication.delayCall+=()=>EditorApplication.Exit(SessionState.GetInt(Key+".exit",1));}
        };
        EditorApplication.update+=()=>
        {
            if(!SessionState.GetBool(Key,false)||!EditorApplication.isPlaying)return;
            // Same background Game-view repaint used by the existing native
            // currency-window harness. It never focuses the editor window.
            EditorWindow.GetWindow(typeof(Editor).Assembly.GetType("UnityEditor.GameView"),false,"Game",false).Repaint();
            if(EditorApplication.timeSinceStartup>SessionState.GetFloat(Key+".deadline",0))Finish("Native confirmation lifecycle timed out");
        };
    }
    public static void Run()
    {
        if(Application.isBatchMode)throw new InvalidOperationException("The original end-of-frame text layout requires a rendered editor; use the existing internal-display guard without -batchmode.");
        File.WriteAllText(ResultPath,JsonUtility.ToJson(new Result{passed=false,error="Running current native confirmation"}));
        CurrentDungeonSharedConfirmAssetsValidation.Check();
        EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);Application.runInBackground=true;
        SessionState.SetBool(Key,true);SessionState.SetInt(Key+".exit",1);SessionState.SetFloat(Key+".deadline",(float)EditorApplication.timeSinceStartup+80);
        EditorApplication.isPlaying=true;
    }
    static void Finish(string failure)
    {
        File.WriteAllText(ResultPath,JsonUtility.ToJson(new Result{passed=failure==null,error=failure},true));
        SessionState.SetInt(Key+".exit",failure==null?0:1);EditorApplication.isPlaying=false;
    }
}
