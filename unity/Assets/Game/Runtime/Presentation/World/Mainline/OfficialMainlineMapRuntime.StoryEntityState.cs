using System;
using System.Linq;
using UnityEngine;

namespace Zjcs.Presentation.World
{
    public sealed partial class OfficialMainlineMapRuntime
    {
        [Serializable] private sealed class StoryEntityStateConditionFields
        {
            public int LoEntityId = -1;
            public string Tag = "";
            public int State = -1;
        }

        private bool IsStoryEntityInState(Map10RuntimeStoryNode node)
        {
            var fields = JsonUtility.FromJson<StoryEntityStateConditionFields>(node.sourceJson);
            // GetTargetLoEntityInfo returns map 0 for a legacy ID or invalid tag.
            // It does not fall back to that ID in the currently mounted map.
            var tag = string.IsNullOrEmpty(fields.Tag) ? null
                : mapLogicTags.Values.FirstOrDefault(value => value.Tag == fields.Tag);
            if (session == null || tag == null || tag.MapClass != mapClassId
                || !mapEntities.TryGetValue(tag.LogicId, out Map10RuntimeEntity entity)) return false;
            var saved = localSave.mapLogicStates.FirstOrDefault(value => value != null && value.Tag == tag.Tag);
            int state = progressionSave.Save.World.CompletedEntityTags.Contains(tag.Tag)
                ? -1 : saved?.State ?? entity.State;
            return state == fields.State;
        }
    }
}
