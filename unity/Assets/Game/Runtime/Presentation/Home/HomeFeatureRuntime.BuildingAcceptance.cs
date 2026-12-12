using System.Collections.Generic;
using Zjcs.Offline.Home;

namespace Zjcs.Presentation.Home
{
    public sealed partial class HomeFeatureRuntime
    {
        private readonly Dictionary<int, OfflineHomeBuildingAcceptance> buildingAcceptance =
            new Dictionary<int, OfflineHomeBuildingAcceptance>();

        private OfflineHomeBuildingAcceptance AcceptanceFor(int type)
        {
            if (session == null || type < 0) return null;
            if (!buildingAcceptance.TryGetValue(type, out OfflineHomeBuildingAcceptance acceptance))
            {
                acceptance = new OfflineHomeBuildingAcceptance(session, type);
                buildingAcceptance.Add(type, acceptance);
            }
            return acceptance;
        }

        public HomeBuildingAcceptanceStage BuildingAcceptanceStage(int type)
            => AcceptanceFor(type)?.Stage ?? HomeBuildingAcceptanceStage.Locked;

        public bool BuildingAcceptanceComplete(int type)
            => AcceptanceFor(type)?.IsComplete ?? false;

        internal bool RecordBuildingUnlockAnimation(int type)
            => AcceptanceFor(type)?.RecordUnlockAnimation() ?? false;

        internal bool RecordBuildingDefaultUnlock(int type)
            => AcceptanceFor(type)?.RecordDefaultUnlock() ?? false;

        internal bool RecordBuildingInteraction(int type)
            => AcceptanceFor(type)?.RecordInteraction() ?? false;

        internal bool RecordBuildingFunction(int type)
            => AcceptanceFor(type)?.RecordFunction() ?? false;
    }
}
