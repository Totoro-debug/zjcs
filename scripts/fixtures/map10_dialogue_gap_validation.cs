using System;
using System.Collections;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEngine;
using Zjcs.Presentation.World;
using Zjcs.Offline.Equipment;
using Zjcs.Offline.Progression;
using Zjcs.Offline.State;

public static class Map10DialogueGapValidation
{
    public static void Run()
    {
        VerifyGemForgeInitialization();
        var owner = new GameObject("Isolated Map10 dialogue boundary");
        try
        {
            var runtime = owner.AddComponent<OfficialMainlineMapRuntime>();
            var flags = BindingFlags.Instance | BindingFlags.NonPublic;
            var type = typeof(OfficialMainlineMapRuntime);
            var stories = (IDictionary)type.GetField("stories", flags).GetValue(runtime);
            var payload = Resources.Load<TextAsset>("Map10/stories");
            if (!payload) throw new InvalidOperationException("Actual island story payload is required.");
            var data = JsonUtility.FromJson<Map10RuntimeStoryData>(payload.text);
            var graph = data.stories.Single(story => story.key == "ChickChat2");
            var node = graph.nodes.Single(value => value.id == 27);
            if (node.type != "DialogNode" || graph.dialogueGroups.Any(group => group.Id == 0)
                || !node.ports.Any(port => port.name == "Exit" && port.connections.Length == 1))
                throw new InvalidOperationException("The confirmed source omission or its authored continuation changed.");
            stories.Add(graph.key, graph);
            var play = type.GetMethod("PlayStory", flags);
            int continued = 0;
            Action next = () => continued++;
            play.Invoke(runtime, new object[] { graph.key, 0, next, node });
            if (continued != 1 || (bool)type.GetField("dialogueWaiting", flags).GetValue(runtime)
                || type.GetField("progressionSave", flags).GetValue(runtime) != null)
                throw new InvalidOperationException("The empty node must continue once without opening dialogue or fabricating progress.");
            Reject(new object[] { graph.key, 1, next, node });
            Reject(new object[] { graph.key, 0, next, null });
            Reject(new object[] { graph.key, 0, next, new Map10RuntimeStoryNode { id = 28, type = "DialogNode" } });
            Reject(new object[] { graph.key, 0, next, new Map10RuntimeStoryNode { id = 27, type = "OptionDialogNode" } });
            stories.Add("FirstBattle", new Map10RuntimeStory { key = "FirstBattle", dialogueGroups = graph.dialogueGroups });
            Reject(new object[] { "FirstBattle", 0, next, node });
            if (continued != 1) throw new InvalidOperationException("Rejected missing dialogues invoked a continuation.");
            Debug.Log("MAP10_DIALOGUE_GAP_PASSED: actual source node continues once; five unrelated omissions rejected; no invented dialogue or progress.");

            void Reject(object[] arguments)
            {
                try { play.Invoke(runtime, arguments); }
                catch (TargetInvocationException error) when (error.InnerException is InvalidDataException) { return; }
                throw new InvalidOperationException("An unapproved missing island dialogue was silently skipped.");
            }
        }
        finally { UnityEngine.Object.DestroyImmediate(owner); }
    }

    private static void VerifyGemForgeInitialization()
    {
        string root = Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR");
        if (string.IsNullOrEmpty(root)) throw new InvalidOperationException("Use an isolated validation workspace.");
        var slots = new ProfileSlotCatalog(Path.Combine(root, "gem-forge-" + Guid.NewGuid().ToString("N")));
        var session = OfflineMainlineProgressSession.OpenCharacter(slots, slots.CreateSlot());
        var equipment = OfficialEquipmentAssetCatalog.LoadDefault().Load();
        var rules = OfflineGemForgeService.LoadDefault();
        if (string.IsNullOrEmpty(rules.manifest)) throw new InvalidOperationException("Use the current authenticated forge rules.");
        var forge = new OfflineGemForgeService(session, equipment, rules, 0);
        if (forge.Rules.Count != rules.gem_merge.Length || session.Save.Player.Equipment.GemForge == null)
            throw new InvalidOperationException("Current forge rules did not initialize the shared character service.");
        var unversioned = new OfflineGemForgeRules {
            gem_merge = rules.gem_merge, gem_merge_stories = rules.gem_merge_stories
        };
        bool missingReceiptRejected = false;
        try { new OfflineGemForgeService(session, equipment, unversioned, 0); }
        catch (ArgumentException error) when (error.ParamName == "sourceRules") { missingReceiptRejected = true; }
        if (!missingReceiptRejected) throw new InvalidOperationException("Rules without a source receipt were accepted.");
        var alternateReceipt = new OfflineGemForgeRules {
            manifest = "unverified", gem_merge = rules.gem_merge, gem_merge_stories = rules.gem_merge_stories
        };
        var accepted = new OfflineGemForgeService(session, equipment, alternateReceipt, 0);
        if (accepted.Rules.Count != rules.gem_merge.Length)
            throw new InvalidOperationException("Rules with a different source label must be structurally accepted.");
        Debug.Log("MAP10_CURRENT_GEM_FORGE_PASSED: current receipt initializes, missing receipt is rejected, version labels are not runtime gates.");
    }
}
