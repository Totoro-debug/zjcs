using System;
using System.Collections;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Presentation.World;

public static class Map10EntityRulesValidation
{
    public static void Check(OfficialMainlineMapRuntime runtime)
    {
        var source = JObject.Parse(Resources.Load<TextAsset>("StoryCameraValidation/map10-entity-rules").text);
        var actual = (IDictionary)OfficialMainlineMapInspection.Get(runtime, "entityTemplates");
        var templates = (JObject)source["templates"];
        Require(actual.Count == templates.Count, "The live island template dictionary must contain the full current closure.");
        foreach (int required in new[] { 3001, 3002, 8015, 8402 })
            Require(actual.Contains(required), "A current player/gatherable/story NPC template is missing: " + required);
        int components = 0;
        foreach (var entry in templates.Properties())
        {
            int identity = int.Parse(entry.Name, System.Globalization.CultureInfo.InvariantCulture);
            var template = (Map10RuntimeEntityTemplate)actual[identity];
            var expected = (JObject)entry.Value;
            Require(template.Components.Length == expected.Count, "Current entity component closure differs: " + identity);
            foreach (var component in template.Components)
            {
                Require(expected.ContainsKey(component.Type), "A live component has no official source: " + component.Type);
                Require(JToken.DeepEquals(expected[component.Type], JToken.Parse(component.Json)),
                    "A live template component differs from current source: " + identity + "/" + component.Type);
                components++;
            }
        }
        var placements = (IDictionary)OfficialMainlineMapInspection.Get(runtime, "mapEntities");
        foreach (var placed in source["placement"]["entities"])
        {
            int identity = (int)placed["id"];
            Require(placements.Contains(identity), "An official island placement is missing: " + identity);
            var entity = placements[identity];
            int classId = (int)entity.GetType().GetField("EntityClassId").GetValue(entity);
            Require(classId == (int)placed["entity"] && actual.Contains(classId),
                "A live placement must resolve its original current template: " + identity);
        }
        Debug.Log("MAP10_ENTITY_RULES_PASSED templates=" + actual.Count + " components=" + components);
    }

    private static void Require(bool value, string message)
    { if (!value) throw new InvalidOperationException(message); }
}
