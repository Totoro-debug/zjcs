using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using Zjcs.Offline.Home;
using Zjcs.Presentation.Home;

public static class InitialMainlineGraphValidation
{
    private sealed class Host : IHomeTutorialHost
    {
        public bool IsReady => true;
        public readonly List<string> Events = new List<string>();
        public readonly List<string> Steps = new List<string>();
        public readonly HashSet<int> Rewards = new HashSet<int>();
        public bool Complete;
        public bool TryEvaluateCondition(HomeTutorialGuide guide, HomeTutorialNode node, out bool result, out string reason)
        {
            reason = null;
            result = node.type == "CanGetFixedRewardNode"
                ? !Rewards.Contains(UnityEngine.JsonUtility.FromJson<Fields>(node.payload).FixedRewardId) : true;
            return true;
        }
        public HomeTutorialHostResult BeginOrResumeNode(HomeTutorialGuide guide, HomeTutorialNode node,
            IReadOnlyList<HomeTutorialDialogue> dialogues, string receipt, bool resume, out string reason)
        {
            reason = null;
            Steps.Add(node.type);
            if (node.type == "OptionDialogNode") return HomeTutorialHostResult.Pending;
            Fields fields = UnityEngine.JsonUtility.FromJson<Fields>(node.payload);
            if (node.type == "ChooseInitialWeaponNode") Events.Add("weapon:" + fields.WeaponType);
            if (node.type == "GetFixAwardNode" && Rewards.Add(fields.AwardId)) Events.Add("reward:" + fields.AwardId);
            return HomeTutorialHostResult.Succeeded;
        }
        public HomeTutorialHostResult PollNode(HomeTutorialGuide guide, HomeTutorialNode node, string receipt, out string reason)
        { reason = null; throw new InvalidOperationException("The harness must explicitly commit the player's choice."); }
        public void EndGuide(HomeTutorialGuide guide, bool completed) { Complete = completed; }
    }
    [Serializable] private sealed class Fields { public int FixedRewardId, WeaponType, AwardId; }

    public static void Run()
    {
        try
        {
            string work = Path.GetFullPath(Environment.GetEnvironmentVariable("ZJCS_VALIDATION_DIR"));
            if (!Path.GetFullPath(UnityEngine.Application.dataPath).StartsWith(work + Path.DirectorySeparatorChar))
                throw new InvalidOperationException("Owned validation project required.");
            var catalog = HomeTutorialCatalog.LoadInitialMainline();
            string saves = Path.Combine(work, "graph-saves-" + Guid.NewGuid().ToString("N"));
            Directory.CreateDirectory(saves);
            {
                var host = new Host();
                string save = Path.Combine(saves, "first-story.json");
                var runner = new HomeTutorialRunner(catalog, host, save);
                Require(runner.QueueGuide("FirstStory"), "Original first story is part of the shared Home catalog");
                for (int ticks = 0; ticks < 40 && !host.Complete && !runner.IsBlocked; ticks++) runner.Tick(.1f);
                Require(host.Complete && !runner.IsBlocked, "Original first story completes: " + runner.LastError);
                Require(host.Steps.SequenceEqual(new[] { "StartStoryNode", "ShowBlackMaskNode", "HideAllUINode",
                    "DialogNode", "HomePlayerPlayActionNode", "CloseBlackMaskNode", "PlayEnterGameTransitionNode", "ShowAllUINode" }),
                    "Original black-screen dialogue, actor action and reveal order are preserved");
                runner = new HomeTutorialRunner(catalog, host, save);
                Require(runner.IsGuideCompleted("FirstStory") && runner.LocalStoryCount("FirstStory") == 1
                    && runner.LocalStoryState("FirstStory") == 2 && !runner.QueueGuide("FirstStory"),
                    "Original first-story completion restores once without replaying its presentation");
            }
            foreach (int choice in new[] { 0, 1 })
            {
                string save = Path.Combine(saves, "guide-branch-" + choice + ".json");
                var host = new Host();
                var runner = new HomeTutorialRunner(catalog, host, save);
                Require(runner.QueueGuide("InitialWeapon"), "Original graph queued");
                for (int ticks = 0; ticks < 12 && !runner.IsPending; ticks++) runner.Tick(0.1f);
                Require(runner.IsPending && !runner.IsBlocked, "Original option dialogue waits for input");
                HomeTutorialGuide graph = catalog.Guide("InitialWeapon");
                HomeTutorialNode option = graph.nodes.Single(node => node.type == "OptionDialogNode");
                Require(runner.RecordOptionSelection(graph, option, "home-tutorial:InitialWeapon:" + option.id, choice), "Choice is durable");
                // Restart with the selected choice still pending: it must route directly
                // to the corresponding original branch without opening a new choice.
                runner = new HomeTutorialRunner(catalog, host, save);
                for (int ticks = 0; ticks < 40 && !host.Complete && !runner.IsBlocked; ticks++) runner.Tick(0.1f);
                Require(host.Complete && !runner.IsBlocked, "Original weapon graph finishes after restart: " + runner.LastError);
                int weapon = choice == 0 ? 201 : 200;
                int equipment = choice == 0 ? 11 : 10;
                int skill = choice == 0 ? 15 : 14;
                Require(host.Events.SequenceEqual(new[] { "weapon:" + weapon, "reward:" + equipment, "reward:" + skill }), "Original weapon/reward order");
                runner = new HomeTutorialRunner(catalog, host, save);
                Require(runner.IsGuideCompleted("InitialWeapon") && !runner.QueueGuide("InitialWeapon"), "Completed graph cannot duplicate rewards");
            }
            foreach (int claimed in new[] { 10, 11 })
            {
                var host = new Host();
                host.Rewards.Add(claimed);
                var runner = new HomeTutorialRunner(catalog, host, Path.Combine(saves, "reward-recovery-" + claimed + ".json"));
                Require(runner.QueueGuide("InitialWeapon"), "Original reward recovery graph queued");
                for (int ticks = 0; ticks < 40 && !host.Complete && !runner.IsBlocked; ticks++) runner.Tick(0.1f);
                Require(host.Complete && !runner.IsBlocked, "Original selector recovers claimed equipment: " + runner.LastError);
                Require(host.Events.SequenceEqual(new[] { "reward:" + (claimed == 10 ? 14 : 15) }), "Claimed equipment is not duplicated or reselected");
            }
            UnityEngine.Debug.Log("INITIAL_MAINLINE_GRAPH_PASSED: original first-story presentation order/completion recovery, both option branches, equipment/skill reward order and durable choice.");
            EditorApplication.Exit(0);
        }
        catch (Exception error) { UnityEngine.Debug.LogException(error); EditorApplication.Exit(1); }
    }
    private static void Require(bool value, string message) { if (!value) throw new InvalidOperationException(message); }
}
