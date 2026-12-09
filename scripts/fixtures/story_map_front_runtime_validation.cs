using System;
using System.Collections;
using System.Reflection;
using Zjcs.Presentation.World;
using UnityEngine;

public static class StoryMapFrontRuntimeValidation
{
    const BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;

    public static IEnumerator Begin(OfficialMainlineMapRuntime runtime)
    {
        var wait = (IEnumerator)runtime.GetType().GetMethod("WaitForStoryMapFront", Private).Invoke(runtime, null);
        if (!wait.MoveNext()) throw new InvalidOperationException("The actual island load must hold the map foreground wait.");
        return wait;
    }

    public static void Ready(OfficialMainlineMapRuntime runtime, IEnumerator wait)
    {
        try
        {
            if (wait.MoveNext()) throw new InvalidOperationException("The displayed island must release the foreground wait without another frame.");
            Debug.Log("STORY_MAP_FRONT_RUNTIME_PASSED");
        }
        finally
        {
            ((IDisposable)wait).Dispose();
            runtime.GetType().GetMethod("ResetStoryWaitMask", Private).Invoke(runtime, null);
        }
    }
}
