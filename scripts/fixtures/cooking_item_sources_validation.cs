using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.CookingUI;
using O = CookingSourceOriginal;

public static partial class CookingItemSourceValidation
{
    public static void Run()
    {
        try {
            string workspace = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
            var marker = JObject.Parse(File.ReadAllText(Path.Combine(workspace, ".zjcs-validation.json")));
            string repository = Path.GetFullPath((string)marker["repository"]);
            if ((int)marker["format"] != 1
                || !string.Equals(Directory.GetParent(workspace).FullName, Path.Combine(repository, "output", "validation"), StringComparison.OrdinalIgnoreCase)
                || !string.Equals(Path.GetFullPath(Application.dataPath), Path.Combine(workspace, "world-unity", "Assets"), StringComparison.OrdinalIgnoreCase))
                throw new InvalidOperationException("Use the owned isolated cooking source project.");
            string output = Environment.GetEnvironmentVariable("ZJCS_COOKING_SOURCE_OUTPUT");
            var input = JObject.Parse(File.ReadAllText(Path.Combine(output, "cooking-source-reference.json")));
            new O.Parsers(input);
            var native = OfflineCookingItemSources.LoadDefault();
            var expected = input["Items"].ToDictionary(row => (int)row["ItemId"], row => row["Sources"].ToArray());
            var actual = expected.Keys.ToDictionary(id => id, _ => new List<(O.ItemSourceData source, string parameter)>());
            var config = new O.ItemSourceConfigAgent();
            var generators = new O.IItemSourceAgent[] { new O.ItemSourceQuickBuyAgent(), config, new O.ItemSourceItemMergeAgent(),
                new O.ItemSourceCookingAgent(), new O.ItemSourceNationShopAgent(), new O.ItemSourceMapResourceAgent(), new O.ItemSourceTradingPostAgent() };
            foreach (var generator in generators) {
                foreach (var row in generator.GenerateSourceData()) {
                    if (!actual.ContainsKey(row.ItemId)) continue;
                    string parameter = string.Empty;
                    if (ReferenceEquals(generator, config) && !config.TryGetSourceParam(row, out parameter)) throw new Exception("Original config source lost its parameter identity.");
                    actual[row.ItemId].Add((row, parameter));
                }
                if (generator is O.ItemSourceNationShopAgent)
                    foreach (int id in input["Tables"]["game_settings"]["IgnoreSourceItemIdList"].Values<int>())
                        if (actual.ContainsKey(id)) actual[id].Clear();
            }
            int checks = 0, merchants = 0;
            void Check(bool valid, string message) { checks++; if (!valid) throw new InvalidOperationException(message); }
            Check(native.Catalog.ItemIds.OrderBy(id => id).SequenceEqual(expected.Keys.OrderBy(id => id)), "Complete actual cooking source item closure.");
            Check(native.MerchantMaxShowCount == (int)input["Tables"]["game_settings"]["NationShopItemSourceMaxShowCount"], "Original merchant display cap.");
            foreach (int id in expected.Keys) {
                var rows = native.Catalog.GetSources(id);
                Check(actual[id].Count == expected[id].Length && rows.Count == actual[id].Count, "Original source generator row count: " + id);
                for (int index = 0; index < rows.Count; index++) {
                    var reference = actual[id][index]; var row = rows[index]; var projected = expected[id][index];
                    Check(row.ItemId == reference.source.ItemId && (int)row.Type == (int)reference.source.SourceType
                        && row.Parameter == (reference.parameter ?? string.Empty)
                        && row.BlockCondition == (reference.source is O.ItemSourceBlockData blocked ? blocked.BlockCondition : 0),
                        "Original generator order, type, parameter and block condition: " + id + ":" + index);
                    if (reference.source is O.NationShopItemSourceData merchant) {
                        var restored = native.GetMerchant(row); merchants++;
                        Check(restored.MapClassId == merchant.MapClass && restored.LoEntityId == merchant.LoEntityId
                            && restored.ShopLevelGroupId == merchant.ShopLevelGroupId
                            && restored.Region == (int)projected["Region"] && restored.EntityClassId == (int)projected["EntityClassId"],
                            "Actual original merchant/group identity and independently verified map placement: " + id);
                    }
                }
            }
            CheckMerchantSources(input, native, output, ref checks);
            File.WriteAllText(Path.Combine(output, "result.json"), new JObject { ["success"] = true, ["checks"] = checks, ["items"] = expected.Count, ["merchants"] = merchants }.ToString());
            Debug.Log("COOKING_ITEM_SOURCES_PASSED: " + checks + " checks; complete original source rows and shared native catalog; availability and navigation remain separate.");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { Debug.LogException(error); EditorApplication.Exit(1); }
    }
}
