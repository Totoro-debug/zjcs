using System;
using UnityEngine;
using Zjcs.Offline.Commerce;
using Zjcs.Official.PayRebateUI;
using Zjcs.Official.World.NativeLabelUI.Framework;

namespace Zjcs.Presentation.Commerce
{
    // Adapts the native confirmation RPC boundary to the selected real local save.
    public sealed class CommercePayRebateConfirmationServices : IPayRebateConfirmServices
    {
        readonly CommerceFeatureRuntime runtime;
        readonly string slot;
        readonly Func<bool> ownerIsCurrent;
        readonly Action<GameObject> close;
        readonly Action<string> message;
        readonly Action<CommerceTransactionResult> taken;
        CommerceTransactionResult pending;

        public CultureTextArg DestinationName { get; }
        public string PlayerName { get; }

        public static string Localize(string key, Func<string, string> original)
        {
            if (original == null) throw new ArgumentNullException(nameof(original));
            if (key == "pay_rebate_take_tip") return "按累计充值补领返利差额，奖励发放至当前存档";
            if (key == "pay_rebate_planes_desc") return "存档";
            return original(key);
        }

        public CommercePayRebateConfirmationServices(CommerceFeatureRuntime runtime,
            Func<bool> ownerIsCurrent, Action<GameObject> close, Action<string> message,
            Action<CommerceTransactionResult> taken, CultureTextArg destinationName = null)
        {
            if (!runtime || !runtime.IsOpen) throw new ArgumentException("Open the selected real character before binding the rebate confirmation.", nameof(runtime));
            this.runtime = runtime;
            slot = runtime.ActiveProfileSlotId;
            PlayerName = runtime.CurrentCharacterName;
            DestinationName = destinationName ?? new CultureTextArg("{0}", slot);
            // This is the owning page's lifetime, which survives closing the
            // child confirmation before the native data refresh notification.
            this.ownerIsCurrent = ownerIsCurrent ?? throw new ArgumentNullException(nameof(ownerIsCurrent));
            this.close = close ?? throw new ArgumentNullException(nameof(close));
            this.message = message ?? throw new ArgumentNullException(nameof(message));
            this.taken = taken ?? throw new ArgumentNullException(nameof(taken));
        }

        bool IsCurrent => runtime && runtime.IsOpen && runtime.ActiveProfileSlotId == slot && ownerIsCurrent();

        public bool TryTakePayRebate()
        {
            if (!IsCurrent)
            {
                message("存档已切换，请重新打开返利页面。");
                return false;
            }
            if (pending != null) return false;
            var result = runtime.ClaimCashRebate();
            if (result.Code != CommerceTransactionCode.Applied)
            {
                message(result.Message);
                return false;
            }
            pending = result;
            return true;
        }

        public void Close(GameObject window) => close(window);

        public void UpdatePayRebateData()
        {
            var result = pending;
            pending = null;
            if (result != null && IsCurrent) taken(result);
        }
    }
}
