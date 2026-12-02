using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.SkillsUI.FancyScrollView;
namespace Zjcs.Official.MainlandUI
{
    public sealed class AloneWorldMapEntryItemLoopViewCell : FancyCell<int, AloneWorldMapEntryItemLoopViewContext>
    {
        [SerializeField] private RectTransform mSlotTrans, mRectTrans;
        [SerializeField] private AloneWorldMapEntryUIItem mEntryUIItem;
        private RectTransform mSelectedPanelRectTrans;
        private float mCurrentPosition;
        private readonly HashSet<CanvasGroup> mChildGroup = new HashSet<CanvasGroup>();
        private void OnEnable() => UpdatePosition(mCurrentPosition);
        public override void UpdateContent(int id)
        {
            if (!Context.AloneMapDataDict.TryGetValue(id, out var value)) return;
            mEntryUIItem.TryRecyle(Context.EntryUIManager);
            mSelectedPanelRectTrans = mEntryUIItem.BorrowContentItem(Context.EntryUIManager, value, mSlotTrans).GetComponent<RectTransform>();
            mChildGroup.Clear();
            for (int index = mSlotTrans.childCount - 1; index >= 0; index--) mChildGroup.Add(mSlotTrans.GetChild(index).GetComponent<CanvasGroup>());
        }
        public override void UpdatePosition(float position)
        {
            mCurrentPosition = position;
            mRectTrans.localPosition = new Vector3(Mathf.Lerp(-mRectTrans.rect.width, mRectTrans.rect.width, position), mRectTrans.localPosition.y, mRectTrans.localPosition.z);
            foreach (var group in mChildGroup)
                if (group.transform == mSelectedPanelRectTrans)
                { group.blocksRaycasts = true; group.alpha = 1 - Mathf.Abs(Mathf.Lerp(0, 2, position) - 1); }
                else { group.blocksRaycasts = false; group.alpha = 0; }
        }
    }
}
