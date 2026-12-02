using System;
using System.Collections.Generic;
using UnityEngine;
using Zjcs.Official.SkillsUI.EasingCore;
using Zjcs.Official.SkillsUI.FancyScrollView;

namespace Zjcs.Official.MainlandUI
{
    public sealed class AloneWorldMapEntryItemLoopViewContext
    {
        public AloneWorldMapEntryUIManager EntryUIManager;
        public readonly Dictionary<int, MainlandAloneMapData> AloneMapDataDict = new Dictionary<int, MainlandAloneMapData>();
    }
    public sealed class AloneWorldMapEntryItemLoopView : FancyScrollView<int, AloneWorldMapEntryItemLoopViewContext>
    {
        [SerializeField] private Scroller mScroller;
        [SerializeField] private GameObject mPrefab;
        [SerializeField, Range(0, 1)] private float mScrollDuration;
        [SerializeField] private AloneWorldMapEntryUIManager mEntryUIManager;
        private readonly List<int> mAloneMapEntryIds = new List<int>();
        private int mSelectedIndex;
        public IReadOnlyCollection<int> AloneMapEntryIds => mAloneMapEntryIds;
        public int SelectedIndex => mSelectedIndex;
        protected override GameObject CellPrefab => mPrefab;
        public event Action<int> OnSelectionChangedEvent;
        protected override GameObject InstantiateCell(GameObject prefab, Transform parent)
            => mEntryUIManager.Services.InstantiateUi(prefab, parent);
        protected override void Initialize()
        {
            base.Initialize(); mScroller.OnValueChanged(UpdatePosition); mScroller.OnSelectionChanged(OnSelectionChanged);
            Context.EntryUIManager = mEntryUIManager;
        }
        public void UpdateData(List<MainlandAloneMapData> data)
        {
            int count = data.Count; bool multiple = count > 1; mScroller.Draggable = multiple;
            cellInterval = multiple ? .5f : 1; mSelectedIndex = 0; mAloneMapEntryIds.Clear(); Context.AloneMapDataDict.Clear();
            foreach (var item in data) { mAloneMapEntryIds.Add(item.AloneMapEntryId); Context.AloneMapDataDict.Add(item.AloneMapEntryId, item); }
            UpdateContents(mAloneMapEntryIds); mScroller.SetTotalCount(count);
        }
        public void SelectCell(int index) => mScroller.ScrollTo(index, mScrollDuration, Ease.Linear);
        private void OnSelectionChanged(int index)
        {
            if (index < 0 || index >= mAloneMapEntryIds.Count || index == mSelectedIndex) return;
            mSelectedIndex = index; Refresh(); OnSelectionChangedEvent?.Invoke(mAloneMapEntryIds[index]);
        }
    }
}
