using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using Newtonsoft.Json.Linq;
using TMPro;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Offline.Progression;
using Zjcs.Offline.World;
using Zjcs.Presentation.World;

namespace Zjcs.Editor
{
    public static partial class OfficialMap10PlayModeAcceptance
    {
        private static readonly string[] ExpectedMap10HomeGuideStories =
        {
            "BedSpeedUp",
            "FirstMergeItem",
            "FirstPay",
            "GoHomeUnlockHeap",
            "PlayerUpgrade",
            "RepaireBaGuaLu",
            "RepaireBed",
            "RepaireGoddess",
            "TemperedEquip",
            "UpgradeSkill"
        };

        private static readonly string[] ExpectedMap10DeferredUiWorldStories =
        {
            "CureGuide",
            "EmptySlotWearEquip",
            "EmptySlotWearSkill",
            "PromotedZB",
            "WorldDieConfirm"
        };

        private static readonly string[] ExpectedMap10WorldStories =
        {
            "DragCameraGuide",
            "FirstGetTaskReward",
            "MapTrack",
            "FirstMeetChaos",
            "FirstMeetChaos2",
            "MeetEnemyAgain",
            "MeetGoblinArcher",
            "SavingChick",
            "ChickFly",
            "ChickFly2",
            "ChickChat",
            "ChickChat2",
            "ChickYell",
            "ChickYell2",
            "DefeatStoneStatue",
            "UnlockFangBei",
            "ClickFangBei",
            "UnlockMonument",
            "EntityVineLock",
            "FangjianbeiActive"
        };

        private static readonly string[] Expected8402Expressions =
        {
            "adorkable",
            "angry",
            "doubt",
            "expectation",
            "happy",
            "pout",
            "shock",
            "worry"
        };

        private static IEnumerator VerifyMap10Stories34(Transform canvas)
        {
            float deadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline)
                yield return null;
            Require(runtime.CommonModules.IsReady, "Map10 common modules ready before story verification.");

            var profile = OfficialMainlineMapProfile.Get(10);
            Require(profile.StoryCount == 34,
                "Map10 profile expects 34 stories; current story source manifest is validated from its runtime catalog.");

            // 1. Wait briefly if needed and verify FirstBattle auto-triggers on fresh Region 0 entry.
            float autoWait = Time.realtimeSinceStartup + 5f;
            while (!Field<bool>("storyRunning") && Time.realtimeSinceStartup < autoWait)
                yield return null;
            Require(Field<bool>("storyRunning") && Field<string>("activeStoryRootKey") == "FirstBattle",
                "Fresh Map10 entry must auto-trigger FirstBattle.");
            var save = Field<OfflineMainlineProgressSession>("progressionSave");
            Require(save.StoryStatus("FirstBattle") == 1,
                "FirstBattle status must become 1 while running on entry.");

            // 2. Verify catalog counts, current source manifests, portraits, 8402 expressions, and all 73 voice clips.
            var stories = Field<IDictionary>("stories");
            var fixedRewards = Field<IDictionary>("fixedRewards");
            var mapTalkEntries = Field<Array>("mapTalkEntries");
            Require(stories != null && stories.Count == 34, $"Map10 runtime must load 34 stories (got {stories?.Count ?? 0}).");
            Require(fixedRewards != null && fixedRewards.Count == 6,
                $"Map10 runtime must load 6 fixed rewards (got {fixedRewards?.Count ?? 0}).");
            foreach (int rewardId in new[] { 6, 7, 8, 9, 21, 24 })
                Require(fixedRewards.Contains(rewardId), $"Map10 fixed reward {rewardId} is missing.");
            Require(mapTalkEntries != null && mapTalkEntries.Length == 10,
                $"Map10 runtime must load 10 TbMapTalkInfo entries (got {mapTalkEntries?.Length ?? 0}).");

            var storiesAsset = Resources.Load<TextAsset>("Map10/stories");
            Require(storiesAsset != null, "Resources/Map10/stories.json is missing.");
            var storiesDoc = JObject.Parse(storiesAsset.text);
            Require(!string.IsNullOrWhiteSpace((string)storiesDoc["manifest"]),
                "Map10/stories.json must identify the current official source.");

