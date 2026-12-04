using System;
using UnityEngine;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.PayRebateUI
{
    // Original InitWrapper/enable flow. The local host supplies the already
    // migrated native formula, using the same rules as the actual award.
    public sealed class TopUpRebateFormulaDialog : UIBase
    {
        [SerializeField] WorldMultiLanguageText mFormulaText;
        long mCurStarValue;
        Func<long, string> formula;

        public void Bind(Func<long, string> value)
        {
            if (isActiveAndEnabled) throw new InvalidOperationException("Bind the inactive native rebate formula before activation.");
            formula = value ?? throw new ArgumentNullException(nameof(value));
        }

        public void Init(long starValue)
        {
            if (formula == null) throw new InvalidOperationException("The native rebate formula requires its local rules.");
            InitWrapper(() => mCurStarValue = starValue);
        }

        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            mFormulaText.SetKey("{0}", formula(mCurStarValue));
        }
    }
}
