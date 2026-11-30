using System.Collections.Generic;
using UnityEngine;

namespace Zjcs.Official.ProfessionUI
{
    public class ProfessionRedDotMutexItem : ProfessionRedDotItemBase
    {
        public List<ProfessionRedDotItemBase> myItems;
        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            foreach (var item in myItems) item.OnRedDotChanged += Go_OnRedDotChanged;
        }
        protected override void OnDisableAndInited()
        {
            foreach (var item in myItems) item.OnRedDotChanged -= Go_OnRedDotChanged;
            base.OnDisableAndInited();
        }
        private void Go_OnRedDotChanged(bool visible) => SetDirty();
        public override void Refresh()
        {
            bool found = false;
            foreach (var item in myItems) SetItemActive(item, true);
            foreach (var item in myItems)
            {
                if (!found && item.IsShow)
                {
                    found = true;
                    if (!item.IsActive) SetItemActive(item, true);
                }
                else if (found && item.IsActive) SetItemActive(item, false);
            }
        }
        protected override void OnDestroy()
        {
            base.OnDestroy();
            foreach (var item in myItems) if (item) item.IsActive = true;
        }
        public virtual void SetItemActive(ProfessionRedDotItemBase item, bool active)
        { item.IsActive = active; item.SetDirty(); }
    }
}
