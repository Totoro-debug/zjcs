using System;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;
using Zjcs.Official.WorldUI;

namespace Zjcs.Official.MainlandUI
{
    public sealed class MainlandAloneMapData
    {
        public int AloneMapEntryId;
        public bool Finished;
        public object OriginalData;
    }
    public interface IMainlandAloneMapServices
    {
        bool PlayerAvailable { get; }
        IEnumerable<MainlandAloneMapData> Values { get; }
        event Action<MainlandAloneMapData> Added;
        event Action<int, bool> StatusUpdated;
        string UiPrefabPath(int entryId);
        AloneWorldMapEntryItemContentBase Borrow(string path, Transform parent);
        void Return(AloneWorldMapEntryItemContentBase item);
        GameObject InstantiateUi(GameObject prefab, Transform parent);
    }
    public abstract class AloneWorldMapEntryItemContentBase : UIBase
    {
        protected AloneWorldMapEntryUIManager mAloneWorldMapEntryUIManager;
        public abstract string ItemPath { get; set; }
        public virtual void Init(AloneWorldMapEntryUIManager manager, MainlandAloneMapData data)
        { InitWrapper(() => { mAloneWorldMapEntryUIManager = manager; DoInit(data); }); }
        protected abstract void DoInit(MainlandAloneMapData data);
        public abstract void OnGameObjectPoolClear();
        public abstract void OnGameObjectPoolReset();
    }
    public sealed class AloneWorldMapEntryUIManager : UIBase
    {
        [SerializeField] private AloneWorldMapEntryItemLoopView mLoopView;
        [SerializeField] private Button mLeftItemBtn, mRightItemBtn;
        [SerializeField] private WorldStateSwitcher<bool> mOpenSwitcher, mLeftBtnUsable, mRightBtnUsable;
        private readonly List<MainlandAloneMapData> mAloneWorldMapDatas = new List<MainlandAloneMapData>();
        private readonly HashSet<int> mAloneWorldMapClassIdSet = new HashSet<int>(), mCacheMapClassIdSet = new HashSet<int>();
        public IMainlandAloneMapServices Services { get; set; }
        public void Init() => InitWrapper(() => { });
        protected override void Start()
        {
            base.Start(); mLeftItemBtn.onClick.AddListener(OnClickLeft); mRightItemBtn.onClick.AddListener(OnClickRight);
        }
        protected override void OnDestroy()
        {
            mLeftItemBtn.onClick.RemoveListener(OnClickLeft); mRightItemBtn.onClick.RemoveListener(OnClickRight); base.OnDestroy();
        }
        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited(); mLoopView.OnSelectionChangedEvent += OnSelectionChanged;
            if (Services.PlayerAvailable) { Services.Added += OnAdded; Services.StatusUpdated += OnStatusUpdated; }
            Refresh();
        }
        protected override void OnDisableAndInited()
        {
            mLoopView.OnSelectionChangedEvent -= OnSelectionChanged;
            if (Services.PlayerAvailable) { Services.Added -= OnAdded; Services.StatusUpdated -= OnStatusUpdated; }
            base.OnDisableAndInited();
        }
        public AloneWorldMapEntryItemContentBase Borrow(string path, Transform parent)
        { var item = Services.Borrow(path, parent); if (item) item.ItemPath = path; return item; }
        public void Return(AloneWorldMapEntryItemContentBase item) => Services.Return(item);
        private void OnAdded(MainlandAloneMapData data) => Refresh();
        private void OnStatusUpdated(int id, bool previouslyFinished)
        { if (previouslyFinished || mAloneWorldMapClassIdSet.Contains(id)) Refresh(); }
        private void Refresh()
        {
            if (TryUpdateMapData()) mLoopView.UpdateData(mAloneWorldMapDatas);
            mOpenSwitcher.SetState(mAloneWorldMapDatas.Count > 0); RefreshButton();
        }
        private bool TryUpdateMapData()
        {
            if (!IsAloneWorldMapCountUpdate()) return false;
            mAloneWorldMapClassIdSet.Clear(); mAloneWorldMapDatas.Clear();
            foreach (var data in Services.Values)
                if (!data.Finished) { mAloneWorldMapDatas.Add(data); mAloneWorldMapClassIdSet.Add(data.AloneMapEntryId); }
            return true;
        }
        private bool IsAloneWorldMapCountUpdate()
        {
            mCacheMapClassIdSet.Clear();
            foreach (var data in Services.Values) if (!data.Finished) mCacheMapClassIdSet.Add(data.AloneMapEntryId);
            if (mCacheMapClassIdSet.Count != mAloneWorldMapDatas.Count) return true;
            int count = 0;
            foreach (var data in Services.Values) if (mCacheMapClassIdSet.Contains(data.AloneMapEntryId)) count++;
            return count != mCacheMapClassIdSet.Count;
        }
        private void OnSelectionChanged(int id) => RefreshButton();
        private void OnClickLeft()
        { int index = mLoopView.SelectedIndex - 1; if (index >= 0 && index < mLoopView.AloneMapEntryIds.Count) mLoopView.SelectCell(index); }
        private void OnClickRight()
        { int index = mLoopView.SelectedIndex + 1; if (index >= 0 && index < mLoopView.AloneMapEntryIds.Count) mLoopView.SelectCell(index); }
        private void RefreshButton()
        {
            if (mAloneWorldMapDatas.Count <= 1) { mLeftBtnUsable.SetState(false); mRightBtnUsable.SetState(false); return; }
            mLeftBtnUsable.SetState(mLoopView.SelectedIndex > 0);
            mRightBtnUsable.SetState(mLoopView.SelectedIndex < mLoopView.AloneMapEntryIds.Count - 1);
        }
    }
}
