using System.Collections.Generic;
using UnityEngine;
using UnityEngine.UI;
using Zjcs.Official.ProfessionUI;

namespace Zjcs.Official.MainlandUI
{
    public abstract class WorldMapBase : UIBase
    {
        public readonly struct OnContentUpdateEventData
        {
            public readonly int FromWorldMapIndex;
            public readonly float Scale;
            public readonly Vector2 Pos;
            public OnContentUpdateEventData(int index, float scale, Vector2 pos)
            { FromWorldMapIndex = index; Scale = scale; Pos = pos; }
        }
        public struct ForeachIslandMapsEnumerator
        {
            private Dictionary<int, MapSelectPanelItem>.Enumerator enumerator;
            public ForeachIslandMapsEnumerator(Dictionary<int, MapSelectPanelItem>.Enumerator value) => enumerator = value;
            public Dictionary<int, MapSelectPanelItem>.Enumerator GetEnumerator() => enumerator;
        }
        [SerializeField] protected bool mFocusLastActiveIslandOnEnable = true;
        [SerializeField] private CanvasGroup mCanvasGroup;
        [field: SerializeField] public ScalableScroll ScalableScroll { get; private set; }
        private bool mReadyToMove;
        private float mBoundEdgeRatio, mMoveNextEdgeRatio;
        private Dictionary<int, MapSelectPanelItem> mIslandMaps;
        private WorldMapScrollParams scrollParams;
        public WorldMapNavigationEvents Events { get; set; }
        public IMainlandWorldState Player { get; set; }
        public int WorldMapIndex { get; private set; }
        protected int MaxWorldMapIndex { get; private set; }
        protected bool IsFocused { get; private set; }

