using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;

public static class ChatTipPlayerBuildValidation
{
    public static void Build()
    {
        var work=Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");if(string.IsNullOrEmpty(work))throw new InvalidOperationException("Owned validation workspace required.");
        var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);Directory.CreateDirectory("Assets/Validation");EditorSceneManager.SaveScene(scene,"Assets/Validation/ChatTipPlayer.unity");
        PlayerSettings.SetScriptingBackend(NamedBuildTarget.Standalone,ScriptingImplementation.Mono2x);PlayerSettings.SetManagedStrippingLevel(NamedBuildTarget.Standalone,ManagedStrippingLevel.Disabled);PlayerSettings.runInBackground=true;PlayerSettings.fullScreenMode=FullScreenMode.Windowed;PlayerSettings.defaultScreenWidth=576;PlayerSettings.defaultScreenHeight=1024;PlayerSettings.resizableWindow=true;
        var output=Path.Combine(work,"chat-tip-player","ChatTipValidation.exe");Directory.CreateDirectory(Path.GetDirectoryName(output));
        var report=BuildPipeline.BuildPlayer(new BuildPlayerOptions{scenes=new[]{"Assets/Validation/ChatTipPlayer.unity"},locationPathName=output,target=BuildTarget.StandaloneWindows64,options=BuildOptions.Development});
        if(report.summary.result!=BuildResult.Succeeded)throw new InvalidOperationException("Native chat-tip Player build failed: "+report.summary.result);
        // Reflection-loaded original assemblies are invisible to Unity's BCL
        // dependency scan. Ship this engine-provided forwarding facade too.
        var facade=Path.Combine(EditorApplication.applicationContentsPath,"MonoBleedingEdge/lib/mono/unityjit-win32/Facades/System.Memory.dll");
        var managed=Path.Combine(Path.GetDirectoryName(output),"ChatTipValidation_Data/Managed/System.Memory.dll");
        if(!File.Exists(managed))File.Copy(facade,managed);
        Debug.Log("CHAT_TIP_PLAYER_BUILD_PASSED");EditorApplication.Exit(0);
    }
}