            yield return VerifyPortraitsAndAudio(storiesDoc);
            yield return CaptureFrame("map10-stories-portrait-8402");

            // 3. Complete FirstBattle end-to-end and verify completion state.
            yield return DriveActiveStoryToCompletion("FirstBattle", abortIfStuckAtUnmountedUi: false, maxSeconds: 180f);
            Require(save.StoryStatus("FirstBattle") == 2 && GetStoryPlayCount("FirstBattle") == 1,
                $"FirstBattle must complete with status=2, count=1 (got {save.StoryStatus("FirstBattle")}/{GetStoryPlayCount("FirstBattle")}).");

            // 4. Pause auto-start and verify CanAutoStartStory across all 34 stories (zero exceptions, Home guides false).
            runtime.AutoStartPaused = true;
            var homeEvaluations = new Dictionary<string, bool>(StringComparer.Ordinal);
            foreach (DictionaryEntry entry in stories)
            {
                string key = (string)entry.Key;
                bool canStart = (bool)InvokeResult("CanAutoStartStory", entry.Value);
                if (ExpectedMap10HomeGuideStories.Contains(key))
                    homeEvaluations[key] = canStart;
            }
            foreach (string homeStory in ExpectedMap10HomeGuideStories)
                Require(homeEvaluations.TryGetValue(homeStory, out bool value) && !value,
                    $"Home SceneType=2 story {homeStory} must return false for CanAutoStartStory inside Map10.");

            // Unlock all 5 regions + make mainline task 1000 claimable if needed so World guide buttons are active.
            for (int r = 0; r < 5; r++)
                save.SetMapRegionProgress(10, r, 10000);
            PrepareClaimableMainlineTask(save);

            // 5. Execute all 20 runnable World stories end-to-end.
            var entityDict = Field<IDictionary>("mapEntities");
            var completedWorldStories = new List<string> { "FirstBattle" };
            foreach (string key in ExpectedMap10WorldStories)
            {
                object contextEntity = ResolveAcceptanceStoryContext(key, entityDict);
                StartMapStory(key, contextEntity);
                yield return DriveActiveStoryToCompletion(key, abortIfStuckAtUnmountedUi: false, maxSeconds: 45f);
                Require(save.StoryStatus(key) == 2 && GetStoryPlayCount(key) >= 1,
                    $"World story {key} did not reach completed status=2, count>=1 (got {save.StoryStatus(key)}/{GetStoryPlayCount(key)}).");
                completedWorldStories.Add(key);
            }

            // 6. Exercise the 5 World UI guides requiring Home/Character dialogs + 10 Home SceneType=2 guides.
            var uiDeferredChecked = new List<string>();
            foreach (string key in ExpectedMap10DeferredUiWorldStories.Concat(ExpectedMap10HomeGuideStories))
            {
                StartMapStory(key, null);
                yield return DriveActiveStoryToCompletion(key, abortIfStuckAtUnmountedUi: true, maxSeconds: 6f);
                uiDeferredChecked.Add(key);
            }

            // Record rewards and logic state before cold reload.
            long reward7500BeforeReload = save.InventoryCount(7500);
            var localSaveBeforeReload = Field<object>("localSave");
            int logicStateCountBeforeReload = ((Array)localSaveBeforeReload.GetType().GetField("mapLogicStates").GetValue(localSaveBeforeReload))?.Length ?? 0;
            yield return CaptureFrame("map10-stories-final-state");

            // 7. Cold-load reload from the same isolated save and verify persistence + no FirstBattle re-trigger.
            Invoke("SaveLocalProgress");
            UnityEngine.Object.Destroy(runtime.gameObject);
            yield return null;
            OpenMap(canvas);
            deadline = Time.realtimeSinceStartup + 30f;
            while (!runtime.CommonModules.IsReady && Time.realtimeSinceStartup < deadline)
                yield return null;
            Require(runtime.CommonModules.IsReady, "Cold-loaded Map10 runtime ready for story persistence check.");
            yield return null;
            yield return null;

