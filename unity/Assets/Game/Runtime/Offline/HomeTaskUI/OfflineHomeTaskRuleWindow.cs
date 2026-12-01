using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Offline.HomeCurrencyUI;
using Zjcs.Offline.PartnersUI;

namespace Zjcs.Offline.HomeTaskUI
{
    public sealed class OfflineHomeTaskRuleWindow
    {
        readonly OfflineHomeCurrencyWindows windows;
        readonly OfflineHomeTaskRuleAssets assets;

        public OfflineHomeTaskRuleWindow(OfflineHomeCurrencyWindows windows, OfflineHomeTaskRuleAssets assets = null)
        {
            this.windows = windows ?? throw new ArgumentNullException(nameof(windows));
            this.assets = assets ? assets : OfflineHomeTaskRuleAssets.LoadDefault();
        }

        public GameObject Show()
        {
            return windows.Popup(assets.Prefab, assets.Text, root => {
                var dialog = root.GetComponent<RuleDialog>();
                if (!dialog) throw new InvalidOperationException("Original commission-rule controller is absent.");
                dialog.Rules = assets;
                // TipInfo rows are created by the original RuleDialog after the
                // popup is active. Their language scope follows this window.
                OfflineUiBindingModule.Register(root.transform, new OfflineUiBindings { Localize = assets.Text });
            }, root => root.GetComponent<RuleDialog>().SetRule("CommissionTaskRule"));
        }
    }
}
