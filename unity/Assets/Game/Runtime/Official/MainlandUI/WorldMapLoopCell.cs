using UnityEngine;
using Zjcs.Official.SkillsUI.FancyScrollView;

namespace Zjcs.Official.MainlandUI
{
    public sealed class WorldMapLoopCell : FancyCell<int, WorldMapLoopViewContext>
    {
        public sealed class WorldMapRequester
        {
            public int RequestWorldMapIndex, MaxWorldMapIndex, SelectedWorldMapIndex;
            public float BoundEdgeRatio, MoveNextEdgeRatio;
            public WorldMapBase Result;
        }
        [SerializeField] private RectTransform mRectTransform;
        private readonly WorldMapRequester mWorldMapRequester = new WorldMapRequester();
        private WorldMapBase mWorldMapBase;
        private float mCurrentPosition;
        public WorldMapNavigationEvents Events { get; set; }
        private void OnEnable() => UpdatePosition(mCurrentPosition);
        private void OnDisable() => ClearWorldMap();
        private void ClearWorldMap()
        {
            if (!mWorldMapBase) return;
            mWorldMapBase.ResetInitState(); mWorldMapBase.gameObject.SetActive(false); mWorldMapBase = null;
        }
        public override void UpdateContent(int worldMapIndex)
        {
            ClearWorldMap();
            mWorldMapRequester.RequestWorldMapIndex = worldMapIndex;
            Events.RequestWorldMap(mWorldMapRequester);
            mWorldMapBase = mWorldMapRequester.Result;
            mWorldMapBase.transform.SetParent(transform);
            ((RectTransform)mWorldMapBase.transform).anchoredPosition = Vector2.zero;
            mWorldMapBase.ScalableScroll.content.anchoredPosition = worldMapIndex == Context.SelectedIndex ? Vector2.zero : Vector2.one * 9999f;
            mWorldMapBase.gameObject.SetActive(true);
            mWorldMapBase.Init(worldMapIndex, mWorldMapRequester.MaxWorldMapIndex, mWorldMapRequester.SelectedWorldMapIndex == worldMapIndex,
                mWorldMapRequester.BoundEdgeRatio, mWorldMapRequester.MoveNextEdgeRatio);
        }
        public override void UpdatePosition(float position) => mCurrentPosition = position;
    }
}