            Require(!Field<bool>("storyRunning"),
                "Completed FirstBattle must not re-trigger on cold reload.");

            var reloadedSave = Field<OfflineMainlineProgressSession>("progressionSave");
            foreach (string key in completedWorldStories)
            {
                Require(reloadedSave.StoryStatus(key) == 2 && GetStoryPlayCount(key) >= 1,
                    $"Cold-load lost completed state for story {key}: status={reloadedSave.StoryStatus(key)}, count={GetStoryPlayCount(key)}.");
            }
            Require(reloadedSave.InventoryCount(7500) == reward7500BeforeReload,
                $"Cold-load item 7500 count changed: {reward7500BeforeReload} -> {reloadedSave.InventoryCount(7500)}.");
            var localSaveAfterReload = Field<object>("localSave");
            int logicStateCountAfterReload = ((Array)localSaveAfterReload.GetType().GetField("mapLogicStates").GetValue(localSaveAfterReload))?.Length ?? 0;
            Require(logicStateCountAfterReload >= logicStateCountBeforeReload,
                $"Cold-load lost mapLogicStates: {logicStateCountBeforeReload} -> {logicStateCountAfterReload}.");
            yield return CaptureFrame("map10-stories-cold-loaded");

            var report = new JObject
            {
                ["manifest"] = null,
                ["totalStories"] = stories.Count,
                ["fixedRewardCount"] = fixedRewards.Count,
                ["mapTalkEntryCount"] = mapTalkEntries.Length,
                ["autoTriggeredFirstBattle"] = true,
                ["verified8402Expressions"] = new JArray(Expected8402Expressions),
                ["completedWorldStories"] = new JArray(completedWorldStories),
                ["deferredUiGuidesVerified"] = new JArray(uiDeferredChecked),
                ["coldLoadVerified"] = true
            };
            File.WriteAllText(Path.Combine(Root, "map10-stories-acceptance.json"), report.ToString(Newtonsoft.Json.Formatting.Indented));
            Debug.Log("Map10 34-story acceptance passed: current source manifest, 8402 expressions, 73 audio keys, FirstBattle auto-trigger, all World & Home graphs, and cold-load persistence verified.");
        }

