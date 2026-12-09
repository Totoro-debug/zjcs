using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Presentation.World;

public static class Map10EntityStateConditionValidation
{
    public static void Check(OfficialMainlineMapRuntime runtime)
    {
        const BindingFlags flags = BindingFlags.Instance | BindingFlags.NonPublic;
        var evaluate = runtime.GetType().GetMethod("EvaluateStoryBoolean", flags);
        var tags = (Dictionary<int, Map10RuntimeLogicTag>)OfficialMainlineMapInspection.Get(runtime, "mapLogicTags");
        var entities = (IDictionary)OfficialMainlineMapInspection.Get(runtime, "mapEntities");
        var save = OfficialMainlineMapInspection.Get(runtime, "localSave");
        var states = save.GetType().GetField("mapLogicStates", flags | BindingFlags.Public);
        var originals = JObject.Parse(Resources.Load<TextAsset>("StoryCameraValidation/island-stories").text);
        foreach (string key in new[] { "ClickFangBei", "UnlockMonument" })
        {
            var source = ((JObject)originals["graphs"][key]["nodes"]).Properties().Select(p => p.Value)
                .Single(node => (string)node["_type"] == "WaitMapEntityInStateConditionNode");
            var tag = tags.Values.Single(value => value.Tag == (string)source["Tag"]);
            var entity = entities[tag.LogicId];
            var originalStates = (Map10RuntimeMapLogicState[])states.GetValue(save);
            int originalMap = tag.MapClass;
            var node = new Map10RuntimeStoryNode { id = (int)source["NodeId"], type = (string)source["_type"] };
            var story = new Map10RuntimeStory { key = key, nodes = new[] { node } };
            bool Check(JObject fields)
            {
                node.sourceJson = fields.ToString();
                return (bool)evaluate.Invoke(runtime, new object[] { story, node, 0 });
            }
            try
            {
                int target = (int)source["State"];
                states.SetValue(save, originalStates.Where(value => value.Tag != tag.Tag)
                    .Concat(new[] { new Map10RuntimeMapLogicState { Tag = tag.Tag, State = target } }).ToArray());
                Require(Check((JObject)source), "Authored state matches: " + key);
                var fields = (JObject)source.DeepClone();
                fields["State"] = target + 1;
                Require(!Check(fields), "Different state cannot trigger: " + key);
                fields = (JObject)source.DeepClone();
                fields["LoEntityId"] = tag.LogicId;
                fields["Tag"] = "";
                Require(!Check(fields), "Legacy ID has map zero, even when the local entity exists");
                fields["Tag"] = "missing-isolated-test-tag";
                Require(!Check(fields), "Invalid tag cannot fall back to a local ID");
                tag.MapClass = 11;
                Require(!Check((JObject)source), "A matching ID and state from a different map cannot trigger");
                tag.MapClass = originalMap;
                entities.Remove(tag.LogicId);
                Require(!Check((JObject)source), "An entity absent from the current map cannot trigger");
            }
            finally
            {
                tag.MapClass = originalMap;
                entities[tag.LogicId] = entity;
                states.SetValue(save, originalStates);
            }
        }
        Debug.Log("MAP10_ENTITY_STATE_CONDITION_PASSED");
    }

    static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); }
}
