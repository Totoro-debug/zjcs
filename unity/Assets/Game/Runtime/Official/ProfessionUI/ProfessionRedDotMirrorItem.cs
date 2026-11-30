using UnityEngine;

namespace Zjcs.Official.ProfessionUI
{
    public sealed class ProfessionRedDotMirrorItem : ProfessionRedDotItemBase
    {
        public ProfessionRedDotItemBase myMirrorItem;
        private void Awake() { if (myMirrorItem) myMirrorItem.OnRedDotChanged += MyMirrorItem_OnRedDotChanged; }
        protected override void OnDestroy()
        {
            base.OnDestroy();
            if (myMirrorItem) myMirrorItem.OnRedDotChanged -= MyMirrorItem_OnRedDotChanged;
        }
        public void SetMirror(ProfessionRedDotItemBase item)
        {
            if (myMirrorItem) myMirrorItem.OnRedDotChanged -= MyMirrorItem_OnRedDotChanged;
            myMirrorItem = item;
            if (myMirrorItem) myMirrorItem.OnRedDotChanged += MyMirrorItem_OnRedDotChanged;
            Refresh();
        }
        private void MyMirrorItem_OnRedDotChanged(bool visible) => Refresh();
        public override bool ShowRedDot() => myMirrorItem && myMirrorItem.IsShow;
    }
}
