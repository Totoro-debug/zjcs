using System;
using System.Collections;
using System.Reflection;
using UnityEngine;
using UnityEditor;
using Zjcs.Presentation.World;
using Zjcs.Offline.Story;

public static class StoryBattleResultRuntimeValidation
{
    const BindingFlags Private = BindingFlags.Instance | BindingFlags.NonPublic;
    static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); }

    public static void Run()
    {
        try
        {
            foreach (int stage in new[] { -1, 0, 1001 })
            foreach (string outcome in new[] { "Win", "Lost", "Leave" }) Check(stage, outcome);
            Debug.Log("STORY_BATTLE_RESULT_RUNTIME_PASSED");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }

    static void Check(int stage, string outcome)
    {
        var root = new GameObject("Isolated story battle result wait");
        IEnumerator routine = null;
        try
        {
            var runtime = root.AddComponent<OfficialMainlineMapRuntime>();
            Type type = typeof(OfficialMainlineMapRuntime);
            int next = -1;
            type.GetField("storyResume", Private).SetValue(runtime, (Action<int>)(value => next = value));
            var node = new Map10RuntimeStoryNode { id = 61, type = "WaitGameResultNode",
                sourceJson = "{\"StageId\":" + stage + ",\"LeaveOnOutsideBattle\":0,\"WaitGameDestroy\":0}",
                ports = new[] { Port("Win", 47), Port("Lost", 48), Port("Leave", 49), Port("Exit", 50) } };
            var fieldType = type.GetNestedType("StoryGameResultFields", BindingFlags.NonPublic);
            var fields = JsonUtility.FromJson(node.sourceJson, fieldType);
            routine = (IEnumerator)type.GetMethod("ObserveStoryBattleResult", Private).Invoke(runtime, new[] { (object)node, fields });
            Require(routine.MoveNext() && next == -1, "Waiting must not launch a battle or immediately leave");
            var wait = (StoryBattleResultWait)type.GetField("storyBattleResultWait", Private).GetValue(runtime);
            Require(wait != null && type.GetField("battleController", Private).GetValue(runtime) == null,
                "The production wait owns only its subscription");
            if (stage > 0)
            {
                wait.OnResult(2001, true);
                Require(routine.MoveNext() && next == -1, "Ignore unrelated stage results");
            }
            if (outcome == "Leave") wait.OnGameChanged(false);
            else wait.OnResult(1001, outcome == "Win");
            Require(!routine.MoveNext() && next == (outcome == "Win" ? 47 : outcome == "Lost" ? 48 : 49),
                "The production adapter resumes the exact official result port");
            Require(type.GetField("storyBattleResultWait", Private).GetValue(runtime) == null,
                "Completed wait releases its subscription");
        }
        finally { (routine as IDisposable)?.Dispose(); UnityEngine.Object.DestroyImmediate(root); }
    }

    static Map10RuntimeStoryPort Port(string name, int next) => new Map10RuntimeStoryPort
    { name = name, connections = new[] { new Map10RuntimeStoryConnection { nodeId = next, port = "Entry" } } };
}