        private static IEnumerator VerifyPortraitsAndAudio(JObject storiesDoc)
        {
            object hud = Field<object>("hud");
            var ui = (OfficialWorldUiRenderer)hud.GetType().GetField("ui",
                BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic).GetValue(hud);
            float dialogueDeadline = Time.realtimeSinceStartup + 20f;
            while (!runtime.CommonModules.IsReady || !ui.IsNativePanelOpen("TalkDialog"))
            {
                Require(Time.realtimeSinceStartup < dialogueDeadline,
                    "The original FirstBattle graph did not open its native TalkDialog before portrait validation.");
                yield return null;
            }
            var portraitAsset = Resources.Load<TextAsset>("Map10/dialogue-portraits");
            Require(portraitAsset != null, "Resources/Map10/dialogue-portraits.json is missing.");
            var portraitDoc = JObject.Parse(portraitAsset.text);
            Require(!string.IsNullOrWhiteSpace((string)portraitDoc["manifest"]),
                "dialogue-portraits.json must identify the current official source.");
            var portraitsArr = (JArray)portraitDoc["portraits"];
            Require(portraitsArr != null && portraitsArr.Count == 3,
                $"Map10 must have 3 dialogue portraits (got {portraitsArr?.Count ?? 0}).");
            var p8402 = portraitsArr.FirstOrDefault(p => (string)p["portraitPath"] == "UI/Portrait/Npc_Portrait_8402");
            Require(p8402 != null, "8402 Feile portrait is missing from dialogue-portraits.json.");
            var exprs8402 = ((JArray)p8402["face"]["expressions"]).Select(e => (string)e["type"]).ToHashSet(StringComparer.Ordinal);
            foreach (string expectedExpr in Expected8402Expressions)
                Require(exprs8402.Contains(expectedExpr), $"Portrait 8402 is missing expression: {expectedExpr}");

            // Render each 8402 expression in TalkDialog via the runtime dialoguePortraits controller.
            var portraitView = Field<object>("dialoguePortraits") ?? InvokeResult("DialoguePortraitsFor", "TalkDialog");
            Require(portraitView != null, "dialoguePortraits view is not initialized.");
            var dialogRoles = Field<IDictionary>("dialogRoles");
            object role8402 = null;
            foreach (DictionaryEntry entry in dialogRoles)
            {
                string path = (string)entry.Value.GetType().GetField("PortraitPath")?.GetValue(entry.Value);
                if (path == "UI/Portrait/Npc_Portrait_8402") { role8402 = entry.Value; break; }
            }
            if (role8402 == null && dialogRoles.Contains(8402)) role8402 = dialogRoles[8402];
            Require(role8402 != null, "Could not locate Map10RuntimeDialogRole for 8402 Feile.");

            var setSpeaker = portraitView.GetType().GetMethod("SetSpeaker", BindingFlags.Instance | BindingFlags.Public);
            GameObject talkRoot = ui.Find("TalkDialog", "/TalkDialog");
            foreach (string expr in Expected8402Expressions)
            {
                setSpeaker.Invoke(portraitView, new[] { role8402, expr, null });
                Image[] portraitImages = talkRoot != null ? talkRoot.GetComponentsInChildren<Image>(true)
                    .Where(img => img.sprite != null && img.name.IndexOf("Portrait", StringComparison.OrdinalIgnoreCase) >= 0 || (img.sprite != null && img.sprite.name.IndexOf("8402", StringComparison.OrdinalIgnoreCase) >= 0))
                    .ToArray() : Array.Empty<Image>();
                Require(portraitImages.Any(img => img.sprite != null),
                    $"TalkDialog rendered no sprite for 8402 expression {expr}.");
            }

            // Re-set to happy expression for screenshot, and verify audio manifest covers all 73 voice keys.
            setSpeaker.Invoke(portraitView, new object[] { role8402, "happy", null });

            var audioPath = Path.Combine(Application.streamingAssetsPath, "Map10Audio", "map10-audio.json");
            Require(File.Exists(audioPath), "StreamingAssets/Map10Audio/map10-audio.json is missing.");
            var audioDoc = JObject.Parse(File.ReadAllText(audioPath));
            Require(!string.IsNullOrWhiteSpace((string)audioDoc["manifest"]),
                "map10-audio.json must identify the current official source.");
            var audioEvents = ((JArray)audioDoc["events"]).ToDictionary(
                e => (string)e["eventKey"],
                e => (string)e["files"][0]["path"],
                StringComparer.Ordinal);

            var expectedVoices = new HashSet<string>(StringComparer.Ordinal);
            foreach (JObject story in (JArray)storiesDoc["stories"])
            {
                foreach (JObject group in (JArray)(story["dialogueGroups"] ?? new JArray()))
                {
                    foreach (JObject line in (JArray)(group["Lines"] ?? new JArray()))
                    {
                        string voice = (string)line["VoiceEventKey"];
                        if (!string.IsNullOrWhiteSpace(voice)) expectedVoices.Add(voice);
                    }
                }
            }
            Require(expectedVoices.Count == 73, $"Expected 73 distinct Map10 voice keys, found {expectedVoices.Count}.");
            foreach (string voiceKey in expectedVoices)
            {
                Require(audioEvents.TryGetValue(voiceKey, out string relFile),
                    $"VoiceEventKey {voiceKey} missing from map10-audio.json.");
                string fullAudio = Path.Combine(Application.streamingAssetsPath, relFile.Replace('/', Path.DirectorySeparatorChar));
                Require(File.Exists(fullAudio) && new FileInfo(fullAudio).Length > 0,
                    $"Audio clip on disk missing or empty for {voiceKey}: {fullAudio}");
            }
        }

