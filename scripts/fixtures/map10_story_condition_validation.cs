using System;
using System.Collections;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Zjcs.Presentation.World;

public static class Map10StoryConditionValidation
{
    const BindingFlags Flags = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static object Read(object owner, string name) => owner.GetType().GetField(name, Flags).GetValue(owner);
    static object Call(object owner, string name, params object[] args) => owner.GetType().GetMethods(Flags)
        .Single(method => method.Name == name && !method.ContainsGenericParameters && method.GetParameters().Length == args.Length
            && method.GetParameters().Select((p, i) => args[i] == null || p.ParameterType.IsInstanceOfType(args[i])).All(value => value))
        .Invoke(owner, args);
    static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }

    public static void Check(OfficialMainlineMapRuntime runtime)
    {
        var graph = new Map10RuntimeStory { key = "isolated-current-condition-boundaries", nodes = Array.Empty<Map10RuntimeStoryNode>() };
        bool Evaluate(string type, string json) => (bool)Call(runtime, "EvaluateStoryBoolean", graph,
            new Map10RuntimeStoryNode { id = 1, type = type, sourceJson = json }, 0);
        string key = "validation-map10-owned-condition-" + Guid.NewGuid().ToString("N");
        string active = "{\"StoryGOKey\":\"" + key + "\",\"IsActive\":1}";
        string inactive = "{\"StoryGOKey\":\"" + key + "\",\"IsActive\":0}";
        string registered = "{\"Key\":\"" + key + "\",\"Register\":1}";
        string unregistered = "{\"Key\":\"" + key + "\",\"Register\":0}";
        var registry = Read(runtime, "storyUiNodes");
        Require(!Evaluate("IsStoryGoActiveNode", active) && !Evaluate("IsStoryGoActiveNode", inactive),
            "The original UI-active query rejects a missing registration for either requested state");
        Require(!Evaluate("NodeRegisterConditionNode", registered) && Evaluate("NodeRegisterConditionNode", unregistered),
            "Original register/unregister predicates distinguish missing registration");
        var parent = new GameObject("Owned inactive condition parent"); parent.SetActive(false);
        var child = new GameObject("Owned activeSelf condition node"); child.transform.SetParent(parent.transform, false);
        try
        {
            Call(registry, "RegisterNode", key, child);
            Require(Evaluate("NodeRegisterConditionNode", registered) && !Evaluate("NodeRegisterConditionNode", unregistered),
                "An inactive-in-hierarchy node remains registered in the original registry");
            Require(Evaluate("IsStoryGoActiveNode", active) && !Evaluate("IsStoryGoActiveNode", inactive),
                "The original query reads activeSelf independently of an inactive ancestor");
            child.SetActive(false);
            Require(!Evaluate("IsStoryGoActiveNode", active) && Evaluate("IsStoryGoActiveNode", inactive),
                "The original query follows the node's own active state");
            foreach (string type in new[] { "HasEmptySkillSlotNode", "HasNoWearSkillNode", "HasNoWearSkillConditionNode" })
                Require(!Evaluate(type, "{\"SkillPlanIndex\":-1,\"SkillType\":100,\"SkillTypes\":[100]}"),
                    "The original skill condition rejects an invalid plan: " + type);
        }
        finally { Call(registry, "UnregisterNode", key); UnityEngine.Object.Destroy(parent); }
        Debug.Log("MAP10_CURRENT_UI_CONDITION_BOUNDARIES_PASSED");
    }
}
