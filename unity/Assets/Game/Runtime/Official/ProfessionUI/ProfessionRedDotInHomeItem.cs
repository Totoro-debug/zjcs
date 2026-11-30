using System;
using UnityEngine;

namespace Zjcs.Official.ProfessionUI
{
    public sealed class ProfessionRedDotInHomeItem : ProfessionRedDotItemBase
    {
        [SerializeField] private ProfessionRedDotItemBase mSubItem;
        public Func<bool> IsHome { get; set; }
        public override bool ShowRedDot()
        {
            if (!IsHome()) return false;
            return !mSubItem || mSubItem.IsShow;
        }
    }
}
