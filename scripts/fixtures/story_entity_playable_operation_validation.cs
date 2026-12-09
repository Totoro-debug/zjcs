using System;
using System.Collections.Generic;
using System.Reflection;
using UnityEditor;
using Zjcs.Presentation.World;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityWorldStages;

public static class StoryEntityPlayableOperationValidation
{
    sealed class Stage : ECPlayableWorldStageHandler
    {
        public readonly List<string> Calls = new List<string>();
        public override void Visible() => Calls.Add("start");
        public override void Invisible() => Calls.Add("stop");
    }
    sealed class Other : ECPlayableBaseHandler
    {
        public override void Visible() => throw new Exception("An unrelated handler was started.");
        public override void Invisible() => throw new Exception("An unrelated handler was stopped.");
    }
    public static void Run()
    {
        try
        {
            var stage = new Stage();
            var supporter = new ECPlayableSupporterView();
            typeof(ECPlayableSupporterView).GetField("mECPlayableHandlers", BindingFlags.Instance | BindingFlags.NonPublic)
                .SetValue(supporter, new List<ECPlayableBaseHandlerData> {
                    new ECPlayableBaseHandlerData { Handler = new Other() },
                    new ECPlayableBaseHandlerData { Handler = stage }
                });
            var apply = typeof(OfficialMainlineMapRuntime).GetMethod("ApplyStoryEntityPlayableOperation", BindingFlags.Static | BindingFlags.NonPublic);
            foreach (int operation in new[] { 0, 1, 2, 2, -1, 3 })
                apply.Invoke(null, new object[] { supporter, operation });
            apply.Invoke(null, new object[] { null, 2 });
            if (string.Join(",", stage.Calls) != "start,stop,stop,start,stop,start")
                throw new Exception("Original state-handler operations or Refresh ordering changed.");
            UnityEngine.Debug.Log("STORY_ENTITY_PLAYABLE_OPERATIONS_PASSED");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { UnityEngine.Debug.LogException(error); EditorApplication.Exit(1); }
    }
}
