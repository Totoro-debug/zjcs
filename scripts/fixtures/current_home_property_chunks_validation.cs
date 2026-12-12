using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;
using Newtonsoft.Json.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;
using Zjcs.Offline.HomePlayerHealthUI;
using Zjcs.Offline.CharacterCreation;
using Zjcs.Official.HomeExperienceRules;

public static class CurrentHomePropertyChunksValidation
{
    public static OfficialCharacterCatalog Baseline;
    static void Require(bool condition, string message)
    { if (!condition) throw new InvalidOperationException(message); }
    static string Read(string field)
    {
        var paths = JObject.Parse(File.ReadAllText(Path.Combine(
            Environment.GetEnvironmentVariable("ZJCS_PROPERTY_CHUNKS_DIR"), "property-validation-paths.json")));
        var asset = AssetDatabase.LoadAssetAtPath<TextAsset>((string)paths[field]);
        Require(asset != null, "Bound property validation input: " + field);
        return asset.text;
    }
    public static void Run()
    {
        string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_PROPERTY_CHUNKS_DIR"));
        string owner = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
        Require(Path.GetFullPath(Application.dataPath).StartsWith(owner + Path.DirectorySeparatorChar), "Owned isolated Unity project required");
        Require(File.Exists(Path.Combine(work, ".zjcs-validation.json")), "Owned validation artifacts required");
        int errors = 0;
        Application.logMessageReceived += (message, stack, type) =>
        { if (type == LogType.Error || type == LogType.Exception || type == LogType.Assert) errors++; };
        AudioListener.volume = 0;
        bool passed = false;
        try
        {
            Baseline = OfficialCharacterCatalog.Parse(Read("progressionRules"), Read("timedAppearanceItems"),
                Read("wardrobeItems"), Read("wardrobeRules"), Read("characterOverview"));
            var rules = OfflineHomeNoBlessConfiguration.LoadDefault();
            var merged = rules.CreatePropertyCatalog(Baseline);
            var raw = JObject.Parse(Resources.Load<TextAsset>("Home/no-bless-property-chunks").text);
            Require(!string.IsNullOrEmpty((string)raw["manifest"]), "Current chunk source");
            var settings = merged.Rows("game_settings").Single();
            Require(!settings.ContainsKey("EnableGmProps"), "Removed official setting is absent from actual consumer");
            var groups = (Dictionary<int, Dictionary<int, Dictionary<int, long>>>)typeof(OfficialCharacterCatalog)
                .GetField("levelProps", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(merged);
            int checkedRows = 0;
            foreach (var property in ((JObject)raw["level_prop"]).Properties())
            {
                int groupId = int.Parse(property.Name);
                foreach (var row in ((JObject)property.Value["rows"]).Properties())
                {
                    var expected = ((JObject)row.Value).Properties().ToDictionary(p => int.Parse(p.Name), p => (long)p.Value);
                    var actual = groups[groupId][int.Parse(row.Name)];
                    Require(actual.Count == expected.Count && expected.All(p => actual[p.Key] == p.Value), "Actual native property group ingestion " + groupId);
                    checkedRows++;
                }
            }
            Require(groups.ContainsKey(1307) && groups.ContainsKey(1357), "Current subrank rows have both newly required native groups");
            var slots = new ProfileSlotCatalog(Path.Combine(work, "isolated-property-saves"));
            string slot = slots.CreateSlot();
            var profile = OfflineMainlineProgressSession.OpenCharacter(slots, slot);
            Require(profile.ApplyCharacterMutation(player =>
            {
                player.SubRank = CharacterCreationOfflineService.InitialSubRank;
                player.Rank = Baseline.RankOfSubRank(player.SubRank);
            }).IsApplied, "Isolated property scenario uses the production initial character rank");
            var growth = new OfflineCharacterProgressionService(profile, merged);
            HomeNoBlessProfileChecks.Run(profile, growth);
            var view = new OfflineHomeNoBlessPlayerView(growth.Player, Rank.Norank, 0, rules);
            long rating = view.Evaluate(growth.PropertyCalculator, profile.Save.World, 0).CombatRating;
            Require(profile.ApplyCharacterMutation(player => player.CharacterName = "当前属性恢复验证").IsApplied, "Actual isolated profile commit");
            var restored = OfflineMainlineProgressSession.OpenCharacter(new ProfileSlotCatalog(Path.Combine(work, "isolated-property-saves")), slot);
            var restoredGrowth = new OfflineCharacterProgressionService(restored, merged);
            var restoredView = new OfflineHomeNoBlessPlayerView(restoredGrowth.Player, Rank.Norank, 0, rules);
            Require(restored.Save.Player.CharacterName == "当前属性恢复验证" &&
                restoredView.Evaluate(restoredGrowth.PropertyCalculator, restored.Save.World, 0).CombatRating == rating,
                "Current native property calculation survives actual disk reopen");
            Require(errors == 0, "No Unity errors during actual property calculation");
            Debug.Log("CURRENT_HOME_PROPERTY_CHUNKS_PASSED: actual property merge, " + checkedRows +
                " native rows, current required groups, complete no-blessing/profile/property scenarios and disk reopen; data consumer scope.");
            passed = true;
        }
        catch (Exception error) { Debug.LogException(error); }
        File.WriteAllText(Path.Combine(work, "home-property-chunks-result.json"), passed ? "{\"passed\":true}" : "{\"passed\":false}");
        EditorApplication.Exit(passed ? 0 : 1);
    }
}