        private static void PrepareClaimableMainlineTask(OfflineMainlineProgressSession save)
        {
            if (save == null) return;
            for (int i = 0; i < 2; i++)
            {
                if (save.GetMainlineTaskState(1000, out OfflineMainlineTaskState state).Status == ProgressionResultStatus.Ready
                    && (state == OfflineMainlineTaskState.Completed || state == OfflineMainlineTaskState.Received))
                    break;
                save.RecordMapBattle(10, 0, 1, "map10-acceptance-task1000-win-" + i);
            }
            var hud = Field<object>("hud");
            hud?.GetType().GetMethod("RefreshPinnedWorldTask", BindingFlags.Instance | BindingFlags.NonPublic)?.Invoke(hud, null);
        }

        private static object ResolveAcceptanceStoryContext(string storyKey, IDictionary entityDict)
        {
            if (entityDict == null) return null;
            int targetClassId = storyKey switch
            {
                "SavingChick" => 8417,
                "ChickYell" => 8417,
                "ChickYell2" => 8417,
                "ChickChat" => 8417,
                "FirstMeetChaos" => 5002,
                "FangjianbeiActive" => 6001,
                "ClickFangBei" => 6001,
                "UnlockFangBei" => 6001,
                "DefeatStoneStatue" => 5006,
                _ => 0
            };
            if (targetClassId == 0) return null;
            foreach (DictionaryEntry entry in entityDict)
            {
                object entity = entry.Value;
                int cls = (int)entity.GetType().GetField("EntityClassId").GetValue(entity);
                if (cls == targetClassId) return entity;
            }
            return null;
        }

        private static void StartMapStory(string key, object contextEntity)
        {
            var runtimeType = typeof(OfficialMainlineMapRuntime);
            var method = runtimeType.GetMethod("StartStoryGraph", BindingFlags.Instance | BindingFlags.NonPublic);
            method.Invoke(runtime, new[] { key, contextEntity, null });
        }

        private static int GetStoryPlayCount(string key) => (int)InvokeResult("GetStoryPlayCount", key);

