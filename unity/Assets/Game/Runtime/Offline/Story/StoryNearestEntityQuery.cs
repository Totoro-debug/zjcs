using System;
using System.Collections.Generic;

namespace Zjcs.Offline.Story
{
    public static class StoryNearestEntityQuery
    {
        // GetNearestEntityNode.GetValue. Preserve enumeration order and its
        // float distance accumulator; region status is not a filter in this node.
        public static T Find<T>(IEnumerable<T> entities, Func<T, int?> distance, Func<T, bool> matches)
            where T : class
        {
            T nearest = null;
            float best = float.MaxValue;
            foreach (T entity in entities)
            {
                int? candidate = distance(entity);
                if (!candidate.HasValue || (float)candidate.Value >= best) continue;
                if (!matches(entity)) continue;
                best = candidate.Value;
                nearest = entity;
            }
            return nearest;
        }
    }
}
