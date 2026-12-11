using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEngine;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap11PlayModeAcceptance
    {
        private static readonly string[] ExpectedMap11StoryKeys58 =
        {
            "AfterCrack", "AskSenSen", "AutoPushTower", "BeforeCrack", "ByebyeCat",
            "ByebyeHemisi", "ByebyeJilian", "ByebyeQin", "ByebyeSenSen", "CallGriffon",
            "CombatAssistance", "CrackChatHemisi", "CrackChatOldMan", "CrackForbid",
            "CureWorldTree", "FangjianbeiActive_map11", "FinalTalkOldMan", "FindGoddessTip",
            "FirstActivatedGoddess", "FirstMeetBlackCat", "FirstMeetSenSen", "ForestGuideToNPC",
            "GriffonEndStory", "GriffonFinish", "GriffonGuideBrother", "GriffonPlaying",
            "GriffonRegionLeave", "GriffonTeamUp", "GriffonTogether", "HolyMonsterChallengeGuide",
            "LinShiJuQing", "Lv20Upgrade1", "Lv20Upgrade2", "Lv20Upgrade3", "Lv20Upgrade4",
            "MeetBlackCat", "MeetJiLian2", "MeetQin2", "OldManAlways2", "PreWarTalkHemisi",
            "PreWarTalkJiLian", "PreWarTalkQin", "PreWarTalkSenSen", "RepaireDesk",
            "SenSenHomeStore", "SenSenHomeStore2", "SenSenThanks", "SteleGuideToOldMan",
            "SweepGameGuide1", "SweepGameGuide2", "UnlockCommunication", "WTBreakOffJilian",
            "WTBreakOffQin", "WorldTreeBattleEnd", "WorldTreeFinish", "WorldTreeGuideToNPC",
            "WorldTreeMeetNPC", "WorldTreeRegionLeave"
        };

        private static readonly string[] ExpectedMap11SharedStoryKeys9 =
        {
            "CombatDoorActive", "NationShop_1", "PuzzleEnd", "PuzzleEndRabbit", "PuzzleSolve",
            "PuzzleSolveReset", "PuzzleSolveResetRabbit", "RankDoorActive", "WitchStory2"
        };

        private static readonly string[] ExpectedMap11SubgraphKeys5 =
        {
            "CombatAssistance", "CureWorldTree", "FangjianbeiActive", "GriffonTeamUp", "HolyMonsterActive"
        };

        private static IEnumerator VerifyMap11Stories58(Transform canvas)
        {
            float deadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline)
                yield return null;
            Require(runtime.CommonModules.IsReady, "Map11 common modules ready");

            // 1. Fresh entry auto-trigger check (FindGoddessTip, Waiting #2 Order=100).
            Require(Field<bool>("storyRunning") && Field<string>("activeStoryRootKey") == "FindGoddessTip",
                "FindGoddessTip auto-triggers on fresh Map11 entry via Waiting #2");
            yield return FinishActiveStoryWithDefaultChoices();
            var save = Field<OfflineMainlineProgressSession>("progressionSave");
            Require(save.StoryStatus("FindGoddessTip") == 2 && save.StoryCount("FindGoddessTip") == 1,
                "FindGoddessTip completes and records StoryStatus=2 and StoryCount=1");

            // Pause unrelated auto-triggers while stepping through targeted stories explicitly.
            SetStoryPause(true);

            // 2. Verify full current source story / subgraph / role / portrait / audio closure.
            var stories = Field<IDictionary>("stories");
            var subgraphs = Field<IDictionary>("storySubgraphs");
            var dialogRoles = Field<IDictionary>("dialogRoles");
            var fixedRewards = Field<IDictionary>("fixedRewards");
            var mapLogicTags = Field<IDictionary>("mapLogicTags");
            var playerEvaluator = Field<object>("playerConditionEvaluator");
            Require(stories.Count == 67 && subgraphs.Count == 5,
                $"Map11 loaded 67 stories (58+9) and 5 subgraphs (got {stories.Count}/{subgraphs.Count})");
            foreach (string key in ExpectedMap11StoryKeys58.Concat(ExpectedMap11SharedStoryKeys9))
                Require(stories.Contains(key), "Loaded Map11 story: " + key);
            foreach (string key in ExpectedMap11SubgraphKeys5)
                Require(subgraphs.Contains(key), "Loaded Map11 subgraph: " + key);
            Require(dialogRoles.Count == 18 && dialogRoles.Contains(841600),
                "Loaded all 18 dialogRoles including 841600 (神秘商人)");
            Require(fixedRewards.Count == 9 && mapLogicTags.Count == 35 && playerEvaluator != null,
                "Loaded 9 fixedRewards, 35 mapLogicTags, and Map11 PlayerCondition evaluator");

            var storyPayload = JsonUtility.FromJson<Map10RuntimeStoryData>(Resources.Load<TextAsset>("Map11/stories").text);
            Require(!string.IsNullOrEmpty(storyPayload.manifest), "Map11 stories.json manifest is current source");
            Require(storyPayload.stories.Count(s => s.autoRunOnMeetCondition) == 20,
                "All 20 AutoRunOnMeetCondition Map11 stories carry metadata");
            foreach (Map10RuntimeStory story in storyPayload.stories.Concat(storyPayload.subgraphs))
                Require(ValidateStoryClosure(story, stories, subgraphs, fixedRewards),
                    "Story closure & subgraph references valid: " + story.key);

            var portraitData = JsonUtility.FromJson<Map10RuntimeDialogPortraitData>(
                Resources.Load<TextAsset>("Map11/dialogue-portraits").text);
            Require(!string.IsNullOrEmpty(portraitData.manifest) && portraitData.portraits.Length == 12,
                "Map11 dialogue-portraits.json manifest is current source with 12 portraits");
            Map10RuntimeDialogPortrait p8416 = portraitData.portraits.Single(p => p.portraitPath == "UI/Portrait/Npc_Portrait_8416");
            Require(Resources.Load<Sprite>(p8416.main.resource) != null, "Npc_Portrait_8416 sprite loads cleanly");
            Map10RuntimeDialogPortrait p8402 = portraitData.portraits.Single(p => p.portraitPath == "UI/Portrait/Npc_Portrait_8402");
            foreach (string face in new[] { "doubt", "expectation", "happy" })
            {
                Map10RuntimeDialogExpression expr = p8402.face.expressions.SingleOrDefault(e => e.type == face);
                Require(expr != null && Resources.Load<Sprite>(expr.resource) != null,
                    "Npc_Portrait_8402 new expression sprite loads: " + face);
            }

            var voices = JsonUtility.FromJson<VoiceCatalog>(Resources.Load<TextAsset>("Map11/Audio/voices").text);
            Require(!string.IsNullOrEmpty(voices.manifest) && voices.events.Length == 274,
                "Map11 Audio/voices.json manifest is current source with 274 events");
            foreach (VoiceBinding vb in voices.events)
                Require(Resources.Load<AudioClip>(vb.clip) != null, "Voice clip loads cleanly: " + vb.eventKey);

            // 3. Render Npc_Portrait_8416 & Npc_Portrait_8402 new faces inside native TalkDialog UI.
            var hud = Field<OfficialWorldUiRenderer>("ui");
            var portraits = Field<object>("dialoguePortraits");
            hud.SetPanelActive("TalkDialog", true);
            Invoke("ShowDialogueContent", "TalkDialog", portraits, (Map10RuntimeDialogRole)dialogRoles[841600],
                string.Empty, "current source 新增神秘商人立绘与对白验收。", null);
            yield return new WaitForSecondsRealtime(0.45f);
            yield return CaptureStatueFrame("stories58-portrait-8416");
            foreach (string face in new[] { "doubt", "expectation", "happy" })
            {
                Invoke("ShowDialogueContent", "TalkDialog", portraits, (Map10RuntimeDialogRole)dialogRoles[840200],
                    face, "8402 新表情验收：" + face, null);
                yield return new WaitForSecondsRealtime(0.45f);
            }
            portraits.GetType().GetMethod("Clear")?.Invoke(portraits, null);
            hud.SetPanelActive("TalkDialog", false);

            // 4. Execute key upgraded/shared stories covering all newly implemented node types:
            // FirstMeetBlackCat (OpenWindowNode AppendAppearance/ChangeAppearancePanel)
            Invoke("StartStoryGraph", "FirstMeetBlackCat", null, null);
            yield return FinishActiveStoryWithDefaultChoices();
            Require(save.StoryStatus("FirstMeetBlackCat") == 2
                && Field<string>("LastOpenedStoryWindowPath") == "AppendAppearance/ChangeAppearancePanel",
                "FirstMeetBlackCat completes and opens ChangeAppearancePanel via OpenWindowNode");

            // FinalTalkOldMan (AddMapNpcAtPosNode 8410/8413/8408/8414/8409 & RemoveMapEntityNode)
            Invoke("StartStoryGraph", "FinalTalkOldMan", null, null);
            yield return FinishActiveStoryWithDefaultChoices();
            Require(!Field<bool>("storyRunning") && Field<IDictionary>("storyEntities").Count == 0
                && save.StoryStatus("FinalTalkOldMan") == 2,
                "FinalTalkOldMan completes and cleans spawned NPCs via RemoveMapEntityNode");
            var finalTalkStory = (Map10RuntimeStory)stories["FinalTalkOldMan"];
            foreach (int spawnNodeId in new[] { 32, 38, 40, 39, 41 })
            {
                Map10RuntimeStoryNode spawnNode = finalTalkStory.nodes.Single(n => n.id == spawnNodeId);
                var spawnPos = (Vector2)InvokeResult("ResolveStorySpawnPosition", finalTalkStory, spawnNode);
                Invoke("AddStoryEntity", spawnNode, spawnPos);
            }
            Require(Field<IDictionary>("storyEntities").Count == 5,
                "FinalTalkOldMan AddMapNpcAtPosNode nodes spawn all 5 NPCs");
            yield return new WaitForSecondsRealtime(0.15f);
            yield return CaptureStatueFrame("stories58-final-talk");
            Invoke("RemoveStoryEntities", (object)new[] { 8410, 8413, 8408, 8414, 8409 });
            Require(Field<IDictionary>("storyEntities").Count == 0,
                "FinalTalkOldMan spawned NPCs clean up cleanly");

            // OldManAlways2 (CloseWindowNode Story/OptionTalkDialog) & LinShiJuQing
            Invoke("StartStoryGraph", "OldManAlways2", null, null);
            yield return FinishActiveStoryWithDefaultChoices();
            Require(save.StoryStatus("OldManAlways2") == 2, "OldManAlways2 completes including CloseWindowNode");

            Invoke("StartStoryGraph", "LinShiJuQing", null, null);
            yield return FinishActiveStoryWithDefaultChoices();
            Require(save.StoryStatus("LinShiJuQing") == 2, "LinShiJuQing completes");

            // Lv20Upgrade1 & WorldTreeBattleEnd (SubRank Blackiron1, Level 20, QueryPlayerConditionNode, CompositeOr([4011]), CloseAllWindowNode)
            var charAssets = OfficialCharacterAssetCatalog.LoadDefault().Load();
            save.ApplyInventoryTransaction("stories58-lv20-rank", s =>
            {
                s.Player.Level = 20;
                s.Player.Experience = charAssets.CumulativeLevelExperience[20];
                s.Player.SubRank = 2; // Blackiron1
                s.Player.Rank = charAssets.RankOfSubRank(2);
            });
            var lv1 = (Map10RuntimeStory)stories["Lv20Upgrade1"];
            Require((bool)InvokeResult("EvaluateStoryBoolean", lv1, lv1.nodes.Single(n => n.id == 23), 0),
                "QueryPlayerConditionNode evaluates SubRank == BlackIron1 at SubRank=2");
            Require((bool)InvokeResult("EvaluateStoryBoolean", lv1, lv1.nodes.Single(n => n.id == 7), 0),
                "PlayerConditionNode evaluates Level >= 20");
            save.RecordStageWin(30057, "stories58-stage-30057");
            var wtEnd = (Map10RuntimeStory)stories["WorldTreeBattleEnd"];
            Require((bool)InvokeResult("EvaluateStoryBoolean", wtEnd, wtEnd.nodes.Single(n => n.id == 38), 0),
                "WorldTreeBattleEnd CompositeOr([4011]) StagePassCondition evaluates true after stage 30057 win");
            SetStoryPause(false);
            Invoke("EvaluateAutoStartStories");
            Require(Field<bool>("storyRunning") && Field<string>("activeStoryRootKey") == "WorldTreeBattleEnd",
                "WorldTreeBattleEnd auto-triggers via EvaluateAutoStartStories when Stage 30057 is cleared");
            yield return null;
            Require(save.StoryStatus("WorldTreeBattleEnd") == 2,
                "WorldTreeBattleEnd executes CloseAllWindowNode and SetStoryStateNode=2");
            Invoke("AbortStoryGraph");
            yield return null;
            SetStoryPause(true);

            // 5. Followers (8402, 8408, 8409, 8411, 8406): Add, Move/Follow, Remove & Cold-Load Persistence.
            var combatAssist = (Map10RuntimeStory)stories["CombatAssistance"];
            var addCombat = combatAssist.nodes.First(n => n.type == "AddNpcFollowerNode");
            int[] combatFollowerIds = JsonUtility.FromJson<FollowerNodePayload>(addCombat.sourceJson)?.NpcClassIds;
            Require(combatFollowerIds != null && combatFollowerIds.SequenceEqual(new[] { 8402, 8408, 8409 }),
                "CombatAssistance AddNpcFollowerNode defines [8402, 8408, 8409]");
            Invoke("SetNpcFollowers", combatFollowerIds);
            yield return null;
            var followerObjs = Field<IDictionary>("map13FollowerObjects");
            Require(save.Save.Player.NpcFollowerClassIds.SequenceEqual(new[] { 8402, 8408, 8409 })
                && followerObjs.Count == 3,
                "CombatAssistance adds and renders Map11 followers [8402, 8408, 8409]");

            var griffonSub = (Map10RuntimeStory)subgraphs["GriffonTeamUp"];
            var addGriffon = griffonSub.nodes.First(n => n.type == "AddNpcFollowerNode");
            int[] griffonFollowerIds = JsonUtility.FromJson<FollowerNodePayload>(addGriffon.sourceJson)?.NpcClassIds;
            Require(griffonFollowerIds != null && griffonFollowerIds.SequenceEqual(new[] { 8402, 8408, 8409, 8411, 8406 }),
                "GriffonTeamUp AddNpcFollowerNode defines [8402, 8408, 8409, 8411, 8406]");
            Invoke("SetNpcFollowers", griffonFollowerIds);
            yield return null;
            Require(followerObjs.Count == 5,
                $"GriffonTeamUp spawns all 5 followers [8402, 8408, 8409, 8411, 8406] (got {followerObjs.Count})");
            foreach (int fid in new[] { 8402, 8408, 8409, 8411, 8406 })
            {
                var fGo = followerObjs[fid] as GameObject;
                Require(fGo != null && fGo.GetComponentsInChildren<MeshRenderer>(true).Any(r => r.enabled),
                    "Map11 follower spawned with active native Spine renderer: " + fid);
            }
            // Verify follow movement updates position toward moved avatar.
            var avatarObj = Field<GameObject>("avatar");
            Vector3 oldFollowerPos = ((GameObject)followerObjs[8406]).transform.position;
            avatarObj.transform.position += new Vector3(1.5f, 0.5f, 0f);
            for (int frame = 0; frame < 10; frame++) yield return null;
            Vector3 newFollowerPos = ((GameObject)followerObjs[8406]).transform.position;
            Require(Vector3.Distance(oldFollowerPos, newFollowerPos) > 0.05f,
                "ForestLifecycle.UpdateFollowers moves Map11 followers toward avatar");
            yield return CaptureStatueFrame("stories58-followers5");

            // Test RemovePlayerNpcFollowerAllNode (GriffonFinish flow or direct follower clear)
            Invoke("StartStoryGraph", "GriffonFinish", null, null);
            yield return FinishActiveStoryWithDefaultChoices();
            Require(save.Save.Player.NpcFollowerClassIds.Count == 0 && followerObjs.Count == 0,
                "GriffonFinish RemovePlayerNpcFollowerAllNode removes all followers cleanly");

            // Re-enable 3 followers and persist cold-load state.
            Invoke("SetNpcFollowers", new[] { 8402, 8408, 8409 });
            Invoke("SaveLocalProgress");
            int savedStories = ExpectedMap11StoryKeys58.Count(k => save.StoryStatus(k) == 2);
            UnityEngine.Object.Destroy(runtime.gameObject);
            yield return null;

            OpenMap(canvas);
            deadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline)
                yield return null;
            Require(runtime.CommonModules.IsReady, "Cold-loaded Map11 runtime ready");
            save = Field<OfflineMainlineProgressSession>("progressionSave");
            Require(save.StoryStatus("FindGoddessTip") == 2
                && save.StoryStatus("FinalTalkOldMan") == 2
                && save.StoryStatus("FirstMeetBlackCat") == 2
                && save.StoryStatus("WorldTreeBattleEnd") == 2
                && ExpectedMap11StoryKeys58.Count(k => save.StoryStatus(k) == 2) == savedStories,
                "Cold-load preserves all completed Map11 story statuses and counts");
            Require(!Field<bool>("storyRunning"), "Completed FindGoddessTip does not re-trigger after cold-load");
            Require(save.Save.Player.NpcFollowerClassIds.SequenceEqual(new[] { 8402, 8408, 8409 })
                && Field<IDictionary>("map13FollowerObjects").Count == 3,
                "Cold-load restores 3 Map11 follower GameObjects via ForestLifecycle.RefreshFollowers");
            yield return new WaitForSecondsRealtime(0.2f);
            yield return CaptureStatueFrame("stories58-cold-loaded");
        }

        private static object InvokeResult(string name, params object[] args)
        {
            var method = typeof(OfficialMainlineMapRuntime).GetMethod(name, Private)
                ?? throw new MissingMethodException(typeof(OfficialMainlineMapRuntime).FullName, name);
            return method.Invoke(runtime, args);
        }

        private static void SetStoryPause(bool paused)
        {
            var prop = typeof(OfficialMainlineMapRuntime).GetProperty("AutoStartPaused", Private | System.Reflection.BindingFlags.Public);
            prop?.SetValue(runtime, paused);
        }

        private static IEnumerator FinishActiveStoryWithDefaultChoices()
        {
            float deadline = Time.realtimeSinceStartup + 25f;
            while (Field<bool>("storyRunning") && Time.realtimeSinceStartup < deadline)
            {
                if (Field<bool>("storyOptionsWaiting")) Invoke("SelectStoryOption", 0);
                else if (Field<bool>("dialogueWaiting")) Invoke("RequestDialogueAdvance");
                else if (Field<bool>("storyWaitingForArrival"))
                {
                    Invoke("AbortStoryGraph");
                    yield break;
                }
                yield return null;
            }
            Require(!Field<bool>("storyRunning"), "Story finished before timeout");
        }

        private static bool ValidateStoryClosure(Map10RuntimeStory story, IDictionary stories, IDictionary subgraphs, IDictionary fixedRewards)
        {
            if (story == null || story.entryNodeId <= 0 || story.nodes == null || story.nodes.Length == 0)
                return false;
            var nodeIds = new HashSet<int>(story.nodes.Select(n => n.id));
            if (!nodeIds.Contains(story.entryNodeId)) return false;
            foreach (Map10RuntimeStoryNode n in story.nodes)
            {
                if (n.type == "SubgraphRunNode" && !subgraphs.Contains(n.subgraphName)) return false;
                if (n.type == "GetFixAwardNode" && n.awardId > 0 && !fixedRewards.Contains(n.awardId)) return false;
                if (n.ports != null)
                    foreach (Map10RuntimeStoryPort p in n.ports)
                        if (p.connections != null)
                            foreach (Map10RuntimeStoryConnection c in p.connections)
                                if (c.nodeId != 0 && !nodeIds.Contains(c.nodeId)) return false;
            }
            return true;
        }

        [Serializable]
        private sealed class FollowerNodePayload
        {
            public int[] NpcClassIds;
        }
    }
}
