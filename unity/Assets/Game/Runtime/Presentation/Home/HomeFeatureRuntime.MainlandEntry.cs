using System;
using System.Collections;
using Zjcs.Official.MainlandUI;
using Zjcs.Offline.Home;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private sealed class InitialMapEntryRequest : IMainlandEnterMapRequest
        {
            public event Action<object> OnSuccess;
            public void Complete() => OnSuccess?.Invoke(null);
        }
        private InitialMapEntryRequest initialMapEntryRequest;
        internal bool IsMainlandConditionMet(HomeConditionNode condition) => rules.IsMet(condition, context);

        // The original RPC completes asynchronously. Let the actual map click
        // reach HomeToMapNode and let its owner persist FirstEnterMap before
        // disposing Home and transferring control to the map module.
        internal IMainlandEnterMapRequest RequestInitialMapEntry(int mapClassId, int entryId)
        {
            if (mapClassId != 10 || entryId != 0)
                throw new InvalidOperationException("The initial entry must use the original map 10 default entry.");
            if (initialMapEntryRequest != null) return initialMapEntryRequest;
            if (onOpenMainland == null) throw new InvalidOperationException("The map module entry is unavailable.");
            var request = initialMapEntryRequest = new InitialMapEntryRequest();
            StartCoroutine(CompleteInitialMapEntry(request));
            return request;
        }
        private IEnumerator CompleteInitialMapEntry(InitialMapEntryRequest request)
        {
            yield return null;
            while (initialTutorialRunner != null && (!initialTutorialRunner.IsGuideCompleted("FirstEnterMap")
                || StoryStatus("FirstEnterMap") != 2)) yield return null;
            request.Complete();
            initialMapEntryRequest = null;
            EnterMainland();
        }
    }
}
