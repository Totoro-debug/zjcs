using System;
using System.Collections.Generic;

namespace Zjcs.Offline.Home
{
    /// <summary>
    /// Durable acceptance stages shared by every home building.  Each stage is
    /// recorded as a receipt in the home ledger so a cold load cannot report a
    /// partially completed chain as complete.
    /// </summary>
    public enum HomeBuildingAcceptanceStage
    {
        Locked = 0,
        Unlocked = 1,
        Interacted = 2,
        Functional = 3
    }

    public sealed class OfflineHomeBuildingAcceptance
    {
        private const string ReceiptPrefix = "home:building-acceptance:";
        private readonly OfflineHomeIncomeSession session;
        private readonly int buildingType;

        public OfflineHomeBuildingAcceptance(OfflineHomeIncomeSession session, int buildingType)
        {
            this.session = session ?? throw new ArgumentNullException(nameof(session));
            if (buildingType < 0) throw new ArgumentOutOfRangeException(nameof(buildingType));
            this.buildingType = buildingType;
        }

        public int BuildingType => buildingType;

        public HomeBuildingAcceptanceStage Stage
        {
            get
            {
                if (!Has("unlock-animation")) return HomeBuildingAcceptanceStage.Locked;
                if (!Has("interaction")) return HomeBuildingAcceptanceStage.Unlocked;
                return Has("function") ? HomeBuildingAcceptanceStage.Functional
                    : HomeBuildingAcceptanceStage.Interacted;
            }
        }

        public bool IsComplete => Stage == HomeBuildingAcceptanceStage.Functional;

        public bool RecordUnlockAnimation() => Commit("unlock-animation", null);

        public bool RecordInteraction() => Commit("interaction", "unlock-animation");

        public bool RecordFunction() => Commit("function", "interaction");

        public IReadOnlyList<string> Receipts => session.Save.AppliedReceipts;

        private bool Commit(string stage, string prerequisite)
        {
            if (string.IsNullOrEmpty(stage)) throw new ArgumentException("A stage is required.", nameof(stage));
            if (prerequisite != null && !Has(prerequisite)) return false;
            string receipt = Receipt(stage);
            if (Has(stage)) return true;
            return session.Mutate(receipt, _ => { });
        }

        private bool Has(string stage) => session.Save.AppliedReceipts.Contains(Receipt(stage));

        private string Receipt(string stage) => ReceiptPrefix + buildingType + ":" + stage;
    }
}
