using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Official.HomeHudUI;
using Zjcs.Official.ProfessionUI;

public static class CurrentHomeTipGraphSnapshotsValidation
{
    private static void Require(bool value, string message)
    {
        if (!value) throw new InvalidOperationException(message);
    }

    private static string Sha(byte[] bytes)
    {
        using var hash = SHA256.Create();
        return BitConverter.ToString(hash.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
    }

    public static void Run()
    {
        var work = Environment.GetEnvironmentVariable("ZJCS_TIP_GRAPH_VALIDATION_DIR");
        var fixture = JObject.Parse(File.ReadAllText(Path.Combine(work, "tip-graph-validation-cases.json")));
        int objects = 0, managed = 0, selectors = 0, graphs = 0;
        var types = new System.Collections.Generic.HashSet<string>();
        foreach (var item in (JArray)fixture["outputs"])
        {
            var path = (string)item["path"];
            var asset = AssetDatabase.LoadAssetAtPath<TextAsset>(path.Substring("unity/".Length));
            Require(asset && Sha(asset.bytes) == (string)item["sha256"], "Actual imported snapshot bytes: " + path);
            var data = JObject.Parse(asset.text);
            Require((string)data["manifest"] == (string)fixture["manifest"], "Current snapshot manifest");
            var entries = (JObject)data["objects"];
            Require(entries.Count == (int)item["object_count"], "Complete imported object closure");
            foreach (var entry in entries.Properties())
            {
                var value = entry.Value;
                Require(((string)value["type"]).StartsWith("TipDot", StringComparison.Ordinal), "Native tip type");
                Require((string)value["source"]["manifest"] == (string)fixture["manifest"], "Current object provenance");
                var fields = (JObject)value["fields"];
                Require(fields["m_Script"] is JObject && fields["m_Name"] != null, "Complete native object header");
                var refs = fields["references"] as JObject;
                if (refs != null)
                {
                    Require((int)refs["version"] == 2, "Managed reference container version");
                    var rows = (JArray)refs["RefIds"];
                    var ids = rows.Select(r => (long)r["rid"]).ToArray();
                    Require(ids.Distinct().Count() == ids.Length, "Unique managed reference identities");
                    foreach (var row in rows)
                    {
                        var name = (string)row["type"]["class"];
                        if (string.IsNullOrEmpty(name)) continue;
                        Require(row["data"] is JObject, "Complete managed payload: " + name);
                        types.Add(name); managed++;
                    }
                    foreach (var reference in fields.DescendantsAndSelf().OfType<JObject>()
                        .Where(o => o.Count == 1 && o["rid"] != null))
                    {
                        long rid = (long)reference["rid"];
                        Require(rid == -2 || ids.Contains(rid), "Resolved managed reference in " + entry.Name);
                    }
                }
                objects++;
            }
            foreach (var address in (JArray)item["selector_addresses"])
            {
                var addressPath = ((string)address["path"]).Substring("unity/".Length);
                var loaded = AssetDatabase.LoadAssetAtPath<ScriptableObject>(addressPath);
                Require(loaded, "Actual serialized selector address: " + addressPath);
                var original = (string)address["identity"];
                var fields = entries[original]["fields"];
                Require(loaded.name == (string)fields["m_Name"], "Preserved original address name");
                if (loaded is HomeTipDotGraphAddress graph)
                {
                    Require(graph.sourceGraphData == asset && graph.originalIdentity == original, "Graph-to-snapshot binding");
                    Require((int)graph.Type == (int)fields["Type"] && (int)graph.Scope == (int)fields["Scope"], "Native graph scope/type");
                    graphs++;
                }
                else if (loaded is HomeTipDotNodeAddress node)
                {
                    Require(node.sourceGraphData == asset && node.originalIdentity == original, "Node-to-snapshot binding");
                    Require(node.graph && node.TipDotNodeId == (int)fields["TipDotNodeId"], "Native node graph and ID");
                    var selector = new TipDotGraphNodeSelector { GraphNode = node };
                    var key = selector.GetTipDotNodeKey();
                    Require(key.GraphName == node.graph.name && key.NodeName == node.TipDotNodeId.ToString(), "Production selector resolves current imported address");
                    Require(selector.Clone().GetTipDotNodeKey().Equals(key), "Production selector clone preserves the binding");
                    selectors++;
                }
                else throw new InvalidOperationException("Unexpected address type: " + loaded.GetType().FullName);
            }
        }
        Require(objects > 2000 && managed > 1000 && selectors > 0 && graphs > 0, "Complete changed snapshot and selector coverage");
        Require(types.Contains("TipDotActivityPiggyBankUpgradeConditionNode")
            && types.Contains("TipDotChatMentionConditionNode") && types.Contains("TipDotSwitchRoleNewConditionNode"), "New current managed payload types preserved");
        var result = new JObject { ["passed"] = true, ["manifest"] = fixture["manifest"],
            ["plan_sha256"] = fixture["plan_sha256"], ["snapshots"] = ((JArray)fixture["outputs"]).Count,
            ["objects"] = objects, ["managed_payloads"] = managed, ["node_selectors"] = selectors,
            ["graph_addresses"] = graphs, ["managed_types"] = types.Count };
        File.WriteAllText(Path.Combine(work, "tip-graph-unity-result.json"), result.ToString());
        Debug.Log("[Current tip graph snapshots] passed: " + result.ToString(Newtonsoft.Json.Formatting.None));
    }
}