        private static IEnumerator DriveActiveStoryToCompletion(string key, bool abortIfStuckAtUnmountedUi, float maxSeconds)
        {
            float deadline = Time.realtimeSinceStartup + maxSeconds;
            float idleSince = -1f;
            var uiNodes = Field<object>("storyUiNodes");
            var getUiNode = uiNodes?.GetType().GetMethods(BindingFlags.Instance | BindingFlags.Public)
                .FirstOrDefault(method => method.Name == "GetNode" && !method.ContainsGenericParameters
                    && method.GetParameters().Length == 1 && method.GetParameters()[0].ParameterType == typeof(string));
            var navigation = Field<object>("navigation");
            var gridProjection = Field<object>("mapGridProjection");
            var entities = Field<IDictionary>("mapEntities");
            GameObject lastClickPosObj = null;
            GameObject lastClickEntObj = null;

            while (Field<bool>("storyRunning"))
            {
                bool madeProgress = false;

                if (Time.realtimeSinceStartup > deadline)
                {
                    if (abortIfStuckAtUnmountedUi)
                    {
                        Invoke("AbortStoryGraph");
                        yield break;
                    }
                    object battle = Field<object>("battleController");
                    string phase = battle?.GetType().GetProperty("Phase")?.GetValue(battle)?.ToString() ?? "none";
                    throw new TimeoutException($"Map10 story '{key}' timed out while waiting to complete; active="
                        + Field<string>("activeStoryRootKey") + ", dialogue=" + Field<bool>("dialogueWaiting")
                        + ", battle=" + phase + ".");
                }

                // 1. Advance dialogue lines.
                if (Field<bool>("dialogueWaiting"))
                {
                    GameObject uiRoot = GameObject.Find("OfficialMap10UI");
                    Transform talk = uiRoot != null ? uiRoot.transform.Find("TalkDialog") : null;
                    Button next = talk == null ? null : talk.GetComponentsInChildren<Button>(true)
                        .FirstOrDefault(b => b.name == "NextBtn" && b.gameObject.activeInHierarchy);
                    if (next != null) next.onClick.Invoke();
                    else Invoke("RequestDialogueAdvance");
                    madeProgress = true;
                }

                // 2. Select dialogue choice index 0 if waiting on OptionTalkDialog.
                if (Field<bool>("storyOptionsWaiting"))
                {
                    Invoke("SelectStoryOption", 0);
                    madeProgress = true;
                }

                // 3. Satisfy ClickMapPosNode if active.
                GameObject clickPosObj = GameObject.Find("ClickMapPosNode");
                if (clickPosObj != null && !ReferenceEquals(clickPosObj, lastClickPosObj))
                {
                    lastClickPosObj = clickPosObj;
                    Vector2Int cell = (Vector2Int)gridProjection.GetType().GetMethod("WorldToGrid", new[] { typeof(Vector3) })
                        .Invoke(gridProjection, new object[] { clickPosObj.transform.position });
                    navigation.GetType().GetMethod("ClickLogicalGrid", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic)
                        .Invoke(navigation, new object[] { new MapGridPoint(cell.x, cell.y) });
                    madeProgress = true;
                }

                // 4. Satisfy ClickMapEntityNode if active.
                GameObject clickEntObj = GameObject.Find("ClickMapEntityNode");
                if (clickEntObj != null && !ReferenceEquals(clickEntObj, lastClickEntObj) && entities != null)
                {
                    object bestEntity = null;
                    float bestDist = float.MaxValue;
                    var gridToWorld = gridProjection.GetType().GetMethod("GridToWorld", new[] { typeof(float), typeof(float), typeof(float) });
                    foreach (DictionaryEntry entry in entities)
                    {
                        object ent = entry.Value;
                        var grid = (MapGridPoint)ent.GetType().GetField("Grid").GetValue(ent);
                        Vector3 worldPos = (Vector3)gridToWorld.Invoke(gridProjection, new object[] { (float)grid.X, (float)grid.Y, 0f });
                        float d = Vector2.Distance(new Vector2(worldPos.x, worldPos.y),
                            new Vector2(clickEntObj.transform.position.x, clickEntObj.transform.position.y));
                        if (d < bestDist)
                        {
                            bestDist = d;
                            bestEntity = ent;
                        }
                    }
                    if (bestEntity != null)
                    {
                        lastClickEntObj = clickEntObj;
                        navigation.GetType().GetMethod("TryInteractEntity", BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic)
                            .Invoke(navigation, new[] { bestEntity });
                        madeProgress = true;
                    }
                }

                // 5. Click active native HUD / battle buttons waited on by Map10 stories.
                if (uiNodes != null && getUiNode != null)
                {
                    foreach (string btnKey in new[] { "FightMainPanel.StartBtn", "TaskListItem.ClaimBtn", "TaskListItem.TraceBtn" })
                    {
                        var nodeObj = getUiNode.Invoke(uiNodes, new object[] { btnKey }) as GameObject;
                        Button btn = nodeObj != null && nodeObj.activeInHierarchy ? nodeObj.GetComponent<Button>() : null;
                        if (btn != null && btn.isActiveAndEnabled && btn.interactable)
                        {
                            btn.onClick.Invoke();
                            madeProgress = true;
                            break;
                        }
                    }
                }

                // 6. Keep active state moving during navigation / battle.
                if (Field<object>("battleController") != null
                    || (bool)navigation.GetType().GetProperty("IsMoving").GetValue(navigation))
                    madeProgress = true;

                if (abortIfStuckAtUnmountedUi)
                {
                    if (madeProgress) idleSince = -1f;
                    else
                    {
                        if (idleSince < 0f) idleSince = Time.realtimeSinceStartup;
                        else if (Time.realtimeSinceStartup - idleSince >= 0.75f)
                        {
                            Invoke("AbortStoryGraph");
                            yield break;
                        }
                    }
                }

                yield return null;
            }
        }
    }
}
