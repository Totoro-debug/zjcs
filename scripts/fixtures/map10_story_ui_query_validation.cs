using System;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using UnityEngine.EventSystems;
using Zjcs.Official.StoryNodes;
using Zjcs.Official.WorldUI;
using Zjcs.Presentation.World;

public static class Map10StoryUiQueryValidation
{
    public static void Run()
    {
        try { Verify(); EditorApplication.Exit(0); }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }

    public static void Verify()
    {
        GameObject owner = null, parent = null;
        try
        {
            owner = new GameObject("Isolated story query runtime");
            var runtime = owner.AddComponent<OfficialMainlineMapRuntime>();
            var members = BindingFlags.NonPublic | BindingFlags.Instance;
            var nodes = (StoryNodeRegisterMgr)typeof(OfficialMainlineMapRuntime).GetField("storyUiNodes", members).GetValue(runtime);
            var evaluate = typeof(OfficialMainlineMapRuntime).GetMethod("EvaluateStoryBoolean", members);
            var catalog = JObject.Parse(Resources.Load<TextAsset>("StoryCameraValidation/island-stories").text);
            parent = new GameObject("Isolated tab parent");
            var target = new GameObject("Registered native tab", typeof(RectTransform), typeof(WorldTabItem));
            target.transform.SetParent(parent.transform, false);
            var input = new GameObject("Isolated query input", typeof(EventSystem));
            input.transform.SetParent(parent.transform, false);
            var tab = target.GetComponent<WorldTabItem>();
            int checks = 0;
            foreach (var story in ((JObject)catalog["graphs"]).Properties())
            foreach (var source in ((JObject)story.Value["nodes"]).Properties().Select(p => p.Value)
                .Where(n => (string)n["_type"] == "TabItemActiveConditionNode" || (string)n["_type"] == "IsUITabItemStateNode"))
            {
                var graph = new Map10RuntimeStory { key = story.Name };
                var node = new Map10RuntimeStoryNode { id = (int)source["NodeId"],
                    type = (string)source["_type"], sourceJson = source.ToString() };
                var fields = JObject.Parse(node.sourceJson);
                string key = (string)(fields["StoryNodeKey"] ?? fields["StoryUIKey"]);
                bool expected = (int)fields["IsOn"] != 0;
                bool Query() => (bool)evaluate.Invoke(runtime, new object[] { graph, node, 0 });
                void Require(bool value, string state)
                { if (!value) throw new InvalidOperationException(graph.key + ":" + node.id + " " + state); checks++; }
                Require(!Query(), "An absent registration must not satisfy either selection state.");
                nodes.RegisterNode(key, target);
                tab.SetIsOnWithoutNotify(!expected);
                Require(!Query(), "A visible, unselected tab must not satisfy the selected-tab condition.");
                tab.OnPointerClick(new PointerEventData(input.GetComponent<EventSystem>())
                    { button = PointerEventData.InputButton.Left });
                Require(tab.isOn == expected, "Native tab input changes its selected state.");
                Require(Query(), "The registered native tab selection satisfies the condition.");
                parent.SetActive(false);
                Require(Query(), "Hiding an ancestor must not change the native selection query.");
                nodes.UnregisterNode(key);
                Require(!Query(), "Unregistration must invalidate the condition.");
                parent.SetActive(true);
                fields["IsOn"] = 0;
                node.sourceJson = fields.ToString();
                Require(!Query(), "An absent tab must not satisfy an off-state query.");
                nodes.RegisterNode(key, target);
                tab.SetIsOnWithoutNotify(false);
                Require(Query(), "A registered unselected tab satisfies the off-state query.");
                tab.SetIsOnWithoutNotify(true);
                Require(!Query(), "A selected tab must not satisfy the off-state query.");
                nodes.UnregisterNode(key);
            }
            if (checks == 0) throw new InvalidOperationException("No current island tab queries were exercised.");
            Debug.Log("MAP10_STORY_UI_QUERIES_PASSED checks=" + checks);
        }
        finally
        {
            if (parent) UnityEngine.Object.DestroyImmediate(parent);
            if (owner) UnityEngine.Object.DestroyImmediate(owner);
        }
    }
}
