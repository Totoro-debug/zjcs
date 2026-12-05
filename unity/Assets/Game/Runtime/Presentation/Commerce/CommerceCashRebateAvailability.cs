using System;
using Zjcs.Offline.Commerce;

namespace Zjcs.Presentation.Commerce
{
    // Read the exact same entitlement differences as the durable claim. The
    // page/entry owner separately guards the selected runtime session identity.
    public sealed class CommerceCashRebateAvailability
    {
        readonly CommerceFeatureRuntime runtime;
        readonly OfflineCashRebateRules rules;
        public CommerceCashRebateAvailability(CommerceFeatureRuntime runtime)
        {
            this.runtime = runtime ? runtime : throw new ArgumentNullException(nameof(runtime));
            rules = OfflineCashRebateRules.LoadDefault();
        }
        public bool HasPending => runtime && runtime.IsOpen && rules.VoucherItemId == runtime.Catalog.Data.settings.voucherItemId
            && OfflineCommerceTransaction.HasPendingCashRebate(runtime.Session.State,
                rules.VoucherItemId, rules.CurrentAwards(runtime.CurrentCashRechargeValue));
    }
}
