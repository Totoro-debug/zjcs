using System.Collections.Generic;
using System.Threading;
using Cysharp.Threading.Tasks;
using UnityEngine;
using Zjcs.Official.SkillsUI.EasingCore;
using Zjcs.Official.SkillsUI.FancyScrollView;

namespace Zjcs.Official.MainlandUI
{
    public sealed class WorldMapLoopView : FancyScrollView<int, WorldMapLoopViewContext>
    {
        [SerializeField] private Scroller mScroller;
        [SerializeField] private GameObject mMapWorldCellPrefab;
        [SerializeField] private AnimationCurve mScrollAnimationCurve, mScaleAnimationCurve;
        [field: SerializeField] public float ScrollDuration { get; private set; }
        [field: SerializeField] public float ScaleSize { get; private set; }
        private CancellationTokenSource scrollCancellation;
        private int mTotalCount;
        public WorldMapNavigationEvents Events { get; set; }
        protected override GameObject CellPrefab => mMapWorldCellPrefab;
        public bool Loop { get => loop; set => loop = value; }
        public int SelectedIndex { get; private set; }
        public Transform CellContainer => cellContainer;
        public EasingFunction OnScrollEasingFunc { get; private set; }
        public EasingFunction OnScaleEasingFunc { get; private set; }

        protected override GameObject InstantiateCell(GameObject prefab, Transform parent)
            => Events.InstantiateUi(prefab, parent);
        protected override void Initialize()
        {
            base.Initialize();
            OnScrollEasingFunc = t => mScrollAnimationCurve.Evaluate(t * mScrollAnimationCurve.length);
            OnScaleEasingFunc = t => mScaleAnimationCurve.Evaluate(t * mScaleAnimationCurve.length);
            mScroller.OnValueChanged(UpdatePosition);
        }
        private void OnEnable() => Events.ScrollParamsRequested += OnScrollParamsRequest;
        private void OnDisable()
        { ClearScrollCancellation(); Events.ScrollParamsRequested -= OnScrollParamsRequest; }
        private void OnScrollParamsRequest(WorldMapScrollParams data)
        {
            data.ScrollDuration = ScrollDuration; data.ScaleSize = ScaleSize;
            data.OnScrollEasing = OnScrollEasingFunc; data.OnScaleEasing = OnScaleEasingFunc;
        }
        public void Refresh(IList<int> worldMapIndexes, int startIndex)
        {
            SelectedIndex = startIndex; Context.SelectedIndex = startIndex;
            mTotalCount = worldMapIndexes.Count;
            for (int index = CellCount; index < mTotalCount; index++) AddCell();
            UpdateContents(worldMapIndexes);
            mScroller.SetTotalCount(worldMapIndexes.Count);
            mScroller.JumpTo(SelectedIndex);
        }
        public void Select(int worldMapIndex, float duration)
        {
            if (worldMapIndex < 0 || worldMapIndex >= mTotalCount || SelectedIndex == worldMapIndex || scrollCancellation != null) return;
            scrollCancellation = new CancellationTokenSource();
            ScrollToWorld(worldMapIndex, duration, scrollCancellation.Token).Forget();
        }
        private async UniTaskVoid ScrollToWorld(int index, float duration, CancellationToken token)
        {
            Events.LoseFocus(SelectedIndex);
            if (duration <= 0) mScroller.JumpTo(index);
            else
            {
                mScroller.ScrollTo(index, duration, OnScrollEasingFunc);
                await UniTask.WaitForSeconds(duration, cancellationToken: token);
            }
            SelectedIndex = index; Context.SelectedIndex = index;
            Events.Focus(index);
            ClearScrollCancellation();
        }
        private void ClearScrollCancellation()
        { scrollCancellation?.Cancel(); scrollCancellation?.Dispose(); scrollCancellation = null; }
    }
}
