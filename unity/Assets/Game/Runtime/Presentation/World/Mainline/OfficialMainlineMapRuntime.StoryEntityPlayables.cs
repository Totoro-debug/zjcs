using System;
using Newtonsoft.Json.Linq;
using UnityEngine;
using Zjcs.Official.EntityViews;
using Zjcs.Official.EntityViewPlayables;
using Zjcs.Official.EntityWorldStages;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        // EntityPlayableSupporterViewNode.DoRun / ExecuteOption, current source.
        // List order and repeated references are observable: Refresh stops the
        // current state playable before starting its loop again.
        private void RunStoryEntityPlayableSupporter(Map10RuntimeStory graph, Map10RuntimeStoryNode node)
        {
            var fields = JObject.Parse(node.sourceJson);
            var sources = fields["SourceEntitys"] as JArray;
            if (sources == null) return;
            int operation = (int?)fields["PlayableSupporterOptType"] ?? 0;
            for (int i = 0; i < sources.Count; i++)
            {
                int source = StoryNext(node, "SourceEntitys " + i);
                if (source == 0) continue;
                var entity = ResolveStoryEntityReference(graph, FindStoryNode(graph, source));
                GameObject actor = entity.PlacementId == StoryPlayerPlacementId
                    ? avatar : entityView.FindEntityObject(entity.PlacementId);
                if (!actor) continue;
                var driver = actor.GetComponentInChildren<ECViewDriver>();
                var supporter = driver ? driver.GetView<ECPlayableSupporterView>() : null;
                if (supporter == null)
                {
                    Debug.LogError("Official story entity has no playable supporter: " + graph.key + ":" + source, this);
                    continue;
                }
                ApplyStoryEntityPlayableOperation(supporter, operation);
            }
        }

        internal static void ApplyStoryEntityPlayableOperation(ECPlayableSupporterView supporter, int operation)
        {
            if (supporter == null) return;
            switch (operation)
            {
                case 0:
                    supporter.StartPlayableHandler<ECPlayableWorldStageHandler>();
                    break;
                case 1:
                    supporter.StopPlayableHandler<ECPlayableWorldStageHandler>();
                    break;
                case 2:
                    supporter.StopPlayableHandler<ECPlayableWorldStageHandler>();
                    supporter.StartPlayableHandler<ECPlayableWorldStageHandler>();
                    break;
            }
        }
    }
}