        protected virtual void Awake()
        {
            mIslandMaps = new Dictionary<int, MapSelectPanelItem>();
            scrollParams = new WorldMapScrollParams();
            ScalableScroll.MinScale = 1.01f;
            ScalableScroll.MaxScale = Player.MaximumMapScale;
            foreach (var item in ScalableScroll.ForeachScalableScrollItems())
            {
                var map = item.GetComponent<MapSelectPanelItem>();
                mIslandMaps.Add(map.MapClassId, map);
                if (Player.TryGetIslandFocusScale(map.MapClassId, out float scale)) item.FocusScale = scale;
            }
        }
        public void Init(int index, int maximum, bool focused, float boundRatio, float moveRatio)
        {
            InitWrapper(() => { WorldMapIndex = index; MaxWorldMapIndex = maximum; IsFocused = focused;
                mBoundEdgeRatio = boundRatio; mMoveNextEdgeRatio = moveRatio; });
        }
        protected override void OnEnableAndInited()
        {
            base.OnEnableAndInited();
            Events.Focused += OnWorldFocused;
            Events.LostFocus += OnWorldLostFocus;
            Events.ContentUpdated += OnContentUpdate;
            ScalableScroll.onValueChanged.AddListener(OnScalableScrollValueChanged);
            mReadyToMove = false;
            if (IsFocused)
            {
                ScalableScroll.movementType = ScrollRect.MovementType.Elastic;
                ScalableScroll.Interactive = true; mCanvasGroup.blocksRaycasts = true;
                if (mFocusLastActiveIslandOnEnable)
                {
                    int last = GetLastActiveIslandClassId();
                    for (int index = 0; index < ScalableScroll.ScalableScrollItemsCount; index++)
                        if (ScalableScroll.GetScalableScrollItem(index).gameObject == mIslandMaps[last].gameObject)
                        { ScalableScroll.LocateScalableScrollItem(index); break; }
                }
                else { Events.RequestScrollParams(scrollParams); ScalableScroll.SetScale(scrollParams.ScaleSize); }
                OnFocus();
                Events.UpdateContent(new OnContentUpdateEventData(WorldMapIndex, ScalableScroll.Scale, ScalableScroll.content.anchoredPosition));
            }
            else
            {
                ScalableScroll.movementType = ScrollRect.MovementType.Unrestricted;
                ScalableScroll.Interactive = false; mCanvasGroup.blocksRaycasts = false; OnLostFocus();
            }
        }
        protected override void OnDisableAndInited()
        {
            if (IsFocused) OnWorldLostFocus(WorldMapIndex);
            ScalableScroll.onValueChanged.RemoveListener(OnScalableScrollValueChanged);
            Events.Focused -= OnWorldFocused;
            Events.LostFocus -= OnWorldLostFocus;
            Events.ContentUpdated -= OnContentUpdate;
            base.OnDisableAndInited();
        }
        public void OnContentUpdate(OnContentUpdateEventData data)
        {
            if (data.FromWorldMapIndex == WorldMapIndex) return;
            float height = ScalableScroll.viewport.rect.height * data.Scale;
            ScalableScroll.SetScale(data.Scale);
            ScalableScroll.SetPos(new Vector2(data.Pos.x, data.Pos.y + (WorldMapIndex - data.FromWorldMapIndex) * height));
        }
        protected virtual void OnScalableScrollValueChanged(Vector2 pos)
        {
            if (!IsFocused) return;
            if (pos.x <= 0 || pos.x >= 1) ScalableScroll.horizontalNormalizedPosition = Mathf.Clamp(pos.x, 0, 1);
            if (pos.y <= 0 || pos.y >= 1)
            {
                if (WorldMapIndex == 0) { pos.y = Mathf.Max(pos.y, 0); ScalableScroll.verticalNormalizedPosition = pos.y; }
                if (WorldMapIndex == MaxWorldMapIndex) { pos.y = Mathf.Min(pos.y, 1); ScalableScroll.verticalNormalizedPosition = pos.y; }
                float height = ScalableScroll.viewport.rect.height;
                float contentHeight = ScalableScroll.content.rect.height;
                float sign = pos.y > 0 ? 1 : -1;
                float edge = ScalableScroll.content.anchoredPosition.y + sign * contentHeight * .5f * ScalableScroll.Scale;
                float ratio = (height * .5f - edge * sign) / height;
                if (ratio >= mBoundEdgeRatio)
                {
                    float y = -(mBoundEdgeRatio * height - height * .5f) / sign - sign * contentHeight * .5f * ScalableScroll.Scale;
                    ScalableScroll.content.anchoredPosition = new Vector2(ScalableScroll.content.anchoredPosition.x, y);
                }
                if (ScalableScroll.IsDragging) mReadyToMove = true;
                else if (mReadyToMove)
                {
                    if (ratio >= mMoveNextEdgeRatio)
                    {
                        int next = WorldMapIndex + (pos.y >= 1 ? 1 : -1);
                        if (next >= 0 && next <= MaxWorldMapIndex) Events.SelectWorld(next);
                    }
                    mReadyToMove = false;
                }
            }
            else mReadyToMove = false;
            Events.UpdateContent(new OnContentUpdateEventData(WorldMapIndex, ScalableScroll.Scale, ScalableScroll.content.anchoredPosition));
        }
        private void OnWorldFocused(int index)
        {
            if (index != WorldMapIndex || IsFocused) return;
            IsFocused = true; mReadyToMove = false;
            ScalableScroll.movementType = ScrollRect.MovementType.Elastic;
            ScalableScroll.Interactive = true; mCanvasGroup.blocksRaycasts = true;
            OnFocus();
            Events.UpdateContent(new OnContentUpdateEventData(WorldMapIndex, ScalableScroll.Scale, ScalableScroll.content.anchoredPosition));
        }
        private void OnWorldLostFocus(int index)
        {
            if (index != WorldMapIndex || !IsFocused) return;
            IsFocused = false; ScalableScroll.movementType = ScrollRect.MovementType.Unrestricted;
            ScalableScroll.Interactive = false; mCanvasGroup.blocksRaycasts = false; OnLostFocus();
        }
        private int GetLastActiveIslandClassId()
        {
            int result = -1, order = 0;
            foreach (int id in Player.WorldMapClassIds)
                if (mIslandMaps.ContainsKey(id) && Player.TryGetNormalWorldOrder(id, out int candidate) && candidate > order)
                { order = candidate; result = id; }
            return result;
        }
        protected virtual void OnFocus() { }
        protected virtual void OnLostFocus() { }
        public bool TryGetMapSelectPanelItem(int id, out MapSelectPanelItem item) => mIslandMaps.TryGetValue(id, out item);
        public ForeachIslandMapsEnumerator ForeachIslandMapItems() => new ForeachIslandMapsEnumerator(mIslandMaps.GetEnumerator());
    }
}
