using System;
using System.Collections;
using System.IO;
using System.Linq;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class IslandMonsterStoryInteractions
        {
            public string manifest;
            public IslandMonsterStoryEntry[] entries;
            public Map13RuntimePlayerCondition[] playerConditions;
        }
        [Serializable] private sealed class IslandMonsterStoryEntry
        {
            public string modelPath;
            public string[] operations;
        }
        private IslandMonsterStoryInteractions islandMonsterStoryInteractions;

        private IslandMonsterStoryInteractions LoadIslandMonsterStoryInteractions()
        {
            if (islandMonsterStoryInteractions != null) return islandMonsterStoryInteractions;
            var asset = Resources.Load<TextAsset>("Map10/monster-story-interactions");
            var data = asset ? JsonUtility.FromJson<IslandMonsterStoryInteractions>(asset.text) : null;
            if (string.IsNullOrEmpty(data?.manifest) || data.entries == null || data.playerConditions == null)
                throw new InvalidDataException("Current island monster story operations are missing.");
            return islandMonsterStoryInteractions = data;
        }

        private bool TryRunIslandMonsterStoryOperation(Map10RuntimeEntity entity)
        {
            var entry = LoadIslandMonsterStoryInteractions().entries.SingleOrDefault(row => row.modelPath == entity.ModelPath);
            if (entry == null || entity.State < 0 || entity.State >= entry.operations.Length) return false;
            return RunIslandMonsterStoryOperation(JObject.Parse(entry.operations[entity.State]), entity);
        }

        private bool RunIslandMonsterStoryOperation(JToken operation, Map10RuntimeEntity entity)
        {
            if (operation == null || operation.Type == JTokenType.Null) return false;
            var data = operation["data"];
            switch ((string)operation["type"])
            {
                case "ECWorldStageInteractionOperationCondition":
                    int[] ids = data["mConditionIds"].Values<int>().ToArray();
                    if (ids.Length == 0) return false;
                    bool met = (int)data["mNeedAllMeet"] != 0
                        ? ids.All(id => playerConditionEvaluator.EvaluateConditionId(id))
                        : ids.Any(id => playerConditionEvaluator.EvaluateConditionId(id));
                    return RunIslandMonsterStoryOperation(data[met ? "mMeetConditionOper" : "mNoMeetConditionOper"]["InteractionOperation"], entity);
                case "ECWorldStageInteractionOperationOnlyStory":
                    JToken after = data["StoryEndOperation"]["InteractionOperation"];
                    return TryPlayEntityTalk(entity, (int)data["mNpcTalkScenario"],
                        () => RunIslandMonsterStoryOperation(after, entity), offerStage: false);
                case "ECWorldStageInteractionOperationClick":
                    StartEntityStage(entity, null);
                    return true;
                default:
                    throw new InvalidDataException("Unsupported current island monster operation: " + operation["type"]);
            }
        }

        private IEnumerator ContinueStoryAfterLogicalStage(Map10RuntimeEntity entity, int nextNodeId)
        {
            Action<int> resume = storyResume;
            bool completed = false;
            _ = StoryUi;
            storyMasks.Manager.SetInvisibleMask(true);
            try
            {
                StartEntityStage(entity, () => completed = true);
                float deadline = Time.time + 10f;
                while (!completed && Time.time < deadline) yield return null;
            }
            finally { storyMasks.Manager.SetInvisibleMask(false); }
            if (storyRunning) resume(nextNodeId);
        }
    }
}
